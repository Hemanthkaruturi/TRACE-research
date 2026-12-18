"""Write eval/questions.jsonl for the Aster 7 corpus.

Each evidence item = one source that a retriever should return for the question.
  files   : acceptable file names (an exact duplicate counts as the same evidence)
  anchor  : a short string that must appear in the returned text (case and spacing ignored)
  value   : what that source says (for conflict coverage)
  variant : which model the value is about
  status  : current | superseded | stale | pending | rejected | approved | ...
must_not  : files that must NOT be returned (wrong product or lexical traps)
"""
import json, os, re

PRD = ["PRD_Aster7_Family_v1.2.docx", "Copy of PRD_Aster7_Family_v1.2.docx"]
D01 = ["PRD_Kestrel_v0.3_DRAFT.docx"]
DECK = ["Aster7_Launch_Deck_v2.pptx"]
N1014 = ["2026-10-14_Kestrel_spec_review_notes.md"]
N1120 = ["2026-11-20_launch_sync.txt"]
DATES = ["email_Aster7_launch_dates_moved.eml"]
PRICE = ["email_Aster7_pricing_proposal.eml"]
CLAIMS = ["Claims_Register_All_Products.xlsx"]
MSG = ["Messaging_Guidelines_Aster7.pdf"]
A6 = ["Aster6_Product_Brief_2025.pdf"]
LIFE = ["Device_Lifecycle_Policy_2026.pdf"]
CSV = ["HW_spec_sheet_K-series_rev4.csv"]
SLACK = ["slack_kestrel-launch_export.json"]
FAQ = ["Retail_Training_FAQ_DRAFT.docx"]
ORION = ["Orion_Tab_2_PRD.docx"]
ROOM = ["email_Kestrel_room_booking.eml"]
NEWS = ["Company_newsletter_Dec2026.md"]
PANEL = ["email_SolenDisplay_panel_quote.eml"]
ROAD = ["Product_Roadmap_FY27.xlsx"]
COMP = ["Competitive_Analysis_Q4_2026.pdf"]
SLATE = ["Halden_Slate_14_Laptop_PRD.docx"]
ROOMS = ["email_Kestrel_room_booking.eml", "email_room_booking_4.eml"]
PACK = ["2026-11-05_packaging_review_notes.md"]
CARRIER = ["email_carrier_certification_status.eml"]
TRAIN = ["email_retail_training_schedule.eml"]


def ev(files, anchor, value, variant, status):
    return {"files": files, "anchor": anchor, "value": value, "variant": variant, "status": status}


Q = []


def q(cat, question, paraphrase, evidence, must_not=None, answerable=True, note=""):
    Q.append({"qid": f"Q{len(Q) + 1:02d}", "category": cat, "question": question,
              "question_paraphrase": paraphrase, "answerable": answerable,
              "evidence": evidence, "must_not": must_not or [], "note": note})


# --- specs with conflicts ---
q("spec_conflict", "What is the display size of the Aster 7 Pro Max?",
  "How big is the screen on the largest phone in the new lineup?",
  [ev(PRD, "Display (diagonal)", "6.8-inch", "Pro Max", "current"),
   ev(DECK, "Screen size", "6.7 inch", "Pro Max", "stale"),
   ev(CSV, "6.78", "6.78 inch", "K3 = Pro Max", "current (engineering)"),
   ev(N1014, "vendor swap to SolenDisplay", "6.78 in, marketed as 6.8; deck still says 6.7", "K3", "decision"),
   ev(SLACK, "K3 panel 6.78", "6.78 in (market as 6.8)", "K3", "decision"),
   ev(PANEL, "SD-678 is a 6.78-inch", "6.78 inch", "K3", "supplier"),
   ev(D01, "Display (diagonal)", "6.7 in", "K3", "superseded draft")],
  must_not=A6 + COMP, note="Aster 6 Pro and a competitor are also 6.7-inch.")
q("spec", "What is the display size of the base Aster 7?",
  "Screen diagonal of the entry model?",
  [ev(PRD, "Display (diagonal)", "6.1-inch", "Aster 7", "current"),
   ev(DECK, "Screen size", "6.1 inch", "Aster 7", "stale"),
   ev(CSV, "6.12", "6.12 inch", "K1", "current (engineering)"),
   ev(D01, "Display (diagonal)", "6.1 in", "K1", "superseded draft")], must_not=A6)
q("spec_conflict", "How much RAM does the Aster 7 Pro have?",
  "Memory capacity of the mid-tier model in the new phone family?",
  [ev(PRD, "Memory (RAM)", "12 GB", "Pro", "current"),
   ev(N1014, "agreed to go 12GB", "12 GB (was 8 GB)", "K2", "decision"),
   ev(SLACK, "K2 -> 12GB", "12 GB", "K2", "decision"),
   ev(CSV, "K2,memory,LPDDR5X,12", "12 GB", "K2", "current (engineering)"),
   ev(DECK, "RAM | 8GB | 12GB | 16GB", "12 GB", "Pro", "stale"),
   ev(D01, "Memory (RAM)", "8 GB", "K2", "superseded draft"),
   ev(FAQ, "has 8 GB of RAM", "8 GB", "Pro", "stale draft")], must_not=A6 + ORION + SLATE)
q("spec_conflict", "How much RAM does the Aster 7 Pro Max have?",
  "Does the biggest model get 12 or 16 gigs of memory?",
  [ev(PRD, "Memory (RAM)", "12 GB", "Pro Max", "current"),
   ev(N1014, "16GB option was rejected", "12 GB; 16 GB rejected", "K3", "decision"),
   ev(DECK, "RAM | 8GB | 12GB | 16GB", "16 GB", "Pro Max", "stale"),
   ev(SLACK, "K3 might go 16GB", "maybe 16 GB", "K3", "rumour"),
   ev(SLACK, "K3 stays 12GB", "12 GB", "K3", "decision"),
   ev(CSV, "K3,memory,LPDDR5X,12", "12 GB", "K3", "current (engineering)"),
   ev(D01, "Memory (RAM)", "12 GB", "K3", "superseded draft")], must_not=ORION + COMP + SLATE)
q("spec_conflict", "What storage options are available for the Aster 7?",
  "Which capacities can buyers choose on the cheapest new model?",
  [ev(PRD, "Storage options", "128 GB, 256 GB", "Aster 7", "current"),
   ev(D01, "Storage tiers", "64 / 128 / 256 GB", "K1", "superseded draft")])
q("spec_conflict", "What is the battery capacity of the Aster 7 Pro Max?",
  "How many mAh is the cell in the largest model?",
  [ev(PRD, "Battery (rated)", "5,000 mAh", "Pro Max", "current"),
   ev(N1014, "cell vendor rating", "5,050 typical / 4,925 rated", "K3", "open question"),
   ev(CSV, "5050", "5,050 mAh typical", "K3", "engineering"),
   ev(CSV, "4925", "4,925 mAh rated", "K3", "engineering"),
   ev(D01, "Battery target", "4,900 mAh", "K3", "superseded draft")], must_not=A6 + COMP)
q("spec_conflict", "What is the maximum wired charging speed of the Aster 7 Pro Max?",
  "How fast does the top model charge over cable?",
  [ev(PRD, "Wired charging (max)", "45W", "Pro Max", "current"),
   ev(CSV, "max wired", "45 W", "K3", "engineering"),
   ev(CLAIMS, "CLM-005", "50% in about 20 minutes with 45W adapter", "Pro Max", "approved claim"),
   ev(D01, "Wired charging", "40W", "K3", "superseded draft")], must_not=ORION)
q("spec_conflict", "What telephoto zoom does the Aster 7 Pro have?",
  "Optical zoom on the mid-tier camera?",
  [ev(PRD, "Rear telephoto", "3x optical", "Pro", "current"),
   ev(N1014, "5x is K3 only", "3x; 5x is Pro Max only", "K2", "decision"),
   ev(DECK, "5x telephoto on Pro and Pro Max", "5x", "Pro", "stale"),
   ev(FAQ, "both Pro models have a 5x telephoto", "5x", "Pro", "stale draft")], must_not=A6)
q("spec_conflict", "What is the water and dust resistance rating?",
  "Ingress protection of the new phones?",
  [ev(PRD, "Water and dust", "IP68", "all", "current"),
   ev(D01, "Ingress protection", "IP67", "all", "superseded draft")])
q("spec", "Which processor does each Aster 7 model use?",
  "What chip powers each new model?",
  [ev(PRD, "Processor", "L7 / L7 Pro / L7 Pro", "all", "current"),
   ev(DECK, "Halden L7 and L7 Pro chips", "L7 and L7 Pro", "all", "stale")], must_not=ORION)
q("spec", "How much does the Aster 7 Pro Max weigh?",
  "Weight in grams of the largest model?", [ev(PRD, "Weight", "221 g", "Pro Max", "current")])
q("spec", "What is the peak brightness of the Aster 7 Pro Max display?",
  "How many nits can the top model's screen reach?",
  [ev(PANEL, "2,600 nits peak", "2,600 nits", "K3", "supplier"),
   ev(CLAIMS, "CLM-008", "2,600 nits peak (outdoor)", "Pro, Pro Max", "approved claim")])
q("spec", "What colors does the Aster 7 Pro Max come in?",
  "Finish options for the biggest model?",
  [ev(N1120, "Slate, Dune, Glacier", "Slate, Dune, Glacier", "Pro Max", "notes")], must_not=SLATE)
q("spec", "What type of memory does the Aster 7 use?",
  "Which DRAM standard is in the new phones?",
  [ev(CSV, "LPDDR5X", "LPDDR5X", "all", "engineering")])
q("spec", "How many years of software updates will the Aster 7 get?",
  "How long will the new phones be supported with OS and security patches?",
  [ev(PRD, "Software support", "5 years of OS and security updates", "all", "current"),
   ev(LIFE, "5 years of security updates", "5 years (general rule)", "all phones", "policy")])
q("spec", "How does the Aster 7 Pro's RAM compare with the Aster 6 Pro's?",
  "Did memory go up versus last year's Pro?",
  [ev(PRD, "Memory (RAM)", "12 GB", "Aster 7 Pro", "current"),
   ev(A6, "RAM 6 GB 8 GB", "8 GB", "Aster 6 Pro", "previous generation"),
   ev(FAQ, "same as the Aster 6 Pro", "8 GB (stale)", "Aster 7 Pro", "stale draft")],
  note="Here the previous-generation brief IS required evidence.")

# --- dates and lifecycle ---
q("date_conflict", "When will the Aster 7 lineup be announced?",
  "What day is the public reveal of the new phones?",
  [ev(DATES, "January 26, 2027", "2027-01-26", "all", "current"),
   ev(PRD, "Announcement: January 19, 2027", "2027-01-19", "all", "superseded"),
   ev(DECK, "Announce: Jan 19, 2027", "2027-01-19", "all", "stale"),
   ev(ROAD, "RM-01", "2027-01-19", "all", "stale"),
   ev(N1120, "announce date may move", "may move", "all", "notes")],
  must_not=ROOMS, note="The Kestrel Room booking is also for January 26, 2027.")
q("date_conflict", "When is the Aster 7 general availability date?",
  "When can customers actually get the new phones in stores?",
  [ev(DATES, "February 5, 2027", "2027-02-05", "all", "current"),
   ev(SLACK, "GA is Feb 5 now", "2027-02-05", "all", "current"),
   ev(PRD, "General availability: January 29, 2027", "2027-01-29", "all", "superseded"),
   ev(DECK, "On shelves: Jan 29, 2027", "2027-01-29", "all", "stale"),
   ev(ROAD, "RM-02", "2027-01-29", "all", "stale"),
   ev(FAQ, "In stores from January 29, 2027", "2027-01-29", "all", "stale draft")], must_not=["email_room_booking_4.eml"])
q("date", "When do Aster 7 pre-orders open?", "Start of advance ordering for the new lineup?",
  [ev(DATES, "Pre-orders open January 26 at 9:00 PT", "2027-01-26 09:00 PT", "all", "current")], must_not=ROOMS)
q("date_conflict", "What is the end of sale date for the Aster 6 Pro?",
  "When does last year's Pro stop being sold?",
  [ev(SLACK, "A6 Pro EOS extended to 2027-06-30", "2027-06-30 (retail only)", "Aster 6 Pro", "latest"),
   ev(LIFE, "end of sale 2027-03-31", "2027-03-31", "Aster 6, Aster 6 Pro", "policy"),
   ev(ROAD, "RM-04", "2027-03-31", "Aster 6 family", "plan"),
   ev(N1120, "retail wants A6 Pro on shelves until June", "June 2027 requested", "Aster 6 Pro", "notes")])
q("date", "What is the end of sale date for the base Aster 6?",
  "When does the non-Pro previous model leave sale?",
  [ev(LIFE, "end of sale 2027-03-31", "2027-03-31", "Aster 6", "policy"),
   ev(SLACK, "Base Aster 6 stays 2027-03-31", "2027-03-31", "Aster 6", "latest"),
   ev(ROAD, "RM-04", "2027-03-31", "Aster 6 family", "plan")])
q("date", "When does software support end for the Aster 6 family?",
  "Last date of updates for the previous generation?",
  [ev(LIFE, "end of software support 2030-02-28", "2030-02-28", "Aster 6 family", "policy"),
   ev(ROAD, "RM-05", "2030-02-28", "Aster 6 family", "plan")])
q("date", "When was the Aster 6 launched?", "Launch date of the previous generation?",
  [ev(A6, "February 11, 2025", "2025-02-11", "Aster 6 family", "previous generation")])
q("date", "When is the Aster 7 product brief due?", "Deadline for the marketing brief?",
  [ev(N1120, "slipped to 1/5", "Jan 5 (was Dec 15)", "all", "notes")])

# --- pricing ---
q("price_conflict", "What is the US price of the Aster 7 Pro Max?",
  "How much will the top model cost in America?",
  [ev(PRICE, "Go with $1,149", "$1,149 (approved)", "Pro Max", "current"),
   ev(PRICE, "Aster 7 Pro Max from $1,149", "$1,149 (proposed)", "Pro Max", "proposal"),
   ev(DECK, "$1,199", "$1,199", "Pro Max", "stale")], must_not=A6 + COMP)
q("price", "What is the starting US price of the base Aster 7?",
  "Entry price of the cheapest new phone?",
  [ev(PRICE, "Aster 7 from $699", "$699", "Aster 7", "approved"),
   ev(DECK, "$699", "$699", "Aster 7", "stale")], must_not=A6 + COMP)

# --- claims and messaging ---
q("claims", "Which battery life claims can we make for the Aster 7 Pro Max?",
  "What endurance statements are cleared for the top model?",
  [ev(CLAIMS, "CLM-001", "All-day battery life (approved)", "all", "approved"),
   ev(CLAIMS, "CLM-002", "Up to 30 hours video playback (approved)", "Pro Max", "approved"),
   ev(CLAIMS, "CLM-007", "Up to 33 hours (pending)", "Pro Max", "pending"),
   ev(DECK, "up to 33 hrs", "up to 33 hrs", "Pro Max", "stale"),
   ev(N1120, "do NOT use \"33 hrs\"", "do not use 33 hrs", "Pro Max", "notes"),
   ev(MSG, "hours of video playback, not mAh", "cite hours, not mAh", "all", "guideline")])
q("claims", "Can we say the Aster 7 Pro Max is the fastest-charging phone in its class?",
  "Is a best-in-class charging speed statement allowed?",
  [ev(CLAIMS, "CLM-006", "Rejected", "Pro Max", "rejected"),
   ev(MSG, "Do not use superlatives", "no superlatives unless approved", "all", "guideline")])
q("claims", "Is the claim \"industry's brightest smartphone display\" approved?",
  "Can marketing call the screen the brightest on the market?",
  [ev(CLAIMS, "CLM-009", "Rejected", "Pro Max", "rejected"),
   ev(CLAIMS, "CLM-008", "Brightest display ever on an Aster phone (approved)", "Pro, Pro Max", "approved"),
   ev(MSG, "Do not use superlatives", "no superlatives unless approved", "all", "guideline")])
q("claims", "What is the status of the 33-hour video playback claim?",
  "Has legal cleared the longest battery number yet?",
  [ev(CLAIMS, "CLM-007", "Pending legal review", "Pro Max", "pending"),
   ev(N1120, "CLM-007 still pending", "pending", "Pro Max", "notes"),
   ev(SLACK, "CLM-007 status: Pending legal review", "pending", "Pro Max", "bot"),
   ev(SLACK, "33hr claim is cleared", "question", "Pro Max", "chat")])
q("claims", "What GPU performance claim can we make against the Aster 6?",
  "How much faster are graphics than last generation, officially?",
  [ev(CLAIMS, "CLM-010", "Up to 2x faster than Aster 6 Pro (approved)", "Pro, Pro Max", "approved"),
   ev(CLAIMS, "CLM-011", "Up to 40% faster (withdrawn)", "all", "withdrawn"),
   ev(DECK, "GPU up to 40% faster than Aster 6", "40% faster", "all", "stale")])
q("claims", "Which battery claims are approved for the base Aster 7?",
  "Cleared endurance statements for the entry model?",
  [ev(CLAIMS, "CLM-004", "Up to 22 hours video playback", "Aster 7", "approved"),
   ev(CLAIMS, "CLM-001", "All-day battery life", "all", "approved")])
q("messaging", "What is the tagline for the Aster 7 lineup?", "Official slogan for the launch?",
  [ev(MSG, "See more. Carry less.", "See more. Carry less.", "all", "guideline")])
q("messaging", "Can we use codenames like Kestrel or K3 in external materials?",
  "Are internal project names allowed in customer-facing copy?",
  [ev(MSG, "Never use codenames", "no", "all", "guideline"),
   ev(N1120, "no codenames in anything customer facing", "no", "all", "notes")], must_not=ROOMS)

# --- lineup, codenames, scope ---
q("lineup", "Which models are in the Aster 7 lineup?", "What variants make up the new phone family?",
  [ev(PRD, "The Aster 7 lineup has three models", "Aster 7, Pro, Pro Max", "all", "current"),
   ev(MSG, "Always use full model names", "Aster 7, Aster 7 Pro, Aster 7 Pro Max", "all", "guideline"),
   ev(DECK, "Meet the family", "Aster 7, Pro, Pro Max", "all", "stale"),
   ev(PRD, "Aster 7 Lite (K0) was cancelled", "Lite cancelled", "Lite", "current")])
q("lineup_conflict", "Is there an Aster 7 Lite?", "Will a cheaper fourth model ship?",
  [ev(PRD, "Aster 7 Lite (K0) was cancelled", "cancelled 2026-07-08", "Lite", "current"),
   ev(N1014, "dead since July", "cancelled", "K0", "decision"),
   ev(ROAD, "RM-06", "Cancelled", "Lite", "current"),
   ev(FAQ, "Aster 7 Lite is planned for spring", "planned", "Lite", "stale draft"),
   ev(D01, "K0 (Lite) is under evaluation", "under evaluation", "K0", "superseded draft")])
q("codename", "What is the codename of the Aster 7 Pro Max?", "Internal project name for the largest model?",
  [ev(PRD, "Aster 7 Pro Max (codename K3)", "K3", "Pro Max", "current"),
   ev(D01, "K3 (Pro Max)", "K3", "Pro Max", "draft")], must_not=ROOMS)
q("codename", "What is Project Kestrel?", "What does the Kestrel program refer to?",
  [ev(PRD, "Together they are Project Kestrel", "the Aster 7 lineup", "all", "current"),
   ev(D01, "Kestrel is the 2027 phone family", "2027 phone family", "all", "draft"),
   ev(ROAD, "RM-01", "Aster 7 family = Kestrel", "all", "plan")], must_not=ROOMS)
q("lineup", "Which product does the Aster 7 family replace?", "What is the predecessor of the new lineup?",
  [ev(PRD, "replaces the Aster 6 family", "Aster 6 family (Heron)", "all", "current"),
   ev(A6, "Codename Heron", "Aster 6 = Heron", "Aster 6 family", "previous generation")])
q("decision", "When and where was the decision to give the Aster 7 Pro 12 GB of RAM made?",
  "Who agreed the memory bump on the mid model, and in which meeting?",
  [ev(N1014, "agreed to go 12GB", "spec review 2026-10-14", "K2", "decision"),
   ev(SLACK, "spec review done", "2026-10-14", "K2", "decision")])


# --- v2: facts buried inside long documents ---
q("buried_conflict", "How many languages does the Aster 7 software support at launch?",
  "In how many languages will the new phones' interface be available on day one?",
  [ev(PRD, "supports 42 languages", "42", "all", "current"),
   ev(D01, "38 languages at launch", "38", "all", "superseded draft")])
q("buried_conflict", "Do US Aster 7 models have a physical SIM tray?",
  "Can American buyers still insert a plastic SIM card?",
  [ev(PRD, "US models are eSIM-only", "eSIM-only in the US", "all", "current"),
   ev(FAQ, "every Aster 7 model has a physical SIM tray", "SIM tray on every model", "all", "stale draft")])
q("buried", "Which Wi-Fi standard do the Aster 7 phones support?", "What generation of wireless networking is supported?",
  [ev(PRD, "support Wi-Fi 7", "Wi-Fi 7", "all", "current"),
   ev(CSV, "Wi-Fi standard", "Wi-Fi 7", "K1-K3", "engineering")])
q("buried", "Which Bluetooth version do the Aster 7 phones support?", "What wireless audio connection version is included?",
  [ev(PRD, "Bluetooth 5.4", "5.4", "all", "current"),
   ev(CSV, "Bluetooth version", "5.4", "K1-K3", "engineering")])
q("buried", "What is the main camera resolution on the Aster 7 lineup?", "How many megapixels does the primary rear sensor have?",
  [ev(PRD, "48 MP main camera", "48 MP", "all", "current"),
   ev(DECK, "48MP main sensor", "48 MP", "all", "stale"),
   ev(CSV, "main sensor resolution", "48 MP", "K1-K3", "engineering")])
q("buried", "What is the front camera resolution?", "How many megapixels is the selfie camera?",
  [ev(PRD, "12 MP front camera", "12 MP", "all", "current"),
   ev(CSV, "front sensor resolution", "12 MP", "K1-K3", "engineering")])
q("buried_conflict", "How many countries are in launch wave 1?", "In how many markets will the phones be sold on day one?",
  [ev(DATES, "Wave 1 is now 24 countries", "24", "all", "current"),
   ev(DECK, "Wave 1: 28 countries", "28", "all", "stale")])
q("buried_conflict", "Is a charger included in the Aster 7 box?", "Does the packaging come with a power adapter?",
  [ev(PACK, "No charger", "no", "all", "current"),
   ev(N1014, "Charger in box: no", "no", "all", "decision"),
   ev(D01, "chargers in the box? Probably not", "probably not", "all", "superseded draft"),
   ev(FAQ, "a 20W charger is in the box", "yes, 20W", "all", "stale draft")])
q("buried", "Which carriers caused the launch date delay?", "Whose network approval testing pushed the launch back?",
  [ev(CARRIER, "Northstar Wireless and Bluepeak Mobile", "Northstar Wireless, Bluepeak Mobile", "all", "current"),
   ev(DATES, "two US carriers slipped", "two US carriers", "all", "current")], must_not=ROOMS)
q("buried", "What test substantiates the durability claim?", "What evidence backs saying the phone is the toughest Aster?",
  [ev(CLAIMS, "CLM-012", "Drop test DT-77", "all", "approved"),
   ev(PRD, "Drop test DT-77", "26 drops from 1.5 m onto steel", "all", "current")])
q("buried", "Who owns the Aster 7 PRD?", "Which product manager is responsible for the requirements document?",
  [ev(PRD, "Owner: Priya Raman (Product). Version 1.2", "Priya Raman", "all", "current"),
   ev(D01, "Owner: Priya Raman (Product). Last edited", "Priya Raman", "all", "draft")])
q("buried", "What does battery replacement cost for the Aster 7?", "Price to swap a worn-out cell at a service centre?",
  [ev(PRD, "Battery replacement service price: $99", "$99", "all", "current")])
q("buried", "How much recycled aluminium is in the Aster 7 frame, and can we say so?",
  "What share of the chassis metal is reclaimed, and is the number usable in ads?",
  [ev(PRD, "75% recycled aluminium", "75%", "all", "current"),
   ev(MSG, "Do not quote the percentage", "say recycled, no percentage", "all", "guideline")])
q("buried", "In how many languages are Live Captions available at launch?",
  "How many languages does on-screen speech transcription cover on day one?",
  [ev(PRD, "Live Captions are available in 12 languages", "12", "all", "current")])
q("buried", "When is store staff training for the Aster 7?", "What dates are retail employees taught about the new phones?",
  [ev(TRAIN, "January 18-22, 2027", "2027-01-18 to 2027-01-22", "all", "current")])

# --- not answerable (nothing relevant should be presented as an answer) ---
q("negative", "What is the price of the Aster 7 Pro Max in India?", "Indian retail price of the top model?",
  [], answerable=False, note="Only US pricing exists.")
q("negative", "Does the Aster 7 support satellite messaging?", "Can the new phones text via satellite?",
  [], answerable=False)
q("negative", "What is the screen refresh rate of the base Aster 7?", "Hz of the entry model display?",
  [], answerable=False, note="Only the K3 panel quote gives 1-120 Hz; base model unknown.")

# --- control question on the distractor product ---
q("control", "How much RAM does the Orion Tab 2 have?", "Memory in the new tablet?",
  [ev(ORION, "RAM | 12 GB", "12 GB", "Orion Tab 2", "current")], must_not=PRD + FAQ)

CANON_OVERRIDE = {
    "CLM-005": "45", "announce date may move": "", "retail wants A6 Pro on shelves until June": "2027-06-30",
    "Aster 7 Lite (K0) was cancelled": "cancelled", "dead since July": "cancelled", "RM-06": "cancelled",
    "Aster 7 Lite is planned for spring": "planned", "K0 (Lite) is under evaluation": "under evaluation",
    "Go with $1,149": "1149", "Aster 7 from $699": "699",
    "US models are eSIM-only": "esim-only", "every Aster 7 model has a physical SIM tray": "sim tray",
    "No charger": "no", "Charger in box: no": "no", "chargers in the box? Probably not": "no", "a 20W charger is in the box": "yes",
}


def canon(e):
    if e["anchor"] in CANON_OVERRIDE:
        return CANON_OVERRIDE[e["anchor"]]
    m = re.search(r"\d{4}-\d{2}-\d{2}", e["value"])
    if m:
        return m.group(0)
    m = re.search(r"\d[\d,]*(?:\.\d+)?", e["value"])
    return m.group(0).replace(",", "") if m else ""


for item in Q:
    if item["category"].endswith("_conflict"):
        for e in item["evidence"]:
            e["canon"] = canon(e)

if __name__ == "__main__":
    os.makedirs("eval", exist_ok=True)
    with open("eval/questions.jsonl", "w") as f:
        for item in Q:
            f.write(json.dumps(item) + "\n")
    print(len(Q), "questions")


# --- v2.1: paraphrases keep product and model names; only attribute and action words change ---
ORIGINAL_FIX = {
    "Q09": "What is the water and dust resistance rating of the Aster 7 phones?",
    "Q29": "Is the claim \"industry's brightest smartphone display\" approved for the Aster 7 Pro Max?",
    "Q30": "What is the status of the 33-hour video playback claim for the Aster 7 Pro Max?",
    "Q46": "What is the front camera resolution of the Aster 7?",
    "Q47": "How many countries are in the Aster 7 launch wave 1?",
    "Q49": "Which carriers caused the Aster 7 launch date delay?",
    "Q50": "What test substantiates the Aster 7 durability claim?",
    "Q54": "In how many languages are Live Captions available on the Aster 7 at launch?",
}
PARAPHRASE = {
    "Q01": "How big is the screen on the Aster 7 Pro Max?",
    "Q02": "How big is the screen on the standard Aster 7?",
    "Q03": "How much memory is in the Aster 7 Pro?",
    "Q04": "Does the Aster 7 Pro Max come with 12 or 16 gigs of memory?",
    "Q05": "Which capacities can I buy the Aster 7 in?",
    "Q06": "How big is the power cell in the Aster 7 Pro Max?",
    "Q07": "How fast can the Aster 7 Pro Max charge over a cable?",
    "Q08": "How much optical zoom does the Aster 7 Pro camera have?",
    "Q09": "How waterproof are the Aster 7 phones?",
    "Q10": "What chip runs each Aster 7 model?",
    "Q11": "How heavy is the Aster 7 Pro Max?",
    "Q12": "How many nits can the Aster 7 Pro Max screen reach?",
    "Q13": "Which finishes is the Aster 7 Pro Max sold in?",
    "Q14": "What kind of DRAM is used in the Aster 7?",
    "Q15": "How long will the Aster 7 keep getting OS and security patches?",
    "Q16": "Did the Aster 7 Pro get more memory than the Aster 6 Pro?",
    "Q17": "What day is the Aster 7 lineup being revealed?",
    "Q18": "From what date can customers buy the Aster 7?",
    "Q19": "When can people start ordering the Aster 7 in advance?",
    "Q20": "Until when will the Aster 6 Pro stay on sale?",
    "Q21": "When does the standard Aster 6 stop being sold?",
    "Q22": "When does the Aster 6 family get its last update?",
    "Q23": "What date did the Aster 6 come out?",
    "Q24": "What is the deadline for the Aster 7 marketing brief?",
    "Q25": "How much will the Aster 7 Pro Max cost in America?",
    "Q26": "What is the entry price of the standard Aster 7 in America?",
    "Q27": "Which endurance statements are we cleared to use for the Aster 7 Pro Max?",
    "Q28": "Are we allowed to call the Aster 7 Pro Max the quickest-charging phone in its segment?",
    "Q29": "Can marketing say the Aster 7 Pro Max has the brightest screen of any phone?",
    "Q30": "Has legal cleared the Aster 7 Pro Max's 33-hour video battery figure yet?",
    "Q31": "Officially, how much faster are Aster 7 graphics than the Aster 6?",
    "Q32": "Which endurance statements are cleared for the standard Aster 7?",
    "Q33": "What is the official slogan for the Aster 7 lineup?",
    "Q34": "Can customer-facing Aster 7 copy use internal project names like Kestrel or K3?",
    "Q35": "Which phones make up the Aster 7 family?",
    "Q36": "Will a cheaper Aster 7 Lite ship?",
    "Q37": "What internal name does the Aster 7 Pro Max go by?",
    "Q38": "What does Project Kestrel refer to?",
    "Q39": "What came before the Aster 7 family?",
    "Q40": "Who agreed to bump the Aster 7 Pro to 12 GB of memory, and in which meeting?",
    "Q41": "In how many languages will the Aster 7 interface be available on day one?",
    "Q42": "Can American buyers of the Aster 7 still put in a plastic SIM card?",
    "Q43": "What generation of wireless networking does the Aster 7 support?",
    "Q44": "Which Bluetooth generation do Aster 7 phones have?",
    "Q45": "How many megapixels is the Aster 7 primary rear camera?",
    "Q46": "How many megapixels is the Aster 7 selfie camera?",
    "Q47": "In how many markets will the Aster 7 be sold on day one?",
    "Q48": "Does the Aster 7 come with a power adapter?",
    "Q49": "Whose network approval testing pushed the Aster 7 launch back?",
    "Q50": "What evidence backs calling the Aster 7 the toughest Aster?",
    "Q51": "Which product manager is responsible for the Aster 7 requirements document?",
    "Q52": "How much does it cost to swap a worn-out Aster 7 battery at a service centre?",
    "Q53": "What share of the Aster 7 chassis metal is reclaimed, and can ads quote the number?",
    "Q54": "In how many languages does Aster 7 on-screen speech transcription work on day one?",
    "Q55": "When are retail employees taught about the Aster 7?",
    "Q56": "How much will the Aster 7 Pro Max sell for in India?",
    "Q57": "Can the Aster 7 send texts via satellite?",
    "Q58": "How many Hz is the standard Aster 7 screen?",
    "Q59": "How much memory does the Orion Tab 2 tablet have?",
}
for item in Q:
    item["question"] = ORIGINAL_FIX.get(item["qid"], item["question"])
    item["question_paraphrase"] = PARAPHRASE[item["qid"]]

if __name__ == "__main__":
    with open("eval/questions.jsonl", "w") as f:
        for item in Q:
            f.write(json.dumps(item) + "\n")
    print(len(Q), "questions (v2.1 wording)")
