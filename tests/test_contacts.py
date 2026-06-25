from pathlib import Path

from resume_bot.contacts import iter_contacts


def test_iter_contacts_reads_real_workbook() -> None:
    workbook = Path("data/Recruiters_Consultants_VICandNSW.xlsx")
    contacts = list(iter_contacts(workbook))
    assert len(contacts) > 100
    first = contacts[0]
    assert first.first_name == "Terri"
    assert first.last_name == "Kennie"
    assert first.company == "Arinco"
    assert first.work_email == "terri.kennie@arinco.com.au"
    assert "linkedin.com" in first.linkedin
