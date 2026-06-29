from pathlib import Path

DATA_DIR = Path("data")
DB_PATH = DATA_DIR / "accommodations.db"
CHECKPOINT_DIR = DATA_DIR / "checkpoints"
OUTPUT_CSV = DATA_DIR / "uk_accommodations.csv"
OUTPUT_XLSX = DATA_DIR / "uk_accommodations.xlsx"

YELL_BASE = "https://www.yell.com"
YELL_SEARCH = f"{YELL_BASE}/ucs/UcsSearchAction.do"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"

REQUEST_DELAY_SEC = 1.5
YELL_PAGE_DELAY_SEC = 2.0
WEBSITE_DELAY_SEC = 1.0
WEBSITE_TIMEOUT_SEC = 15
CHECKPOINT_EVERY = 25

# Yell search keywords mapped to normalized business types.
YELL_CATEGORIES = {
    "hotels": "Hotel",
    "bed and breakfast": "Bed & Breakfast",
    "guest house": "Guest House",
    "motels": "Motel",
    "holiday accommodation": "Holiday Accommodation",
    "hostels": "Hostel",
    "inns": "Inn",
    "self catering accommodation": "Self Catering",
    "caravan parks": "Caravan Park",
    "serviced apartments": "Serviced Apartment",
}

# UK cities and regions for directory searches (expand to reach 10k+ records).
UK_LOCATIONS = [
    "London",
    "Manchester",
    "Birmingham",
    "Leeds",
    "Glasgow",
    "Edinburgh",
    "Liverpool",
    "Bristol",
    "Sheffield",
    "Newcastle upon Tyne",
    "Cardiff",
    "Belfast",
    "Nottingham",
    "Southampton",
    "Brighton",
    "Oxford",
    "Cambridge",
    "York",
    "Bath",
    "Chester",
    "Canterbury",
    "Exeter",
    "Plymouth",
    "Norwich",
    "Coventry",
    "Leicester",
    "Derby",
    "Reading",
    "Bournemouth",
    "Blackpool",
    "Harrogate",
    "Windermere",
    "Stratford-upon-Avon",
    "Inverness",
    "Aberdeen",
    "Dundee",
    "Swansea",
    "Newquay",
    "Torquay",
    "Scarborough",
    "Whitby",
    "Lake District",
    "Cotswolds",
    "Cornwall",
    "Devon",
    "Scotland",
    "Wales",
    "United Kingdom",
]

# OpenStreetMap tourism tags -> normalized business type.
OSM_TOURISM_TYPES = {
    "hotel": "Hotel",
    "guest_house": "Guest House",
    "hostel": "Hostel",
    "motel": "Motel",
    "chalet": "Holiday Accommodation",
    "apartment": "Serviced Apartment",
    "camp_site": "Caravan Park",
    "alpine_hut": "Holiday Accommodation",
    "wilderness_hut": "Holiday Accommodation",
}

CONTACT_PATHS = [
    "/contact",
    "/contact-us",
    "/contactus",
    "/get-in-touch",
    "/about",
    "/about-us",
    "/aboutus",
    "/team",
    "/our-team",
]

JUNK_EMAIL_DOMAINS = {
    "sentry.io",
    "wixpress.com",
    "example.com",
    "example.co.uk",
    "email.com",
    "domain.com",
    "yourdomain.com",
}

JUNK_EMAIL_PREFIXES = (
    "noreply",
    "no-reply",
    "donotreply",
    "wordpress",
    "webmaster",
    "sentry",
)

OUTPUT_COLUMNS = [
    "Business name",
    "Business type",
    "Website",
    "City",
    "Phone",
    "Email address",
    "Owner name",
    "Source",
    "Source URL",
    "Data quality",
]
