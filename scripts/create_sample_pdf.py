"""
Generates data/raw_docs/sample_prior_authorization_policy.pdf: a SYNTHETIC,
multi-page health-plan policy used to demonstrate PDF ingestion with
page-accurate citations. Each page holds different facts on purpose.
Run:  python -m scripts.create_sample_pdf
"""
import fitz

from backend.config.settings import RAW_DOCS_DIR

HEADER = "SYNTHETIC DOCUMENT - FOR DEMONSTRATION ONLY. NOT REAL INSURANCE OR CLINICAL GUIDANCE."

PAGES = [
    """Riverside Health Plan (fictional)
Prior Authorization Policy
Policy ID: PA-104, Version 2.0
Effective Date: 01 April 2025

1. Purpose
This policy defines which services need approval from the health plan before they are provided, and how quickly those requests are decided.

2. Scope
This policy applies to all members enrolled in Riverside Health Plan commercial products. It does not apply to members enrolled through government programmes, who follow Policy PA-200.""",

    """3. Services Requiring Prior Authorization
Non-emergency MRI and CT scans require prior authorization.
Admission to an inpatient rehabilitation facility requires prior authorization.
Specialty drugs costing more than INR 50,000 per month require prior authorization.

4. Decision Timelines
Standard prior authorization requests are decided within 5 business days of receiving complete information.
Urgent prior authorization requests are decided within 72 hours.
If information is missing, the plan contacts the requesting provider within 2 business days.""",

    """5. Emergency Services
Emergency services never require prior authorization.
For an emergency admission, the hospital must notify the plan within 48 hours of admission.

6. Appeals
A member may appeal a denied prior authorization within 30 days of the denial notice.
Standard appeals are decided within 15 days. Expedited appeals are decided within 72 hours.

7. Clinical Decisions
This policy governs coverage approval only. Treatment decisions remain the responsibility of the treating clinician.""",
]


def main():
    doc = fitz.open()
    for number, body in enumerate(PAGES, start=1):
        page = doc.new_page()  # A4-ish default
        page.insert_textbox(fitz.Rect(56, 40, 540, 70), HEADER, fontsize=8, fontname="helv")
        page.insert_textbox(fitz.Rect(56, 80, 540, 780), body, fontsize=11, fontname="helv")
        page.insert_textbox(fitz.Rect(56, 800, 540, 820), f"Page {number} of {len(PAGES)}", fontsize=8, fontname="helv")
    out = RAW_DOCS_DIR / "sample_prior_authorization_policy.pdf"
    doc.save(out)
    print(f"Wrote {out} ({len(PAGES)} pages)")


if __name__ == "__main__":
    main()
