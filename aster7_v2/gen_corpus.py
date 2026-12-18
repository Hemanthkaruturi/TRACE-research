"""Aster 7 messy product corpus, v2 (realistic document sizes). Fictional company: Halden Mobile.

Run: python3 gen_corpus.py  -> ./corpus/
Gold facts are written ONLY in this file, at fixed places inside long documents.
Filler comes from pools.py and must never state a gold fact.
"""
import csv, json, os, random, shutil
from xml.sax.saxutils import escape
from docx import Document
from docx.shared import Pt
from openpyxl import Workbook
from pptx import Presentation
from pptx.util import Inches, Pt as PPt
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, PageBreak
import pools as P

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "corpus")
R = random.Random(20261218)


def path(n): return os.path.join(OUT, n)


# ---------- writers ----------
def docx_doc(name, title, blocks):
    d = Document()
    d.styles["Normal"].font.size = Pt(10.5)
    d.add_heading(title, level=1)
    for kind, val in blocks:
        if kind == "h": d.add_heading(val, level=2)
        elif kind == "h3": d.add_heading(val, level=3)
        elif kind == "p": d.add_paragraph(val)
        elif kind == "b": d.add_paragraph(val, style="List Bullet")
        elif kind == "brk": d.add_page_break()
        elif kind == "t":
            t = d.add_table(rows=0, cols=len(val[0])); t.style = "Table Grid"
            for row in val:
                for c, v in zip(t.add_row().cells, row): c.text = v
    d.save(path(name))


def pdf_doc(name, title, blocks):
    ss = getSampleStyleSheet()
    story = [Paragraph(escape(title), ss["Title"]), Spacer(1, 8)]
    for kind, val in blocks:
        if kind == "h": story += [Spacer(1, 6), Paragraph(escape(val), ss["Heading2"])]
        elif kind == "p": story.append(Paragraph(escape(val), ss["BodyText"]))
        elif kind == "b": story.append(Paragraph(escape("- " + val), ss["BodyText"]))
        elif kind == "brk": story.append(PageBreak())
        elif kind == "t": story.append(Table(val))
    SimpleDocTemplate(path(name), pagesize=A4, title=title).build(story)


def write(name, text):
    with open(path(name), "w", encoding="utf-8") as f: f.write(text)


def xlsx(name, sheet, rows):
    wb = Workbook(); ws = wb.active; ws.title = sheet
    for r in rows: ws.append(r)
    wb.save(path(name))


def pptx_deck(name, slides):
    prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    for s in slides:
        sl = prs.slides.add_slide(prs.slide_layouts[5]); sl.shapes.title.text = s["title"]
        top = Inches(1.4)
        if s.get("bullets"):
            tf = sl.shapes.add_textbox(Inches(0.7), top, Inches(12), Inches(4)).text_frame; tf.word_wrap = True
            for i, b in enumerate(s["bullets"]):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph(); p.text = b; p.font.size = PPt(18)
            top = Inches(1.4 + 0.5 * len(s["bullets"]))
        if s.get("table"):
            rows = s["table"]
            tb = sl.shapes.add_table(len(rows), len(rows[0]), Inches(0.7), top, Inches(12), Inches(0.45 * len(rows))).table
            for r, row in enumerate(rows):
                for c, v in enumerate(row): tb.cell(r, c).text = v
        if s.get("notes"): sl.notes_slide.notes_text_frame.text = s["notes"]
    prs.save(path(name))


def eml(name, frm, to, date, subject, body, cc=None):
    head = f"From: {frm}\nTo: {to}\n" + (f"Cc: {cc}\n" if cc else "") + f"Date: {date}\nSubject: {subject}\nMIME-Version: 1.0\nContent-Type: text/plain; charset=utf-8\n\n"
    write(name, head + body)


SIG = ("\n--\n{n}\n{t}\nHalden Mobile | 400 Harbour Street, Floor {f}\n"
       "CONFIDENTIAL: This message and any attachments are intended only for the named recipients. "
       "If you received it in error, please delete it and tell the sender.\n")


def sig(n, t): return SIG.format(n=n, t=t, f=R.randint(2, 9))


def quote(text): return "\n".join("> " + l if l else ">" for l in text.splitlines())


# ---------- filler builders ----------
def user_stories(n, start=1):
    out = []
    for i in range(n):
        persona = R.choice(P.PERSONAS)[0].lower(); want, so = R.choice(P.STORIES)
        out.append(("h3", f"US-{start + i:03d}"))
        out.append(("p", f"As a {persona}, I want to {want} so that {so}."))
        for c in R.sample(P.CRITERIA, 3): out.append(("b", "Acceptance: " + c))
    return out


def req_table(prefix_counts):
    rows = [["ID", "Area", "Requirement", "Priority"]]
    for area, n in prefix_counts:
        for i in range(n):
            rows.append([f"REQ-{area}-{i + 1:03d}", area, R.choice(P.REQ_AREAS[area]), R.choice(["P0", "P1", "P1", "P2"])])
    return rows


def test_table(n, start=100):
    rows = [["Test ID", "Test", "Method", "Pass criteria", "Owner"]]
    for i in range(n):
        t = R.choice(P.TESTS)
        rows.append([f"TC-{start + i}", t[0], t[1], t[2], R.choice(["QA", "HW", "SW", "Imaging", "RF"])])
    return rows


def risk_table():
    rows = [["Risk", "Impact", "Mitigation", "Owner"]]
    for r in P.RISKS: rows.append([r[0], r[1], r[2], R.choice(list(P.PEOPLE.values()))])
    return rows


def personas():
    out = [("h", "Personas")]
    for n, d in P.PERSONAS: out += [("h3", n), ("p", d)]
    return out


def paras(k):
    return [("p", x) for x in R.sample(P.PARAS, k)]


def meeting_body(n_items):
    return [R.choice(P.MEETING_ITEMS).format(n=R.randint(2, 19)) for _ in range(n_items)]


def build():
    if os.path.exists(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)

    # ===== PRD v1.2 (current) =====
    prd = [
        ("p", "Owner: Priya Raman (Product). Version 1.2, approved 2026-11-03. Supersedes all v0.x drafts."),
        ("p", "Reviewers: Tomasz Nowak (Hardware), Ana Duarte (Product Marketing), Wei Zhang (Finance), Ravi Menon (Legal), Kenji Watanabe (Software)."),
        ("h", "1. Overview"),
        ("p", "This document defines the requirements for the 2027 Halden phone lineup. It is the single source of truth for "
              "engineering, marketing, retail and support. Where another document disagrees with this one, raise it in #kestrel-launch."),
        ("p", "Goals: grow the Pro share of the mix, close the camera gap with competitors in low light, and keep the base model "
              "the best value in its price band. Non-goals: a foldable form factor and a stylus."),
        ("h", "2. Lineup"),
        ("p", "The Aster 7 lineup has three models: Aster 7 (codename K1), Aster 7 Pro (codename K2) and "
              "Aster 7 Pro Max (codename K3). Together they are Project Kestrel."),
        ("p", "Aster 7 Lite (K0) was cancelled on 2026-07-08 and is out of scope for this launch."),
        ("p", "Positioning: the Aster 7 family replaces the Aster 6 family (codename Heron)."),
    ] + [("h", "Background research")] + paras(10) + personas() + [("h", "3. User stories")] + user_stories(70) + [
        ("brk", None), ("h", "4. Functional requirements"),
        ("p", "Priorities: P0 must ship, P1 should ship, P2 may ship. Requirements apply to all three models unless stated."),
        ("t", req_table([("CAM", 20), ("AUD", 12), ("CON", 16), ("SEC", 16), ("PWR", 16), ("DSP", 12), ("SW", 20), ("MFG", 8)])),
        ("h3", "Connectivity notes"),
        ("p", "REQ-CON-014: US models are eSIM-only; all other regions keep a physical nano-SIM tray plus eSIM."),
        ("p", "REQ-CON-003: All models support Wi-Fi 7 and Bluetooth 5.4."),
        ("h3", "Camera notes"),
        ("p", "REQ-CAM-001: 48 MP main camera on all models, with a 12 MP front camera."),
        ("h", "Software experience")] + paras(8) + [("h", "Security and privacy")] + paras(6) + [("h", "Enterprise")] + paras(6) + [("h", "5. Accessibility"),
        ("p", "Accessibility features ship in all launch languages unless noted. Live Captions are available in 12 languages at launch."),
        ("b", "Screen reader covers every first-party app and the setup flow."),
        ("b", "Hearing-aid streaming is supported for compatible devices."),
        ("b", "Switch control and voice control work from the first setup screen."),
        ("h", "6. Localization"),
        ("p", "At launch the software supports 42 languages. Wave 1 markets receive fully localised packaging and quick-start guides."),
        ("h", "7. Sustainability and repair"),
        ("p", "The frame uses 75% recycled aluminium. Packaging is plastic-free."),
        ("p", "Battery replacement service price: $99 for all models, through Halden service centres and authorised partners."),
        ("brk", None), ("h", "8. Test plan"),
        ("p", "The test plan below is the minimum for launch sign-off. QA owns the schedule; results are tracked in the QA dashboard."),
        ("t", test_table(80) + [["TC-180", "Drop test DT-77", "26 drops from 1.5 m onto steel", "No functional damage", "HW"]]),
        ("h", "Support and service")] + paras(6) + [("h", "9. Risks and dependencies"),
        ("t", risk_table()),
        ("brk", None), ("h", "Appendix A. Specifications"),
        ("p", "Values below are final for marketing unless the Claims Register or Finance states otherwise."),
        ("t", [["Spec", "Aster 7", "Aster 7 Pro", "Aster 7 Pro Max"],
               ["Display (diagonal)", "6.1-inch", "6.3-inch", "6.8-inch"],
               ["Memory (RAM)", "8 GB", "12 GB", "12 GB"],
               ["Storage options", "128 GB, 256 GB", "256 GB, 512 GB, 1 TB", "256 GB, 512 GB, 1 TB"],
               ["Battery (rated)", "3,900 mAh", "4,300 mAh", "5,000 mAh"],
               ["Wired charging (max)", "35W", "40W", "45W"],
               ["Processor", "Halden L7", "Halden L7 Pro", "Halden L7 Pro"],
               ["Rear telephoto", "None", "3x optical", "5x optical"],
               ["Water and dust", "IP68", "IP68", "IP68"],
               ["Weight", "172 g", "189 g", "221 g"],
               ["Software support", "5 years of OS and security updates", "5 years of OS and security updates",
                "5 years of OS and security updates"]]),
        ("h", "Appendix B. Launch"),
        ("p", "Announcement: January 19, 2027. General availability: January 29, 2027, all three models."),
        ("p", "Pricing is owned by Finance; see the pricing proposal thread. Claims must come from the Claims Register."),
        ("h", "Appendix C. Glossary"),
        ("p", "EVT, DVT, PVT: engineering, design and production validation tests. GA: general availability. "
              "EOS: end of sale. EOL: end of life. SKU: stock-keeping unit. PMM: product marketing manager."),
    ]
    docx_doc("PRD_Aster7_Family_v1.2.docx", "Aster 7 Family - Product Requirements v1.2", prd)
    shutil.copy(path("PRD_Aster7_Family_v1.2.docx"), path("Copy of PRD_Aster7_Family_v1.2.docx"))

    # ===== Draft PRD v0.3 (superseded) =====
    draft = [
        ("p", "Owner: Priya Raman (Product). Last edited 2026-05-12. Status: DRAFT, not reviewed."),
        ("h", "Scope"),
        ("p", "Kestrel is the 2027 phone family. Working codenames: K1 (base), K2 (Pro), K3 (Pro Max). "
              "K0 (Lite) is under evaluation and may be added if margins allow."),
    ] + [("h", "Background")] + paras(12) + personas() + [("h", "Early user stories")] + user_stories(65, start=500) + [
        ("h", "Draft requirements"), ("t", req_table([("CAM", 12), ("CON", 12), ("PWR", 12), ("SW", 12), ("SEC", 10)])), ("h", "Notes from research")] + paras(10) + [
        ("h", "Localization"), ("p", "Target: 38 languages at launch."),
        ("h", "Draft hardware targets"),
        ("t", [["Item", "K1", "K2", "K3"],
               ["Display (diagonal)", "6.1 in", "6.3 in", "6.7 in"],
               ["Memory (RAM)", "8 GB", "8 GB", "12 GB"],
               ["Storage tiers", "64 / 128 / 256 GB", "128 / 256 / 512 GB", "256 / 512 GB / 1 TB"],
               ["Battery target", "3,800 mAh", "4,200 mAh", "4,900 mAh"],
               ["Wired charging", "30W", "35W", "40W"],
               ["Ingress protection", "IP67", "IP67", "IP67"]]),
        ("h", "Timing"), ("p", "Target announce window: late January 2027, subject to carrier certification."),
        ("h", "Open questions"),
        ("b", "Do we keep the Heron (Aster 6) chargers in the box? Probably not."),
        ("b", "Is a fourth model viable at our cost targets?"),
        ("b", "Which wave 1 markets need localised packaging?"),
    ]
    docx_doc("PRD_Kestrel_v0.3_DRAFT.docx", "Project Kestrel - Product Requirements (DRAFT v0.3)", draft)

    # ===== Launch deck v2 (stale, 30 slides) =====
    def filler_slide(title):
        bl = [R.choice(P.MEETING_ITEMS).format(n=R.randint(2, 9)) for _ in range(4)]
        notes = " ".join(R.sample(P.PARAS, 3))
        return {"title": title, "bullets": bl, "notes": notes}
    slides = [{"title": "Aster 7 family - launch narrative (v2, internal, 2026-09-22)",
               "bullets": ["Draft for PMM review. Numbers not final."], "notes": "Owner: Ana Duarte."},
              filler_slide("Agenda"), filler_slide("Where we are"), filler_slide("Market context"),
              {"title": "Meet the family", "bullets": ["Aster 7 - the everyday hero", "Aster 7 Pro - pro cameras, compact size",
                                                       "Aster 7 Pro Max - biggest screen, longest battery"]},
              filler_slide("Who we are building for"), filler_slide("Customer insights"),
              {"title": "Spec highlights",
               "table": [["", "Aster 7", "Aster 7 Pro", "Aster 7 Pro Max"],
                         ["Screen size", "6.1\"", "6.3\"", "6.7\""],
                         ["RAM", "8GB", "12GB", "16GB"],
                         ["Video playback", "22 hrs", "26 hrs", "up to 33 hrs"]],
               "notes": "Pro Max memory TBC with Finance - 16GB adds $18 to the BOM. 33 hrs pending legal."},
              {"title": "Cameras", "bullets": ["New 48MP main sensor across the lineup", "5x telephoto on Pro and Pro Max"]},
              filler_slide("Camera story beats"),
              {"title": "Performance", "bullets": ["Halden L7 and L7 Pro chips", "GPU up to 40% faster than Aster 6"]},
              filler_slide("Software highlights"), filler_slide("Accessibility"), filler_slide("Sustainability story"),
              {"title": "Pricing (proposed)", "table": [["Model", "US price"], ["Aster 7", "$699"],
                                                        ["Aster 7 Pro", "$999"], ["Aster 7 Pro Max", "$1,199"]]},
              filler_slide("Campaign phases"), filler_slide("Channel plan"), filler_slide("Retail moments"),
              {"title": "Go-to-market waves", "bullets": ["Wave 1 on day one, wave 2 six weeks later"],
               "notes": "Wave 1: 28 countries on day one. Wave 2 adds the remaining markets."},
              filler_slide("PR and influencers"), filler_slide("Carrier partners"), filler_slide("Enterprise"),
              {"title": "Timeline", "bullets": ["Announce: Jan 19, 2027", "On shelves: Jan 29, 2027"]},
              filler_slide("Risks"), filler_slide("Measurement plan"), filler_slide("Open decisions"),
              filler_slide("Asks of leadership"), filler_slide("Appendix: research sources"),
              filler_slide("Appendix: competitive notes"), filler_slide("Appendix: glossary")]
    pptx_deck("Aster7_Launch_Deck_v2.pptx", slides)

    # ===== Meeting notes (14 files; two hold decisions) =====
    def notes_md(name, title, attendees, gold_lines, n_items, fmt="md"):
        items = meeting_body(n_items)
        for g in gold_lines: items.insert(R.randint(len(items) // 3, len(items)), g)
        head = f"# {title}\n\nAttendees: {attendees}\n\n## Discussion\n" if fmt == "md" else f"{title}\nattendees: {attendees}\n\n"
        body = "\n".join("- " + i for i in items) + "\n\n## Detail\n\n" + "\n\n".join(R.sample(P.PARAS, R.randint(9, 13)))
        tail = "\n\n## Action items\n" + "\n".join(f"- {R.choice(list(P.PEOPLE.values()))}: {R.choice(P.MEETING_ITEMS).split(';')[0].lower()}" for _ in range(5))
        write(name, head + body + tail + "\n")
    notes_md("2026-10-14_Kestrel_spec_review_notes.md", "Kestrel spec review - 2026-10-14",
             "Priya (PM), Tomasz (HW), Ana (PMM), Wei (Finance), Kenji (SW), Fatima (QA)",
             ['K3 panel: vendor swap to SolenDisplay. New panel is 6.78" diagonal, we market it as 6.8". Deck v2 still says 6.7, Ana to fix.',
              "K2 RAM: agreed to go 12GB (was 8GB). Wei: cost absorbed in Pro margin.",
              "K3 RAM stays at 12GB. The 16GB option was rejected (BOM +$18).",
              'Telephoto: K2 stays 3x. 5x is K3 only. Marketing to stop saying "5x on both Pros".',
              "K0 / Lite: dead since July, remove it from every deck.",
              "K3 battery: cell vendor rating is 5,050 mAh typical / 4,925 mAh rated. PRD says 5,000. Which number goes on the brief? Tomasz to confirm.",
              "Charger in box: no (same as Heron)."], 22)
    notes_md("2026-11-20_launch_sync.txt", "launch sync 11/20  (notes by ana, rough)", "ana, marta, wei, chloe, ravi",
             ["PMM: product brief due 12/15 -> slipped to 1/5",
              'legal: CLM-007 still pending. do NOT use "33 hrs" anywhere until cleared',
              "K-fam announce date may move, waiting on carrier cert (Marta sending email)",
              "Aster 6 EOS: retail wants A6 Pro on shelves until June '27, policy says March. Wei to confirm",
              "colors: Pro Max ships in Slate, Dune, Glacier. base Aster 7 in 5 colors (names tbd)",
              "reminder: no codenames in anything customer facing"], 18, fmt="txt")
    notes_md("2026-11-05_packaging_review_notes.md", "Packaging review - 2026-11-05", "Omar, Nadia, Ana, Chloe",
             ["Box contents: phone, USB-C to USB-C cable (1 m), SIM tool only for non-US SKUs. No charger."], 16)
    for d, t, who in [("2026-09-08", "PMM weekly", "Ana, Grace, Chloe"), ("2026-09-22", "Deck v2 review", "Ana, Priya, Daniel"),
                      ("2026-10-01", "Imaging sync", "Tomasz, Kenji"), ("2026-10-21", "Carrier certification sync", "Leo, Marta"),
                      ("2026-10-28", "Accessory partners", "Omar, Nadia"), ("2026-11-12", "Retail readiness", "Chloe, Ana, Sam"),
                      ("2026-11-26", "QA triage", "Fatima, Kenji"), ("2026-12-03", "PMM weekly", "Ana, Grace"),
                      ("2026-12-08", "Support readiness", "Sam, Chloe"), ("2026-12-10", "Orion Tab 2 EVT review", "Lena, Tomasz"),
                      ("2026-12-15", "Enterprise pilot", "Grace, Kenji")]:
        notes_md(f"{d}_{t.replace(' ', '_')}_notes.md", f"{t} - {d}", who, [], R.randint(18, 28))

    # ===== Slack export (~900 messages) =====
    gold = [("2026-09-30T10:02:00Z", "tomasz", "heads up: K3 might go 16GB, finance looking at it"),
            ("2026-10-14T16:40:00Z", "priya", "spec review done: K2 -> 12GB, K3 stays 12GB, K3 panel 6.78\" (market as 6.8)"),
            ("2026-11-21T09:11:00Z", "ana", "anyone know if the 33hr claim is cleared? deck v2 still uses it"),
            ("2026-11-21T09:30:00Z", "legal-bot", "CLM-007 status: Pending legal review"),
            ("2026-12-03T08:00:00Z", "sam", "who took the projector from the Kestrel room again"),
            ("2026-12-09T14:22:00Z", "wei", "A6 Pro EOS extended to 2027-06-30 (retail channel only). Base Aster 6 stays 2027-03-31."),
            ("2026-12-10T11:05:00Z", "priya", "reminder: GA is Feb 5 now, not Jan 29. update your stuff")]
    msgs = list(gold)
    for _ in range(2300):
        m, dd = R.randint(9, 12), R.randint(1, 28)
        ts = f"2026-{m:02d}-{dd:02d}T{R.randint(8, 19):02d}:{R.randint(0, 59):02d}:00Z"
        msgs.append((ts, R.choice(list(P.PEOPLE)), R.choice(P.SLACK_CHATTER).format(n=R.randint(1000, 9999))))
    msgs.sort()
    with open(path("slack_kestrel-launch_export.json"), "w") as f:
        json.dump({"channel": "#kestrel-launch", "messages": [{"ts": t, "user": u, "text": x} for t, u, x in msgs]}, f, indent=1)

    # ===== Emails =====
    older = ("Current plan of record: announce Jan 19, GA Jan 29. No change expected.\n"
             "Carrier labs have confirmed slots in the week of November 23.\n" + sig("Marta Kowalski", "Launch PMO"))
    eml("email_Aster7_launch_dates_moved.eml", "Marta Kowalski <marta.kowalski@halden.example>", "aster7-launch@halden.example",
        "Wed, 2 Dec 2026 17:42:10 +0000", "Aster 7 launch dates moved (carrier certification)",
        "Team,\n\nCarrier certification for two US carriers slipped, so we are moving the plan:\n\n"
        "- Announcement moves from January 19 to January 26, 2027.\n"
        "- General availability moves from January 29 to February 5, 2027 for all three models.\n"
        "- Pre-orders open January 26 at 9:00 PT.\n"
        "- Wave 1 is now 24 countries; Turkey, Mexico, Chile and Thailand move to wave 2.\n\n"
        "Please update every deck, brief and FAQ. The PRD dates are now out of date.\n"
        "I will send a revised launch calendar invite by Friday. If your team has external commitments tied to the old dates "
        "(press embargoes, retail installs, influencer shipments), list them in the tracker so we can re-plan them together.\n"
        + sig("Marta Kowalski", "Launch PMO") + "\nOn 10 Nov 2026, Marta Kowalski wrote:\n" + quote(older) + "\n")
    eml("email_carrier_certification_status.eml", "Leo Brandt <leo.brandt@halden.example>", "marta.kowalski@halden.example",
        "Mon, 30 Nov 2026 19:03:44 +0000", "Carrier certification status - first pass results",
        "Marta,\n\nNorthstar Wireless and Bluepeak Mobile both failed the first certification pass on VoLTE handover and "
        "emergency-call routing. Fixes are in firmware build 7.0.41. Retest slots are booked; expect results in about two weeks.\n\n"
        "The other carriers passed. Detailed logs are in the RF share under /cert/2026-11.\n"
        "Recommendation: plan for a one-week slip of announcement and GA.\n" + sig("Leo Brandt", "RF and Carrier Certification"),
        cc="tomasz.nowak@halden.example")
    proposal = ("Proposed US starting prices (pending exec approval):\nAster 7 from $699\nAster 7 Pro from $999\n"
                "Aster 7 Pro Max from $1,149 (down from $1,199 in the v2 deck, to protect volume)\n\n"
                "Rationale: competitive pricing review attached (not included); component cost increases are absorbed in the Pro margin.\n"
                + sig("Wei Zhang", "Finance, Devices"))
    eml("email_Aster7_pricing_proposal.eml", "Daniel Osei <daniel.osei@halden.example>", "Wei Zhang <wei.zhang@halden.example>",
        "Fri, 27 Nov 2026 09:15:03 +0000", "RE: Aster 7 US pricing proposal",
        "Approved. Go with $1,149 for the Pro Max. Base and Pro as proposed.\n" + sig("Daniel Osei", "VP, Devices")
        + "\n-----Original Message-----\nFrom: Wei Zhang\nSent: 25 Nov 2026\nSubject: Aster 7 US pricing proposal\n\n" + proposal,
        cc="aster7-launch@halden.example")
    eml("email_SolenDisplay_panel_quote.eml", "Jonas Berg <jonas.berg@solendisplay.example>", "tomasz.nowak@halden.example",
        "Thu, 8 Oct 2026 12:30:00 +0000", "Quote - panel SD-678 for K3",
        "Hi Tomasz,\n\nAs discussed, panel SD-678 is a 6.78-inch LTPO OLED, 2,600 nits peak (outdoor), 1-120 Hz.\n"
        "Unit price and lead time are in the attached quote (not included here). Payment terms: net 60. Incoterms: FCA Busan.\n"
        "Minimum order quantity applies per quarter. Engineering samples ship within ten working days of PO.\n\nBest,\nJonas\n"
        "--\nJonas Berg | Key Account Manager | SolenDisplay\n")
    eml("email_Kestrel_room_booking.eml", "Facilities <facilities@halden.example>", "sam.ito@halden.example",
        "Thu, 3 Dec 2026 07:55:41 +0000", "Booking confirmed: Kestrel Room, January 26, 2027",
        "Your booking is confirmed.\nRoom: Kestrel Room (4th floor, seats 12)\nDate: January 26, 2027, 9:00-11:00\n"
        "Equipment: projector, video bar. Please return the projector after use.\n")
    for i, (room, day) in enumerate([("Heron Room", "December 14, 2026"), ("Osprey Room", "January 12, 2027"), ("Kestrel Room", "February 5, 2027")]):
        eml(f"email_room_booking_{i + 2}.eml", "Facilities <facilities@halden.example>", f"{R.choice(list(P.PEOPLE))}@halden.example",
            "Fri, 4 Dec 2026 08:1%d:00 +0000" % i, f"Booking confirmed: {room}, {day}",
            f"Your booking is confirmed.\nRoom: {room}\nDate: {day}, 14:00-15:00\nCatering: none.\n")
    eml("email_retail_training_schedule.eml", "Chloe Martin <chloe.martin@halden.example>", "retail-leads@halden.example",
        "Tue, 8 Dec 2026 10:20:00 +0000", "Aster 7 store staff training schedule",
        "Hi all,\n\nStore staff training runs January 18-22, 2027, in two-hour sessions per store. The training deck and FAQ "
        "will be refreshed after the PRD and claims are final; do not use the August FAQ draft.\n\n"
        "Each store lead should nominate two trainers by December 18. Trainers attend a train-the-trainer session the week before.\n"
        + sig("Chloe Martin", "Retail Programs"))
    eml("email_legal_claims_review_reminder.eml", "Ravi Menon <ravi.menon@halden.example>", "aster7-launch@halden.example",
        "Mon, 16 Nov 2026 15:02:00 +0000", "Claims review: process reminder",
        "Team,\n\nA reminder that only claims marked Approved in the Claims Register may appear in external material. "
        "Rejected and withdrawn claims must be removed from all drafts. Pending claims stay internal until approved.\n\n"
        "Please submit new claims with substantiation at least ten working days before you need them.\n" + sig("Ravi Menon", "Legal, Devices"))

    # ===== Claims register (~120 rows) =====
    rows = [["Claim ID", "Product", "Claim text", "Applies to", "Status", "Substantiation", "Last updated"],
            ["CLM-001", "Aster 7", "All-day battery life", "All Aster 7 models", "Approved", "Lab test LT-221", "2026-10-02"],
            ["CLM-002", "Aster 7", "Up to 30 hours video playback", "Aster 7 Pro Max", "Approved", "Lab test LT-240", "2026-10-20"],
            ["CLM-003", "Aster 7", "Up to 26 hours video playback", "Aster 7 Pro", "Approved", "Lab test LT-240", "2026-10-20"],
            ["CLM-004", "Aster 7", "Up to 22 hours video playback", "Aster 7", "Approved", "Lab test LT-240", "2026-10-20"],
            ["CLM-005", "Aster 7", "Charge to 50% in about 20 minutes", "Aster 7 Pro Max", "Approved",
             "45W adapter, sold separately - footnote required", "2026-10-20"],
            ["CLM-006", "Aster 7", "The fastest-charging phone in its class", "Aster 7 Pro Max", "Rejected", "Insufficient competitive data", "2026-10-27"],
            ["CLM-007", "Aster 7", "Up to 33 hours video playback", "Aster 7 Pro Max", "Pending legal review", "Lab test LT-255 (new firmware)", "2026-11-18"],
            ["CLM-008", "Aster 7", "Brightest display ever on an Aster phone", "Aster 7 Pro, Aster 7 Pro Max", "Approved", "2,600 nits peak (outdoor)", "2026-10-20"],
            ["CLM-009", "Aster 7", "Industry's brightest smartphone display", "Aster 7 Pro Max", "Rejected", "Not supportable", "2026-10-27"],
            ["CLM-010", "Aster 7", "GPU up to 2x faster than Aster 6 Pro", "Aster 7 Pro, Aster 7 Pro Max", "Approved", "Benchmark BM-31", "2026-11-04"],
            ["CLM-011", "Aster 7", "GPU up to 40% faster than Aster 6", "All Aster 7 models", "Withdrawn", "Replaced by CLM-010", "2026-11-04"],
            ["CLM-012", "Aster 7", "Most durable Aster ever", "All Aster 7 models", "Approved", "Drop test DT-77", "2026-10-02"]]
    other = [("Orion Tab 2", ["Our thinnest tablet yet", "All-day battery for work and play", "Pencil latency under 10 ms",
                              "Desktop-class multitasking", "Studio-quality microphones"]),
             ("Aster Buds 3", ["Up to 8 hours listening", "Active noise cancellation", "Water resistant for workouts",
                               "Find-my-buds with precision tracking", "Lossless audio support"]),
             ("Halden Slate 14", ["Up to 18 hours of browsing", "Fanless and silent", "Our lightest laptop",
                                  "Wakes instantly from sleep", "Fastest Halden laptop ever"]),
             ("Aster 6", ["All-day battery life", "Up to 24 hours video playback", "Pro camera in your pocket",
                          "Water resistant", "Five years of updates"])]
    n = 13
    for prod, claims in other:
        for _ in range(27):
            rows.append([f"CLM-{n:03d}", prod, R.choice(claims), prod, R.choice(["Approved", "Approved", "Rejected", "Withdrawn", "Approved"]),
                         f"{R.choice(['Lab test LT-', 'Benchmark BM-', 'Survey SV-'])}{R.randint(100, 399)}", f"2026-{R.randint(1, 11):02d}-{R.randint(1, 28):02d}"])
            n += 1
    xlsx("Claims_Register_All_Products.xlsx", "Claims", rows)

    # ===== Spec sheet CSV (~400 rows) =====
    params = [("camera", "main sensor resolution", "MP", lambda c: "48"), ("camera", "front sensor resolution", "MP", lambda c: "12"),
              ("radio", "Wi-Fi standard", "", lambda c: "Wi-Fi 7"), ("radio", "Bluetooth version", "", lambda c: "5.4"),
              ("radio", "UWB", "", lambda c: "yes"), ("radio", "NFC", "", lambda c: "yes")]
    subs = {"audio": ["speaker count", "mic count", "max SPL"], "sensors": ["accelerometer range", "gyro range", "barometer"],
            "thermal": ["vapor chamber area", "graphite layers", "skin temp limit"], "haptics": ["actuator type", "LRA frequency"],
            "rf": ["LTE bands", "5G NR bands", "antenna count"], "mechanical": ["frame alloy", "button travel", "port"],
            "power": ["PMIC", "charge IC", "cycle target"], "imaging": ["ISP", "OIS axes", "lens elements main"],
            "display_driver": ["DDIC", "touch IC"], "security": ["secure element", "fingerprint module"]}
    with open(path("HW_spec_sheet_K-series_rev4.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["code", "subsystem", "parameter", "value", "unit", "updated"])
        gold_rows = [["K1", "display", "diagonal", "6.12", "inch"], ["K2", "display", "diagonal", "6.27", "inch"],
                     ["K3", "display", "diagonal", "6.78", "inch"], ["K1", "memory", "LPDDR5X", "8", "GB"],
                     ["K2", "memory", "LPDDR5X", "12", "GB"], ["K3", "memory", "LPDDR5X", "12", "GB"],
                     ["K3", "battery", "typical capacity", "5050", "mAh"], ["K3", "battery", "rated capacity", "4925", "mAh"],
                     ["K3", "charging", "max wired", "45", "W"]]
        allrows = [r + ["2026-10-28"] for r in gold_rows]
        for code in ["K1", "K2", "K3"]:
            for s, p, u, fn in params: allrows.append([code, s, p, fn(code), u, "2026-10-28"])
            for s, plist in subs.items():
                for p in plist:
                    for rev in range(4):
                        allrows.append([code, s, f"{p} (rev {rev + 1})", f"{R.choice(['A', 'B', 'C'])}{R.randint(10, 99)}", "",
                                        f"2026-{R.randint(5, 10):02d}-{R.randint(10, 28)}"])
        R.shuffle(allrows)
        for r in allrows: w.writerow(r)

    # ===== Messaging guidelines PDF =====
    mg = [("h", "Purpose"), ("p", "These guidelines apply to all external material for the Aster 7 lineup: web, retail, social, PR, "
                                  "carrier co-marketing and sales enablement. Legal review is required for every claim.")]
    for sec in ["Voice and tone", "Audience", "Channels", "Regional notes", "Imagery", "Accessibility in content"]:
        mg.append(("h", sec)); mg += paras(6)
    mg += [("h", "Naming"),
           ("b", "Always use full model names: Aster 7, Aster 7 Pro, Aster 7 Pro Max."),
           ("b", "Never use codenames (Kestrel, K1, K2, K3) in external materials."),
           ("b", "Refer to the family as the Aster 7 lineup."),
           ("h", "Voice"), ("b", "Tagline: See more. Carry less."),
           ("b", "Do not use superlatives such as fastest, best or brightest unless the claim is approved in the Claims Register."),
           ("h", "Battery"), ("b", "Battery claims must cite hours of video playback, not mAh."),
           ("h", "Sustainability"), ("b", "Say \"frame made with recycled aluminium\". Do not quote the percentage until the certificate is issued.")]
    for sec in ["Do and don't examples", "Legal footnotes", "Review process"]:
        mg.append(("h", sec)); mg += paras(4)
    pdf_doc("Messaging_Guidelines_Aster7.pdf", "Aster 7 Messaging Guidelines (2026-10-30)", mg)

    # ===== Aster 6 brief (previous generation) =====
    a6 = [("p", "Codename Heron. Models: Aster 6 and Aster 6 Pro. Launch: February 11, 2025."),
          ("t", [["Spec", "Aster 6", "Aster 6 Pro"], ["Display", "6.1-inch", "6.7-inch"], ["RAM", "6 GB", "8 GB"],
                 ["Battery", "3,700 mAh", "4,800 mAh"], ["Telephoto", "None", "3x optical"], ["US price", "$649", "$949"]]),
          ("p", "Key message: the Aster 6 Pro brings a 6.7-inch display and all-day battery to the Pro line.")]
    a6 += personas()
    for sec in ["Positioning", "Target customers", "Campaign", "Retail", "Support", "Results to date", "Lessons learned"]:
        a6.append(("h", sec)); a6 += paras(6)
    pdf_doc("Aster6_Product_Brief_2025.pdf", "Aster 6 Product Brief (launch: February 11, 2025)", a6)

    # ===== Lifecycle policy =====
    life = [("p", "General rule: phones receive 5 years of security updates from launch."),
            ("p", "Tablets and laptops follow the same rule. Accessories receive firmware updates for 3 years."),
            ("h", "Current schedule"),
            ("b", "Aster 6 and Aster 6 Pro: end of sale 2027-03-31."),
            ("b", "Aster 6 family: end of software support 2030-02-28."),
            ("b", "Aster 5: end of software support 2028-09-30."),
            ("b", "Orion Tab 1: end of sale 2027-05-31; end of software support 2029-04-30."),
            ("b", "Aster Buds 2: end of sale 2026-12-31."),
            ("h", "Definitions"), ("p", "End of sale: last day Halden ships the product to channels. End of software support: "
                                     "last security update. Repairs continue for two years after end of software support.")]
    for sec in ["Exceptions process", "Communication to customers", "Enterprise customers", "Regional law"]:
        life.append(("h", sec)); life += paras(4)
    pdf_doc("Device_Lifecycle_Policy_2026.pdf", "Halden Device Lifecycle Policy (rev. 2026-03)", life)

    # ===== Retail FAQ (stale) =====
    faq = [("p", "For store staff. Draft - do not distribute. Version 2026-08-20.")]
    generic = [("How do I transfer data from an old phone?", "Use the cable or wireless transfer in setup."),
               ("What is the return window?", "Standard store policy applies."),
               ("Can customers trade in old phones?", "Yes, through the trade-in program in participating stores."),
               ("Does the phone support dual SIM?", "Yes, using eSIM."),
               ("How do I start demo mode?", "Settings, Retail, Demo mode, using the store PIN."),
               ("Who handles repairs?", "Halden service centres and authorised partners.")]
    stale = [("How much memory does the Aster 7 Pro have?", "The Aster 7 Pro has 8 GB of RAM, same as the Aster 6 Pro."),
             ("When can customers buy it?", "In stores from January 29, 2027."),
             ("Does the Pro have 5x zoom?", "Yes, both Pro models have a 5x telephoto camera."),
             ("Is there a cheaper model?", "An Aster 7 Lite is planned for spring."),
             ("Is a charger included?", "Yes, a 20W charger is in the box."),
             ("Do US models have a SIM tray?", "Yes, every Aster 7 model has a physical SIM tray.")]
    qa = [P.GENERIC_QA[i % len(P.GENERIC_QA)] for i in range(150)]
    for s in stale: qa.insert(R.randint(5, len(qa)), s)
    for q, a in qa: faq += [("h3", "Q: " + q), ("p", "A: " + a + " " + R.choice(P.MEETING_ITEMS).format(n=2))]
    docx_doc("Retail_Training_FAQ_DRAFT.docx", "Aster 7 Retail Training FAQ (DRAFT, 2026-08-20)", faq)

    # ===== Roadmap (~60 rows) =====
    road = [["Row ID", "Product", "Codename", "Milestone", "Date", "Status", "Updated"],
            ["RM-01", "Aster 7 family", "Kestrel", "Announce", "2027-01-19", "Committed", "2026-11-10"],
            ["RM-02", "Aster 7 family", "Kestrel", "General availability", "2027-01-29", "Committed", "2026-11-10"],
            ["RM-03", "Orion Tab 2", "Osprey", "Launch", "2027-03-16", "Planned", "2026-11-10"],
            ["RM-04", "Aster 6 / Aster 6 Pro", "Heron", "End of sale", "2027-03-31", "Planned", "2026-11-10"],
            ["RM-05", "Aster 6 / Aster 6 Pro", "Heron", "End of support", "2030-02-28", "Planned", "2026-11-10"],
            ["RM-06", "Aster 7 Lite", "K0", "Launch", "", "Cancelled", "2026-07-08"]]
    prods = [("Halden Slate 14", "Merlin"), ("Aster Buds 3", "Wren"), ("Orion Tab 2", "Osprey"), ("Halden Watch 2", "Swift"),
             ("Aster 8 family", "Falcon"), ("Halden Hub", "Rook")]
    for i in range(54):
        p, c = R.choice(prods)
        road.append([f"RM-{i + 7:02d}", p, c, R.choice(["EVT", "DVT", "PVT", "Announce", "Launch", "Pricing review", "Claims lock"]),
                     f"{R.choice([2027, 2028])}-{R.randint(1, 12):02d}-{R.randint(1, 28):02d}", R.choice(["Planned", "Tentative", "Committed"]), "2026-11-10"])
    xlsx("Product_Roadmap_FY27.xlsx", "Roadmap", road)

    # ===== Distractor and near-miss documents =====
    orion = [("p", "Owner: Lena Fischer. Tablet line, 2027. Codename Osprey."),
             ("t", [["Spec", "Orion Tab 2"], ["Display", "11-inch"], ["RAM", "12 GB"], ["Battery", "8,000 mAh"],
                    ["Charging", "45W"], ["Launch", "March 16, 2027"]]),
             ("p", "Orion Tab 2 shares the Halden L7 Pro chip with the Aster 7 Pro.")] + personas() + [("h", "User stories")] \
        + user_stories(55, start=700) + [("h", "Background")] + paras(16) + [("h", "Requirements"), ("t", req_table([("CAM", 8), ("CON", 10), ("PWR", 10), ("SW", 14)]))]
    docx_doc("Orion_Tab_2_PRD.docx", "Orion Tab 2 - Product Requirements v1.0 (codename Osprey)", orion)

    slate = [("p", "Owner: Grace Liu. Laptop line, codename Merlin."),
             ("t", [["Spec", "Halden Slate 14"], ["Display", "14-inch"], ["Memory", "16 GB"], ["Storage", "512 GB, 1 TB"],
                    ["Battery", "Up to 18 hours"], ["Colours", "Slate, Silver"], ["Launch", "September 2027"]]),
             ("p", "The Slate 14 uses the same USB-C fast charging standard as the Aster 7 Pro Max.")] + [("h", "User stories")] \
        + user_stories(50, start=900) + [("h", "Background")] + paras(16) + [("h", "Requirements"), ("t", req_table([("SEC", 12), ("PWR", 12), ("SW", 14)]))]
    docx_doc("Halden_Slate_14_Laptop_PRD.docx", "Halden Slate 14 - Product Requirements (codename Merlin)", slate)

    case = [("p", "Owner: Omar Ali. Accessories for the Aster 7 lineup. Status: final for partner briefing."),
            ("p", "Cases are designed per model. Do not reuse Aster 6 Pro cases: camera and button positions changed."),
            ("t", [["Case", "Fits", "Outer dimensions (mm)", "Material"],
                   ["Clear case", "Aster 7", "149.6 x 73.0 x 9.9", "Polycarbonate"],
                   ["Clear case", "Aster 7 Pro", "152.4 x 74.1 x 10.2", "Polycarbonate"],
                   ["Leather case", "Aster 7 Pro Max", "165.8 x 79.6 x 10.6", "Leather"]])]
    for sec in ["Partner programme", "Packaging", "Testing", "Timeline", "Pricing guidance for partners"]:
        case.append(("h", sec)); case += paras(5)
    docx_doc("Aster7_Cases_and_Accessories_PRD.docx", "Aster 7 Cases and Accessories - Requirements", case)

    comp = [("p", "Prepared by Product Marketing for internal use. Prices are public list prices, US."),
            ("t", [["Competitor phone", "Display", "RAM", "Battery", "US price"],
                   ["Rival Nova Ultra", "6.7-inch", "16 GB", "5,000 mAh", "$1,199"],
                   ["Rival Nova", "6.2-inch", "8 GB", "4,000 mAh", "$799"],
                   ["Brightline X Pro", "6.8-inch", "12 GB", "5,500 mAh", "$1,099"],
                   ["Brightline X", "6.1-inch", "8 GB", "3,900 mAh", "$699"]]),
            ("p", "Rival Nova Ultra leads on memory; Brightline X Pro leads on battery. Our story should focus on camera and value.")]
    for sec in ["Market share", "Pricing moves", "Camera reviews", "Retail presence", "Software", "Risks", "Recommendations"]:
        comp.append(("h", sec)); comp += paras(6)
    pdf_doc("Competitive_Analysis_Q4_2026.pdf", "Competitive analysis - flagship phones, Q4 2026", comp)

    hr = [("p", "Applies to all employees from 2026-12-01.")]
    for sec in ["Eligibility", "Leave length", "How to apply", "Pay during leave", "Returning to work", "FAQ"]:
        hr.append(("h", sec)); hr += paras(5)
    docx_doc("HR_Parental_Leave_Policy_2026.docx", "Parental Leave Policy (2026)", hr)

    for i, (d, ttl) in enumerate([("2026-11-06", "Engineering status week 45"), ("2026-11-13", "Engineering status week 46"),
                                  ("2026-11-20", "Engineering status week 47"), ("2026-11-27", "Engineering status week 48"),
                                  ("2026-12-04", "Engineering status week 49")]):
        docx_doc(f"Eng_Status_{d}.docx", ttl, [("p", "Prepared by Kenji Watanabe.")] +
                 [("b", R.choice(P.MEETING_ITEMS).format(n=R.randint(2, 30))) for _ in range(30)] + [("h", "Detail")] + paras(8) +
                 [("t", test_table(12, start=300 + 20 * i))])

    write("Company_newsletter_Dec2026.md", "# Halden Monthly - December 2026\n\n- Big month ahead: the Aster 7 lineup launches soon. Watch this space!\n"
          "- Holiday party: December 19 at the Riverside venue.\n- Orion Tab 2 enters engineering validation (EVT).\n"
          "- New parental leave policy now live on the intranet.\n" + "".join(f"\n{x}\n" for x in R.sample(P.PARAS, 10)))
    write("Company_newsletter_Nov2026.md", "# Halden Monthly - November 2026\n\n- Halden Slate 14 design review complete.\n"
          + "".join(f"\n{x}\n" for x in R.sample(P.PARAS, 10)))

    # ===== More working documents (no gold facts) =====
    sup = [("p", "Owner: Sam Ito. Customer support readiness for the Aster 7 lineup.")]
    for sec in ["Staffing", "Channels", "Macros", "Escalation paths", "Known issues process", "Training", "Metrics"]:
        sup.append(("h", sec)); sup += paras(5)
    sup += [("h", "Draft macros"), ("t", [["Macro", "Use when"]] + [[f"MAC-{i:03d}", R.choice(P.GENERIC_QA)[0]] for i in range(60)])]
    docx_doc("Support_Readiness_Plan_Aster7.docx", "Aster 7 Support Readiness Plan", sup)
    press = [("p", "Owner: Grace Liu, Communications.")]
    for city in ["London", "Berlin", "Paris", "Madrid", "Tokyo", "Seoul", "Sydney", "New York"]:
        press.append(("h", city)); press += paras(3)
    docx_doc("Press_Tour_Plan_Aster7.docx", "Aster 7 Press Tour Plan", press)
    tasks = [["Task ID", "Workstream", "Task", "Owner", "Status", "Due (relative)"]]
    for i in range(180):
        tasks.append([f"LR-{i + 1:03d}", R.choice(["Product", "Marketing", "Retail", "Carriers", "Support", "Supply", "Legal"]),
                      R.choice(P.MEETING_ITEMS).format(n=R.randint(2, 20)).split(";")[0],
                      R.choice(list(P.PEOPLE.values())), R.choice(["Green", "Green", "Amber", "Red", "Done"]),
                      f"L-{R.randint(1, 60)} days"])
    xlsx("Launch_Readiness_Tracker.xlsx", "Tracker", tasks)
    print("wrote", len(os.listdir(OUT)), "files")


if __name__ == "__main__":
    build()
