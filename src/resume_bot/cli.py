from __future__ import annotations

import argparse
from collections.abc import Callable
from pathlib import Path

from resume_bot.cache import Ledger
from resume_bot.config import BotConfig
from resume_bot.contacts import iter_contacts
from resume_bot.models import Contact, DraftEmail
from resume_bot.resume import extract_resume_text
from resume_bot.roles import research_contact
from resume_bot.workbook_status import sync_record_to_workbook

Printer = Callable[[str], None]
Reader = Callable[[str], str]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="resume-bot")
    parser.add_argument("--workbook-path")
    parser.add_argument("--resume-path")
    parser.add_argument("--db-path")
    parser.add_argument("--model")

    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("status", help="Show outreach ledger status")
    subparsers.add_parser("start", help="Guided one-command workflow")

    run_parser = subparsers.add_parser("run", help="Process recruiters")
    run_parser.add_argument("--limit", type=int, default=5)
    run_parser.add_argument("--start-row", type=int)
    run_parser.add_argument("--dry-run", action="store_true", default=True)
    run_parser.add_argument("--send", action="store_true")
    run_parser.add_argument("--test-to")

    retry_parser = subparsers.add_parser("retry", help="Retry one recruiter by email")
    retry_parser.add_argument("--email", required=True)
    retry_parser.add_argument("--send", action="store_true")
    retry_parser.add_argument("--test-to")
    return parser


def main(
    argv: list[str] | None = None,
    *,
    input_func: Reader = input,
    output_func: Printer = print,
    search_provider=None,
    draft_client=None,
    gmail_sender=None,
    resume_text_override: str | None = None,
) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = BotConfig.from_env()
    config = _apply_cli_overrides(config, args)

    contacts = list(iter_contacts(config.workbook_path))
    contact_by_key = {contact.key: contact for contact in contacts}
    contact_by_email = {contact.work_email.lower(): contact for contact in contacts}
    ledger = Ledger(config.database_path)
    ledger.seed_contacts(contacts)

    try:
        if args.command == "status":
            return command_status(ledger, contact_by_key, output_func)
        if args.command == "start":
            return command_start(
                ledger=ledger,
                contacts_by_key=contact_by_key,
                config=config,
                input_func=input_func,
                output_func=output_func,
                search_provider=search_provider,
                draft_client=draft_client,
                gmail_sender=gmail_sender,
                resume_text_override=resume_text_override,
            )
        if args.command == "run":
            return command_run(
                ledger=ledger,
                contacts_by_key=contact_by_key,
                contact_keys=[
                    row["contact_key"]
                    for row in ledger.next_records(args.limit, start_row=args.start_row)
                ],
                config=config,
                send_enabled=args.send,
                test_to=args.test_to,
                input_func=input_func,
                output_func=output_func,
                search_provider=search_provider,
                draft_client=draft_client,
                gmail_sender=gmail_sender,
                resume_text_override=resume_text_override,
            )
        if args.command == "retry":
            contact = contact_by_email.get(args.email.lower())
            if not contact:
                output_func(f"No recruiter found for {args.email}")
                return 1
            return command_run(
                ledger=ledger,
                contacts_by_key=contact_by_key,
                contact_keys=[contact.key],
                config=config,
                send_enabled=args.send,
                test_to=args.test_to,
                input_func=input_func,
                output_func=output_func,
                search_provider=search_provider,
                draft_client=draft_client,
                gmail_sender=gmail_sender,
                resume_text_override=resume_text_override,
            )
    finally:
        ledger.close()
    parser.error(f"Unsupported command: {args.command}")


def command_status(
    ledger: Ledger, contacts_by_key: dict[str, Contact], output_func: Printer
) -> int:
    counts = ledger.status_counts()
    output_func("Ledger status")
    for status in sorted(counts):
        output_func(f"- {status}: {counts[status]}")
    next_rows = ledger.next_records(5)
    if not next_rows:
        output_func("No pending recruiters.")
        return 0
    output_func("Next recruiters")
    for row in next_rows:
        contact = contacts_by_key.get(str(row["contact_key"]))
        if not contact:
            continue
        output_func(
            f"- Row {contact.row_number}: {contact.full_name} at "
            f"{contact.company} <{contact.work_email}>"
        )
    return 0


def command_start(
    *,
    ledger: Ledger,
    contacts_by_key: dict[str, Contact],
    config: BotConfig,
    input_func: Reader,
    output_func: Printer,
    search_provider,
    draft_client,
    gmail_sender,
    resume_text_override: str | None,
) -> int:
    output_func("Resume Bot guided start")
    output_func(f"Workbook: {config.workbook_path}")
    output_func(f"Resume: {config.resume_pdf_path}")
    output_status_summary(ledger, output_func)
    output_func("")
    output_func("What do you want to do?")
    output_func("1. Continue from where I left off")
    output_func("2. Start from a row number")
    output_func("3. Find someone by name, email, or company")
    output_func("4. Show status")
    output_func("5. Quit")
    mode = input_func("Choose 1-5: ").strip().lower() or "1"

    if mode in {"5", "q", "quit"}:
        output_func("No changes made.")
        return 0
    if mode == "4":
        return command_status(ledger, contacts_by_key, output_func)
    if mode == "3":
        contact_keys = choose_contact_keys_by_search(
            ledger=ledger,
            contacts_by_key=contacts_by_key,
            input_func=input_func,
            output_func=output_func,
        )
        if not contact_keys:
            return 0
        send_enabled, test_to = choose_send_mode(input_func=input_func, output_func=output_func)
        limit = len(contact_keys)
    else:
        start_row = None
        if mode == "2":
            start_row = choose_start_row(input_func=input_func, output_func=output_func)
        send_enabled, test_to = choose_send_mode(input_func=input_func, output_func=output_func)
        limit = choose_batch_size(input_func=input_func, output_func=output_func)
        contact_keys = [
            row["contact_key"]
            for row in ledger.next_records(
                limit,
                start_row=start_row,
                include_approved=send_enabled,
            )
        ]

    return command_run(
        ledger=ledger,
        contacts_by_key=contacts_by_key,
        contact_keys=contact_keys,
        config=config,
        send_enabled=send_enabled,
        test_to=test_to,
        input_func=input_func,
        output_func=output_func,
        search_provider=search_provider,
        draft_client=draft_client,
        gmail_sender=gmail_sender,
        resume_text_override=resume_text_override,
    )


def output_status_summary(ledger: Ledger, output_func: Printer) -> None:
    counts = ledger.status_counts()
    if not counts:
        output_func("Progress: no recruiters loaded yet.")
        return
    parts = [f"{status}: {counts[status]}" for status in sorted(counts)]
    output_func("Progress: " + ", ".join(parts))


def choose_contact_keys_by_search(
    *,
    ledger: Ledger,
    contacts_by_key: dict[str, Contact],
    input_func: Reader,
    output_func: Printer,
) -> list[str]:
    query = input_func("Type a name, email, or company: ").strip().lower()
    if not query:
        output_func("No search entered.")
        return []
    matches: list[tuple[Contact, str]] = []
    for contact in sorted(contacts_by_key.values(), key=lambda item: item.row_number):
        haystack = " ".join(
            [
                contact.full_name,
                contact.company,
                contact.work_email,
                contact.linkedin,
            ]
        ).lower()
        if query not in haystack:
            continue
        record = ledger.get_record(contact.key)
        status = str(record["status"]) if record is not None else "pending"
        matches.append((contact, status))
    if not matches:
        output_func(f"No matches found for {query!r}.")
        return []
    output_func("Matches")
    for index, (contact, status) in enumerate(matches[:10], start=1):
        output_func(
            f"{index}. Row {contact.row_number}: {contact.full_name} | "
            f"{contact.company} | {contact.work_email} | {status}"
        )
    choice = input_func("Choose a number, or press Enter to cancel: ").strip()
    if not choice:
        output_func("Cancelled.")
        return []
    try:
        selected_index = int(choice)
    except ValueError:
        output_func("Invalid choice.")
        return []
    if selected_index < 1 or selected_index > min(len(matches), 10):
        output_func("Invalid choice.")
        return []
    return [matches[selected_index - 1][0].key]


def choose_send_mode(*, input_func: Reader, output_func: Printer) -> tuple[bool, str]:
    output_func("")
    output_func("Send mode")
    output_func("1. Draft only")
    output_func("2. Test send to one email address")
    output_func("3. Real send to recruiters")
    choice = input_func("Choose 1-3: ").strip() or "1"
    if choice == "2":
        test_to = input_func("Test recipient email: ").strip()
        return True, test_to
    if choice == "3":
        return True, ""
    return False, ""


def choose_batch_size(*, input_func: Reader, output_func: Printer) -> int:
    raw_limit = input_func("How many recruiters this session? [5]: ").strip()
    if not raw_limit:
        return 5
    try:
        limit = int(raw_limit)
    except ValueError:
        output_func("Invalid number, using 5.")
        return 5
    if limit < 1:
        output_func("Batch size must be at least 1, using 1.")
        return 1
    return limit


def choose_start_row(*, input_func: Reader, output_func: Printer) -> int | None:
    raw_row = input_func("Start from Excel row number: ").strip()
    try:
        row_number = int(raw_row)
    except ValueError:
        output_func("Invalid row, continuing from the beginning.")
        return None
    if row_number < 2:
        output_func("Row numbers start at 2 because row 1 has headers.")
        return 2
    return row_number


def command_run(
    *,
    ledger: Ledger,
    contacts_by_key: dict[str, Contact],
    contact_keys: list[str],
    config: BotConfig,
    send_enabled: bool,
    test_to: str | None,
    input_func: Reader,
    output_func: Printer,
    search_provider,
    draft_client,
    gmail_sender,
    resume_text_override: str | None,
) -> int:
    if not contact_keys:
        output_func("No recruiters are queued for processing.")
        return 0
    if search_provider is None:
        from resume_bot.search import FreeSearchProvider

        search_provider = FreeSearchProvider()
    from resume_bot.search import HttpUrlChecker

    url_checker = HttpUrlChecker()
    if draft_client is None:
        if not config.gemini_api_key:
            output_func("Missing GEMINI_API_KEY. Set it in the environment or .env.")
            return 1
        from resume_bot.gemini import GeminiDraftClient

        draft_client = GeminiDraftClient(api_key=config.gemini_api_key, model=config.gemini_model)
    if send_enabled and gmail_sender is None:
        from resume_bot.gmail import GmailSender

        gmail_sender = GmailSender(
            credentials_path=config.gmail_credentials_path,
            token_path=config.gmail_token_path,
            from_email=config.from_email,
        )

    resume_text = resume_text_override or extract_resume_text(config.resume_pdf_path)
    for contact_key in contact_keys:
        contact = contacts_by_key.get(contact_key)
        if not contact:
            output_func(f"Skipping unknown contact key: {contact_key}")
            continue
        action = process_contact(
            contact=contact,
            ledger=ledger,
            search_provider=search_provider,
            url_checker=url_checker,
            draft_client=draft_client,
            gmail_sender=gmail_sender,
            resume_text=resume_text,
            resume_pdf_path=config.resume_pdf_path,
            workbook_path=config.workbook_path,
            send_enabled=send_enabled,
            test_to=test_to or "",
            input_func=input_func,
            output_func=output_func,
        )
        record = ledger.get_record(contact.key)
        if record is not None:
            sync_record_to_workbook(config.workbook_path, record)
        if action == "quit":
            return 0
    return 0


def process_contact(
    *,
    contact: Contact,
    ledger: Ledger,
    search_provider,
    url_checker,
    draft_client,
    gmail_sender,
    resume_text: str,
    resume_pdf_path: Path,
    workbook_path: Path,
    send_enabled: bool,
    test_to: str,
    input_func: Reader,
    output_func: Printer,
) -> str:
    output_func("")
    output_func(f"Recruiter: {contact.full_name} | {contact.company} | {contact.work_email}")
    output_func(f"LinkedIn URL: {contact.linkedin or 'N/A'}")
    try:
        output_func("Status: scanning recruiter and company context")
        research = research_contact(contact, search_provider, url_checker=url_checker)
        ledger.mark_researched(contact.key, research)
        output_func(f"Pages scanned: {len(research.pages_scanned)}")
        for page in research.pages_scanned:
            output_func(f"  - {page}")
        output_func(f"Roles found: {len(research.roles_found)}")
        for role in research.roles_found:
            output_func(f"  - {role.title} [{role.source}]")

        output_func("Status: crafting email")
        draft = draft_client.generate_draft(contact, research, resume_text)
        ledger.mark_drafted(contact.key, draft)
        output_func("Email subject")
        output_func(draft.subject)
        output_func("Email body")
        output_func(draft.body)

        action = prompt_for_action(
            send_enabled=send_enabled,
            input_func=input_func,
            output_func=output_func,
        )
        if action == "e":
            draft = edit_draft(draft, input_func=input_func, output_func=output_func)
            ledger.mark_drafted(contact.key, draft)
            output_func("Edited draft")
            output_func(draft.subject)
            output_func(draft.body)
            action = prompt_for_action(
                send_enabled=send_enabled,
                input_func=input_func,
                output_func=output_func,
            )
        if action == "s":
            if send_enabled:
                send_to = test_to or contact.work_email
                if test_to:
                    output_func(
                        f"Test send enabled: sending to {test_to} instead of "
                        f"{contact.work_email}"
                    )
                output_func("Status: sending Gmail message")
                message_id = gmail_sender.send_draft(send_to, draft, resume_pdf_path)
                if test_to:
                    ledger.mark_test_sent(contact.key, message_id, draft, sent_to=send_to)
                else:
                    ledger.mark_sent(contact.key, message_id, draft, sent_to=send_to)
                output_func(f"Sent message id: {message_id or 'unknown'}")
            else:
                ledger.mark_approved(contact.key, draft)
                output_func("Draft approved and saved. Run again with --send to send it.")
            return "continue"
        if action == "d":
            ledger.mark_denied(contact.key, "User denied sending.")
            output_func("Draft denied.")
            return "continue"
        if action == "k":
            ledger.mark_skipped(contact.key, "User skipped for now.")
            output_func("Skipped.")
            return "continue"
        if action == "q":
            output_func("Stopping run.")
            return "quit"
        ledger.mark_skipped(contact.key, f"Unknown action: {action}")
        output_func(f"Skipped due to unknown action: {action}")
        return "continue"
    except Exception as exc:  # pragma: no cover - exercised in CLI tests with fakes
        ledger.mark_failed(contact.key, str(exc))
        output_func(f"Failed: {exc}")
        return "continue"


def prompt_for_action(*, send_enabled: bool, input_func: Reader, output_func: Printer) -> str:
    if send_enabled:
        prompt = "[s] send, [e] edit, [d] deny, [k] skip, [q] quit: "
    else:
        output_func("Send mode is off, so [s] will approve and save the draft without sending.")
        prompt = "[s] approve, [e] edit, [d] deny, [k] skip, [q] quit: "
    return input_func(prompt).strip().lower() or "k"


def edit_draft(draft: DraftEmail, *, input_func: Reader, output_func: Printer) -> DraftEmail:
    new_subject = input_func("New subject (leave blank to keep current): ").strip() or draft.subject
    output_func("Enter the new email body. Finish with a single '.' on its own line.")
    body_lines: list[str] = []
    while True:
        line = input_func("")
        if line.strip() == ".":
            break
        body_lines.append(line)
    new_body = "\n".join(body_lines).strip() or draft.body
    return DraftEmail(subject=new_subject, body=new_body)


def _apply_cli_overrides(config: BotConfig, args: argparse.Namespace) -> BotConfig:
    if args.workbook_path:
        config.workbook_path = Path(args.workbook_path).resolve()
    if args.resume_path:
        config.resume_pdf_path = Path(args.resume_path).resolve()
    if args.db_path:
        config.database_path = Path(args.db_path).resolve()
    if args.model:
        config.gemini_model = args.model
    return config
