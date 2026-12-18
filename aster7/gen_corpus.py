"""Generate the Aster 7 messy product corpus (fictional company: Halden Mobile).

Run: python3 gen_corpus.py  -> writes ./corpus/
Everything here is fictional. Values conflict on purpose.
"""

import csv
import json
import os
import shutil

from docx import Document
from docx.shared import Pt
from openpyxl import Workbook
from pptx import Presentation
from pptx.util import Inches
from pptx.util import Pt as PPt
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "corpus")


def path(name):
    return os.path.join(OUT, name)


def docx_doc(name, title, blocks, core_date=None):
    d = Document()
    d.styles["Normal"].font.size = Pt(10.5)
    d.add_heading(title, level=1)
    for kind, val in blocks:
        if kind == "h":
            d.add_heading(val, level=2)
        elif kind == "p":
            d.add_paragraph(val)
        elif kind == "b":
            d.add_paragraph(val, style="List Bullet")
        elif kind == "t":
            t = d.add_table(rows=0, cols=len(val[0]))
            t.style = "Table Grid"
            for row in val:
                cells = t.add_row().cells
                for c, v in zip(cells, row):
                    c.text = v
    d.save(path(name))


def pdf_doc(name, title, blocks):
    ss = getSampleStyleSheet()
    story = [Paragraph(title, ss["Title"]), Spacer(1, 8)]
    for kind, val in blocks:
        if kind == "h":
            story += [Spacer(1, 6), Paragraph(val, ss["Heading2"])]
        elif kind == "p":
            story.append(Paragraph(val, ss["BodyText"]))
        elif kind == "b":
            story.append(Paragraph("- " + val, ss["BodyText"]))
        elif kind == "t":
            story.append(Table(val))
    SimpleDocTemplate(path(name), pagesize=A4, title=title).build(story)


def write(name, text):
    with open(path(name), "w", encoding="utf-8") as f:
        f.write(text)


def xlsx(name, sheet, rows):
    wb = Workbook()
    ws = wb.active
    ws.title = sheet
    for r in rows:
        ws.append(r)
    wb.save(path(name))


def pptx_deck(name, slides):
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    for s in slides:
        slide = prs.slides.add_slide(prs.slide_layouts[5])
        slide.shapes.title.text = s["title"]
        top = Inches(1.5)
        if "bullets" in s:
            tb = slide.shapes.add_textbox(Inches(0.7), top, Inches(12), Inches(4))
            tf = tb.text_frame
            tf.word_wrap = True
            for i, b in enumerate(s["bullets"]):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.text = b
                p.font.size = PPt(20)
            top = Inches(1.5 + 0.6 * len(s["bullets"]))
        if "table" in s:
            rows = s["table"]
            shp = slide.shapes.add_table(
                len(rows), len(rows[0]), Inches(0.7), top, Inches(12), Inches(0.5 * len(rows))
            )
            for r, row in enumerate(rows):
                for c, v in enumerate(row):
                    shp.table.cell(r, c).text = v
        if "notes" in s:
            slide.notes_slide.notes_text_frame.text = s["notes"]
    prs.save(path(name))


def build():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)

    # D01 stale draft PRD (codenames only)
    docx_doc(
        "PRD_Kestrel_v0.3_DRAFT.docx",
        "Project Kestrel - Product Requirements (DRAFT v0.3)",
        [
            (
                "p",
                "Owner: Priya Raman (Product). Last edited 2026-05-12. Status: DRAFT, not reviewed.",
            ),
            ("h", "Scope"),
            (
                "p",
                "Kestrel is the 2027 phone family. Working codenames: K1 (base), K2 (Pro), K3 (Pro Max). "
                "K0 (Lite) is under evaluation and may be added if margins allow.",
            ),
            ("h", "Draft hardware targets"),
            (
                "t",
                [
                    ["Item", "K1", "K2", "K3"],
                    ["Display (diagonal)", "6.1 in", "6.3 in", "6.7 in"],
                    ["Memory (RAM)", "8 GB", "8 GB", "12 GB"],
                    [
                        "Storage tiers",
                        "64 / 128 / 256 GB",
                        "128 / 256 / 512 GB",
                        "256 / 512 GB / 1 TB",
                    ],
                    ["Battery target", "3,800 mAh", "4,200 mAh", "4,900 mAh"],
                    ["Wired charging", "30W", "35W", "40W"],
                    ["Ingress protection", "IP67", "IP67", "IP67"],
                ],
            ),
            ("h", "Timing"),
            ("p", "Target announce window: late January 2027, subject to carrier certification."),
            (
                "p",
                "Open question: do we keep the Heron (Aster 6) chargers in the box? Probably not.",
            ),
        ],
    )

    # D02 current PRD + D03 exact duplicate
    prd_blocks = [
        (
            "p",
            "Owner: Priya Raman (Product). Version 1.2, approved 2026-11-03. Supersedes all v0.x drafts.",
        ),
        ("h", "1. Lineup"),
        (
            "p",
            "The Aster 7 lineup has three models: Aster 7 (codename K1), Aster 7 Pro (codename K2) and "
            "Aster 7 Pro Max (codename K3). Together they are Project Kestrel.",
        ),
        ("p", "Aster 7 Lite (K0) was cancelled on 2026-07-08 and is out of scope for this launch."),
        ("p", "Positioning: the Aster 7 family replaces the Aster 6 family (codename Heron)."),
        ("h", "2. Specifications"),
        (
            "t",
            [
                ["Spec", "Aster 7", "Aster 7 Pro", "Aster 7 Pro Max"],
                ["Display (diagonal)", "6.1-inch", "6.3-inch", "6.8-inch"],
                ["Memory (RAM)", "8 GB", "12 GB", "12 GB"],
                [
                    "Storage options",
                    "128 GB, 256 GB",
                    "256 GB, 512 GB, 1 TB",
                    "256 GB, 512 GB, 1 TB",
                ],
                ["Battery (rated)", "3,900 mAh", "4,300 mAh", "5,000 mAh"],
                ["Wired charging (max)", "35W", "40W", "45W"],
                ["Processor", "Halden L7", "Halden L7 Pro", "Halden L7 Pro"],
                ["Rear telephoto", "None", "3x optical", "5x optical"],
                ["Water and dust", "IP68", "IP68", "IP68"],
                ["Weight", "172 g", "189 g", "221 g"],
                [
                    "Software support",
                    "5 years of OS and security updates",
                    "5 years of OS and security updates",
                    "5 years of OS and security updates",
                ],
            ],
        ),
        ("h", "3. Launch"),
        (
            "p",
            "Announcement: January 19, 2027. General availability: January 29, 2027, all three models.",
        ),
        (
            "p",
            "Pricing is owned by Finance; see the pricing proposal thread. Claims must come from the Claims Register.",
        ),
    ]
    docx_doc(
        "PRD_Aster7_Family_v1.2.docx", "Aster 7 Family - Product Requirements v1.2", prd_blocks
    )
    shutil.copy(path("PRD_Aster7_Family_v1.2.docx"), path("Copy of PRD_Aster7_Family_v1.2.docx"))

    # D04 older launch deck
    pptx_deck(
        "Aster7_Launch_Deck_v2.pptx",
        [
            {
                "title": "Aster 7 family - launch narrative (v2, internal, 2026-09-22)",
                "bullets": ["Draft for PMM review. Numbers not final."],
            },
            {
                "title": "Meet the family",
                "bullets": [
                    "Aster 7 - the everyday hero",
                    "Aster 7 Pro - pro cameras, compact size",
                    "Aster 7 Pro Max - biggest screen, longest battery",
                ],
            },
            {
                "title": "Spec highlights",
                "table": [
                    ["", "Aster 7", "Aster 7 Pro", "Aster 7 Pro Max"],
                    ["Screen size", '6.1"', '6.3"', '6.7"'],
                    ["RAM", "8GB", "12GB", "16GB"],
                    ["Video playback", "22 hrs", "26 hrs", "up to 33 hrs"],
                ],
                "notes": "Pro Max memory TBC with Finance - 16GB adds $18 to the BOM. 33 hrs pending legal.",
            },
            {
                "title": "Cameras",
                "bullets": [
                    "New 48MP main sensor across the lineup",
                    "5x telephoto on Pro and Pro Max",
                ],
            },
            {
                "title": "Performance",
                "bullets": ["Halden L7 and L7 Pro chips", "GPU up to 40% faster than Aster 6"],
            },
            {
                "title": "Pricing (proposed)",
                "table": [
                    ["Model", "US price"],
                    ["Aster 7", "$699"],
                    ["Aster 7 Pro", "$999"],
                    ["Aster 7 Pro Max", "$1,199"],
                ],
            },
            {
                "title": "Timeline",
                "bullets": ["Announce: Jan 19, 2027", "On shelves: Jan 29, 2027"],
            },
        ],
    )

    # D05 meeting notes (markdown, informal)
    write(
        "2026-10-14_Kestrel_spec_review_notes.md",
        """# Kestrel spec review - 2026-10-14

Attendees: Priya (PM), Tomasz (HW), Ana (PMM), Wei (Finance)

## Decisions
- K3 panel: vendor swap to SolenDisplay. New panel is 6.78" diagonal, we market it as 6.8". Deck v2 still says 6.7, Ana to fix.
- K2 RAM: agreed to go 12GB (was 8GB). Wei: cost absorbed in Pro margin.
- K3 RAM stays at 12GB. The 16GB option was rejected (BOM +$18).
- Telephoto: K2 stays 3x. 5x is K3 only. Marketing to stop saying "5x on both Pros".
- K0 / Lite: dead since July, remove it from every deck.

## Open
- K3 battery: cell vendor rating is 5,050 mAh typical / 4,925 mAh rated. PRD says 5,000. Which number goes on the brief? Tomasz to confirm.
- Charger in box: no (same as Heron).

Action items: Ana - update deck; Priya - PRD v1.2; Tomasz - battery number.
""",
    )

    # D06 messy plain-text notes
    write(
        "2026-11-20_launch_sync.txt",
        """launch sync 11/20  (notes by ana, rough)

- PMM: product brief due 12/15 -> slipped to 1/5
- legal: CLM-007 still pending. do NOT use "33 hrs" anywhere until cleared
- K-fam announce date may move, waiting on carrier cert (Marta sending email)
- Aster 6 EOS: retail wants A6 Pro on shelves until June '27, policy says March. Wei to confirm
- colors: Pro Max ships in Slate, Dune, Glacier. base Aster 7 in 5 colors (names tbd)
- reminder: no codenames in anything customer facing
""",
    )

    # D07 launch date change email (with quoted older text)
    write(
        "email_Aster7_launch_dates_moved.eml",
        """From: Marta Kowalski <marta.kowalski@halden.example>
To: aster7-launch@halden.example
Date: Wed, 2 Dec 2026 17:42:10 +0000
Subject: Aster 7 launch dates moved (carrier certification)

Team,

Carrier certification for two US carriers slipped, so we are moving the plan:

- Announcement moves from January 19 to January 26, 2027.
- General availability moves from January 29 to February 5, 2027 for all three models.
- Pre-orders open January 26 at 9:00 PT.

Please update every deck, brief and FAQ. The PRD dates are now out of date.

Marta
Launch PMO

> On 10 Nov 2026, Marta Kowalski wrote:
> Current plan of record: announce Jan 19, GA Jan 29. No change expected.
""",
    )

    # D08 pricing thread (approval on top)
    write(
        "email_Aster7_pricing_proposal.eml",
        """From: Daniel Osei <daniel.osei@halden.example>
To: Wei Zhang <wei.zhang@halden.example>
Cc: aster7-launch@halden.example
Date: Fri, 27 Nov 2026 09:15:03 +0000
Subject: RE: Aster 7 US pricing proposal

Approved. Go with $1,149 for the Pro Max. Base and Pro as proposed.

Daniel Osei
VP, Devices

-----Original Message-----
From: Wei Zhang
Sent: 25 Nov 2026
Subject: Aster 7 US pricing proposal

Proposed US starting prices (pending exec approval):
Aster 7 from $699
Aster 7 Pro from $999
Aster 7 Pro Max from $1,149 (down from $1,199 in the v2 deck, to protect volume)
""",
    )

    # D09 claims register
    xlsx(
        "Claims_Register_Aster7.xlsx",
        "Claims",
        [
            ["Claim ID", "Claim text", "Applies to", "Status", "Substantiation", "Last updated"],
            [
                "CLM-001",
                "All-day battery life",
                "All Aster 7 models",
                "Approved",
                "Lab test LT-221",
                "2026-10-02",
            ],
            [
                "CLM-002",
                "Up to 30 hours video playback",
                "Aster 7 Pro Max",
                "Approved",
                "Lab test LT-240",
                "2026-10-20",
            ],
            [
                "CLM-003",
                "Up to 26 hours video playback",
                "Aster 7 Pro",
                "Approved",
                "Lab test LT-240",
                "2026-10-20",
            ],
            [
                "CLM-004",
                "Up to 22 hours video playback",
                "Aster 7",
                "Approved",
                "Lab test LT-240",
                "2026-10-20",
            ],
            [
                "CLM-005",
                "Charge to 50% in about 20 minutes",
                "Aster 7 Pro Max",
                "Approved",
                "45W adapter, sold separately - footnote required",
                "2026-10-20",
            ],
            [
                "CLM-006",
                "The fastest-charging phone in its class",
                "Aster 7 Pro Max",
                "Rejected",
                "Insufficient competitive data",
                "2026-10-27",
            ],
            [
                "CLM-007",
                "Up to 33 hours video playback",
                "Aster 7 Pro Max",
                "Pending legal review",
                "Lab test LT-255 (new firmware)",
                "2026-11-18",
            ],
            [
                "CLM-008",
                "Brightest display ever on an Aster phone",
                "Aster 7 Pro, Aster 7 Pro Max",
                "Approved",
                "2,600 nits peak (outdoor)",
                "2026-10-20",
            ],
            [
                "CLM-009",
                "Industry's brightest smartphone display",
                "Aster 7 Pro Max",
                "Rejected",
                "Not supportable",
                "2026-10-27",
            ],
            [
                "CLM-010",
                "GPU up to 2x faster than Aster 6 Pro",
                "Aster 7 Pro, Aster 7 Pro Max",
                "Approved",
                "Benchmark BM-31",
                "2026-11-04",
            ],
            [
                "CLM-011",
                "GPU up to 40% faster than Aster 6",
                "All Aster 7 models",
                "Withdrawn",
                "Replaced by CLM-010",
                "2026-11-04",
            ],
            [
                "CLM-012",
                "Most durable Aster ever",
                "All Aster 7 models",
                "Approved",
                "Drop test DT-77",
                "2026-10-02",
            ],
        ],
    )

    # D10 messaging guidelines (PDF)
    pdf_doc(
        "Messaging_Guidelines_Aster7.pdf",
        "Aster 7 Messaging Guidelines (2026-10-30)",
        [
            ("h", "Naming"),
            ("b", "Always use full model names: Aster 7, Aster 7 Pro, Aster 7 Pro Max."),
            ("b", "Never use codenames (Kestrel, K1, K2, K3) in external materials."),
            ("b", "Refer to the family as the Aster 7 lineup."),
            ("h", "Voice"),
            ("b", "Tagline: See more. Carry less."),
            (
                "b",
                "Do not use superlatives such as fastest, best or brightest unless the claim is approved in the Claims Register.",
            ),
            ("h", "Battery"),
            ("b", "Battery claims must cite hours of video playback, not mAh."),
        ],
    )

    # D11 previous generation brief (contamination trap)
    pdf_doc(
        "Aster6_Product_Brief_2025.pdf",
        "Aster 6 Product Brief (launch: February 11, 2025)",
        [
            ("p", "Codename Heron. Models: Aster 6 and Aster 6 Pro."),
            (
                "t",
                [
                    ["Spec", "Aster 6", "Aster 6 Pro"],
                    ["Display", "6.1-inch", "6.7-inch"],
                    ["RAM", "6 GB", "8 GB"],
                    ["Battery", "3,700 mAh", "4,800 mAh"],
                    ["Telephoto", "None", "3x optical"],
                    ["US price", "$649", "$949"],
                ],
            ),
            (
                "p",
                "Key message: the Aster 6 Pro brings a 6.7-inch display and all-day battery to the Pro line.",
            ),
        ],
    )

    # D12 lifecycle policy (PDF)
    pdf_doc(
        "Device_Lifecycle_Policy_2026.pdf",
        "Halden Device Lifecycle Policy (rev. 2026-03)",
        [
            ("p", "General rule: phones receive 5 years of security updates from launch."),
            ("h", "Current schedule"),
            ("b", "Aster 6 and Aster 6 Pro: end of sale 2027-03-31."),
            ("b", "Aster 6 family: end of software support 2030-02-28."),
            ("b", "Aster 5: end of software support 2028-09-30."),
        ],
    )

    # D13 hardware spec sheet CSV
    with open(path("HW_spec_sheet_K-series_rev4.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["code", "subsystem", "parameter", "value", "unit", "updated"])
        for r in [
            ["K1", "display", "diagonal", "6.12", "inch", "2026-10-28"],
            ["K2", "display", "diagonal", "6.27", "inch", "2026-10-28"],
            ["K3", "display", "diagonal", "6.78", "inch", "2026-10-28"],
            ["K1", "memory", "LPDDR5X", "8", "GB", "2026-10-28"],
            ["K2", "memory", "LPDDR5X", "12", "GB", "2026-10-28"],
            ["K3", "memory", "LPDDR5X", "12", "GB", "2026-10-28"],
            ["K3", "battery", "typical capacity", "5050", "mAh", "2026-10-28"],
            ["K3", "battery", "rated capacity", "4925", "mAh", "2026-10-28"],
            ["K3", "charging", "max wired", "45", "W", "2026-10-28"],
        ]:
            w.writerow(r)

    # D14 Slack export
    msgs = [
        ("2026-09-30T10:02:00Z", "tomasz", "heads up: K3 might go 16GB, finance looking at it"),
        ("2026-09-30T10:05:00Z", "ana", "lunch?"),
        (
            "2026-10-14T16:40:00Z",
            "priya",
            'spec review done: K2 -> 12GB, K3 stays 12GB, K3 panel 6.78" (market as 6.8)',
        ),
        (
            "2026-11-21T09:11:00Z",
            "ana",
            "anyone know if the 33hr claim is cleared? deck v2 still uses it",
        ),
        ("2026-11-21T09:30:00Z", "legal-bot", "CLM-007 status: Pending legal review"),
        ("2026-12-03T08:00:00Z", "sam", "who took the projector from the Kestrel room again"),
        (
            "2026-12-09T14:22:00Z",
            "wei",
            "A6 Pro EOS extended to 2027-06-30 (retail channel only). Base Aster 6 stays 2027-03-31.",
        ),
        (
            "2026-12-10T11:05:00Z",
            "priya",
            "reminder: GA is Feb 5 now, not Jan 29. update your stuff",
        ),
    ]
    with open(path("slack_kestrel-launch_export.json"), "w") as f:
        json.dump(
            {
                "channel": "#kestrel-launch",
                "messages": [{"ts": t, "user": u, "text": x} for t, u, x in msgs],
            },
            f,
            indent=2,
        )

    # D15 stale retail FAQ
    docx_doc(
        "Retail_Training_FAQ_DRAFT.docx",
        "Aster 7 Retail Training FAQ (DRAFT, 2026-08-20)",
        [
            ("p", "For store staff. Draft - do not distribute."),
            ("h", "Q: How much memory does the Aster 7 Pro have?"),
            ("p", "A: The Aster 7 Pro has 8 GB of RAM, same as the Aster 6 Pro."),
            ("h", "Q: When can customers buy it?"),
            ("p", "A: In stores from January 29, 2027."),
            ("h", "Q: Does the Pro have 5x zoom?"),
            ("p", "A: Yes, both Pro models have a 5x telephoto camera."),
            ("h", "Q: Is there a cheaper model?"),
            ("p", "A: An Aster 7 Lite is planned for spring."),
        ],
    )

    # D16 unrelated product PRD (distractor)
    docx_doc(
        "Orion_Tab_2_PRD.docx",
        "Orion Tab 2 - Product Requirements v1.0 (codename Osprey)",
        [
            ("p", "Owner: Lena Fischer. Tablet line, 2027."),
            (
                "t",
                [
                    ["Spec", "Orion Tab 2"],
                    ["Display", "11-inch"],
                    ["RAM", "12 GB"],
                    ["Battery", "8,000 mAh"],
                    ["Charging", "45W"],
                    ["Launch", "March 16, 2027"],
                ],
            ),
            ("p", "Orion Tab 2 shares the Halden L7 Pro chip with the Aster 7 Pro."),
        ],
    )

    # D17 facilities email (lexical trap: Kestrel + Jan 26)
    write(
        "email_Kestrel_room_booking.eml",
        """From: Facilities <facilities@halden.example>
To: sam.ito@halden.example
Date: Thu, 3 Dec 2026 07:55:41 +0000
Subject: Booking confirmed: Kestrel Room, January 26, 2027

Your booking is confirmed.
Room: Kestrel Room (4th floor, seats 12)
Date: January 26, 2027, 9:00-11:00
Equipment: projector, video bar. Please return the projector after use.
""",
    )

    # D18 newsletter (light distractor)
    write(
        "Company_newsletter_Dec2026.md",
        """# Halden Monthly - December 2026

- Big month ahead: the Aster 7 lineup launches soon. Watch this space!
- Holiday party: December 19 at the Riverside venue.
- Orion Tab 2 enters engineering validation (EVT).
- New parental leave policy now live on the intranet.
""",
    )

    # D19 supplier email (display panel)
    write(
        "email_SolenDisplay_panel_quote.eml",
        """From: Jonas Berg <jonas.berg@solendisplay.example>
To: tomasz.nowak@halden.example
Date: Thu, 8 Oct 2026 12:30:00 +0000
Subject: Quote - panel SD-678 for K3

Hi Tomasz,

As discussed, panel SD-678 is a 6.78-inch LTPO OLED, 2,600 nits peak (outdoor), 1-120 Hz.
Unit price and lead time are in the attached quote (not included here).

Best,
Jonas
""",
    )

    # D20 roadmap
    xlsx(
        "Product_Roadmap_FY27.xlsx",
        "Roadmap",
        [
            ["Row ID", "Product", "Codename", "Milestone", "Date", "Status", "Updated"],
            [
                "RM-01",
                "Aster 7 family",
                "Kestrel",
                "Announce",
                "2027-01-19",
                "Committed",
                "2026-11-10",
            ],
            [
                "RM-02",
                "Aster 7 family",
                "Kestrel",
                "General availability",
                "2027-01-29",
                "Committed",
                "2026-11-10",
            ],
            ["RM-03", "Orion Tab 2", "Osprey", "Launch", "2027-03-16", "Planned", "2026-11-10"],
            [
                "RM-04",
                "Aster 6 / Aster 6 Pro",
                "Heron",
                "End of sale",
                "2027-03-31",
                "Planned",
                "2026-11-10",
            ],
            [
                "RM-05",
                "Aster 6 / Aster 6 Pro",
                "Heron",
                "End of support",
                "2030-02-28",
                "Planned",
                "2026-11-10",
            ],
            ["RM-06", "Aster 7 Lite", "K0", "Launch", "", "Cancelled", "2026-07-08"],
        ],
    )
    print("wrote", len(os.listdir(OUT)), "files to", OUT)


if __name__ == "__main__":
    build()
