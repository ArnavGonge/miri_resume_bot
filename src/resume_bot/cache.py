from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from pathlib import Path

from resume_bot.models import STATUS_PENDING, Contact, DraftEmail, ResearchResult


class Ledger:
    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.database_path)
        self.connection.row_factory = sqlite3.Row
        self._initialize()

    def _initialize(self) -> None:
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS outreach (
                contact_key TEXT PRIMARY KEY,
                row_number INTEGER NOT NULL,
                first_name TEXT NOT NULL,
                last_name TEXT NOT NULL,
                company TEXT NOT NULL,
                work_email TEXT NOT NULL,
                linkedin TEXT NOT NULL,
                company_linkedin TEXT NOT NULL,
                company_website TEXT NOT NULL,
                status TEXT NOT NULL,
                latest_subject TEXT NOT NULL DEFAULT '',
                latest_body TEXT NOT NULL DEFAULT '',
                roles_found_json TEXT NOT NULL DEFAULT '[]',
                pages_scanned_json TEXT NOT NULL DEFAULT '[]',
                search_queries_json TEXT NOT NULL DEFAULT '[]',
                sent_to TEXT NOT NULL DEFAULT '',
                gmail_message_id TEXT NOT NULL DEFAULT '',
                error_message TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                sent_at TEXT
            )
            """
        )
        self._add_column_if_missing("sent_to", "TEXT NOT NULL DEFAULT ''")
        self.connection.commit()

    def _add_column_if_missing(self, column_name: str, definition: str) -> None:
        columns = {
            str(row["name"])
            for row in self.connection.execute("PRAGMA table_info(outreach)").fetchall()
        }
        if column_name not in columns:
            self.connection.execute(f"ALTER TABLE outreach ADD COLUMN {column_name} {definition}")

    def upsert_contact(self, contact: Contact) -> None:
        self.connection.execute(
            """
            INSERT INTO outreach (
                contact_key, row_number, first_name, last_name, company, work_email,
                linkedin, company_linkedin, company_website, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(contact_key) DO UPDATE SET
                row_number = excluded.row_number,
                first_name = excluded.first_name,
                last_name = excluded.last_name,
                company = excluded.company,
                work_email = excluded.work_email,
                linkedin = excluded.linkedin,
                company_linkedin = excluded.company_linkedin,
                company_website = excluded.company_website,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                contact.key,
                contact.row_number,
                contact.first_name,
                contact.last_name,
                contact.company,
                contact.work_email,
                contact.linkedin,
                contact.company_linkedin,
                contact.company_website,
                STATUS_PENDING,
            ),
        )
        self.connection.commit()

    def list_pending_keys(self, limit: int, start_row: int | None = None) -> list[str]:
        rows = self.connection.execute(
            """
            SELECT contact_key
            FROM outreach
            WHERE status IN ('pending', 'skipped', 'failed', 'test_sent')
              AND row_number >= ?
            ORDER BY row_number
            LIMIT ?
            """,
            (start_row or 0, limit),
        ).fetchall()
        return [str(row["contact_key"]) for row in rows]

    def get_record(self, contact_key: str) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM outreach WHERE contact_key = ?",
            (contact_key,),
        ).fetchone()

    def get_record_by_email(self, email: str) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM outreach WHERE lower(work_email) = lower(?)",
            (email,),
        ).fetchone()

    def mark_researched(self, contact_key: str, research: ResearchResult) -> None:
        self._update_status(
            contact_key,
            "researched",
            roles_found_json=_json_dump(
                [
                    {
                        "title": role.title,
                        "url": role.url,
                        "source": role.source,
                        "snippet": role.snippet,
                        "score": role.score,
                        "matched_terms": role.matched_terms,
                    }
                    for role in research.roles_found
                ]
            ),
            pages_scanned_json=_json_dump(research.pages_scanned),
            search_queries_json=_json_dump(research.search_queries),
            error_message="",
        )

    def mark_drafted(self, contact_key: str, draft: DraftEmail) -> None:
        self._update_status(
            contact_key,
            "drafted",
            latest_subject=draft.subject,
            latest_body=draft.body,
            error_message="",
        )

    def mark_approved(self, contact_key: str, draft: DraftEmail) -> None:
        self._update_status(
            contact_key,
            "approved",
            latest_subject=draft.subject,
            latest_body=draft.body,
            error_message="",
        )

    def mark_sent(
        self,
        contact_key: str,
        gmail_message_id: str,
        draft: DraftEmail,
        sent_to: str = "",
    ) -> None:
        self.connection.execute(
            """
            UPDATE outreach
            SET status = 'sent',
                latest_subject = ?,
                latest_body = ?,
                sent_to = ?,
                gmail_message_id = ?,
                error_message = '',
                sent_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE contact_key = ?
            """,
            (draft.subject, draft.body, sent_to, gmail_message_id, contact_key),
        )
        self.connection.commit()

    def mark_test_sent(
        self,
        contact_key: str,
        gmail_message_id: str,
        draft: DraftEmail,
        sent_to: str,
    ) -> None:
        self.connection.execute(
            """
            UPDATE outreach
            SET status = 'test_sent',
                latest_subject = ?,
                latest_body = ?,
                sent_to = ?,
                gmail_message_id = ?,
                error_message = '',
                updated_at = CURRENT_TIMESTAMP
            WHERE contact_key = ?
            """,
            (draft.subject, draft.body, sent_to, gmail_message_id, contact_key),
        )
        self.connection.commit()

    def mark_skipped(self, contact_key: str, message: str = "") -> None:
        self._update_status(contact_key, "skipped", error_message=message)

    def mark_denied(self, contact_key: str, message: str = "") -> None:
        self._update_status(contact_key, "denied", error_message=message)

    def mark_failed(self, contact_key: str, message: str) -> None:
        self._update_status(contact_key, "failed", error_message=message)

    def status_counts(self) -> dict[str, int]:
        rows = self.connection.execute(
            "SELECT status, COUNT(*) AS count FROM outreach GROUP BY status"
        ).fetchall()
        return {str(row["status"]): int(row["count"]) for row in rows}

    def next_records(
        self,
        limit: int,
        start_row: int | None = None,
        *,
        include_approved: bool = False,
    ) -> list[sqlite3.Row]:
        statuses = ["pending", "skipped", "failed", "test_sent"]
        if include_approved:
            statuses.append("approved")
        placeholders = ", ".join("?" for _ in statuses)
        return self.connection.execute(
            f"""
            SELECT *
            FROM outreach
            WHERE status IN ({placeholders})
              AND row_number >= ?
            ORDER BY row_number
            LIMIT ?
            """,
            (*statuses, start_row or 0, limit),
        ).fetchall()

    def seed_contacts(self, contacts: Iterable[Contact]) -> None:
        for contact in contacts:
            self.upsert_contact(contact)

    def close(self) -> None:
        self.connection.close()

    def _update_status(self, contact_key: str, status: str, **fields: str) -> None:
        assignments = ["status = ?", "updated_at = CURRENT_TIMESTAMP"]
        values: list[str] = [status]
        for key, value in fields.items():
            assignments.append(f"{key} = ?")
            values.append(value)
        values.append(contact_key)
        self.connection.execute(
            f"UPDATE outreach SET {', '.join(assignments)} WHERE contact_key = ?",
            values,
        )
        self.connection.commit()


def _json_dump(value: object) -> str:
    return json.dumps(value, ensure_ascii=True)
