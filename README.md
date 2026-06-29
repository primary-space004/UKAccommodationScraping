# UK Accommodations Prospect List

Build a UK prospect list of hotels, B&Bs, guest houses, motels, and similar accommodations using a **free 2-step pipeline**:

1. **Step 1 — Directory scraping (free)**
   - **[OpenStreetMap Overpass API](https://wiki.openstreetmap.org/wiki/overpass)** — primary source (hotels, guest houses, hostels, motels UK-wide)
   - **[Wikidata SPARQL](https://query.wikidata.org/)** — supplementary structured UK accommodation data
   - **[Yell.com](https://www.yell.com)** — optional UK business directory (may hit Cloudflare from some IPs)

2. **Step 2 — Website enrichment**
   - Visit each business website
   - Extract **email**, **owner/proprietor name** (when published), and confirm phone

**Final export:** `data/uk_accommodations.xlsx` and `.csv`

Required columns:
- Business name
- Business type
- Website
- City
- Phone
- Email address
- Owner name (if possible)

---

## Setup

```bash
cd uk-accommodations
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
playwright install chromium
```

---

## Quick test (recommended first)

Runs **OpenStreetMap** for London and enriches up to 10 websites:

```bash
python main.py test
```

Output:
- `data/accommodations.db`
- `data/uk_accommodations.csv`
- `data/uk_accommodations.xlsx`

---

## Full pipeline

### Step 1 — Scrape directories

```bash
# Both Yell + OpenStreetMap (recommended)
python main.py step1 --source both --resume

# Yell only
python main.py step1 --source yell --resume

# OpenStreetMap only (free API, no browser)
python main.py step1 --source overpass --resume

# Test with a few locations
python main.py step1 --source yell --limit-locations 3 --max-pages 5
```

Checkpoints saved to `data/checkpoints/step1.json` — safe to stop and resume.

### Step 2 — Enrich from websites

```bash
python main.py step2 --resume

# Test first 50 sites
python main.py step2 --limit 50
```

### Export / stats

```bash
python main.py export
python main.py stats
```

---

## Reaching 10,000+ records

| Source | Role |
|--------|------|
| **OpenStreetMap Overpass** | Primary — free API, UK-wide hotels/guest houses/hostels |
| **Wikidata SPARQL** | Supplement — structured names, websites, phones |
| **Yell.com** | Optional — may require residential IP (Cloudflare) |

Run Step 1 with the full location list in `config.py` (48 locations × 10 categories). Increase `--max-pages` as needed.

Typical yield:
- Yell: varies by city (tens to hundreds per keyword/location)
- Overpass: thousands of accommodation POIs UK-wide

After deduplication in SQLite, combined runs can exceed **10,000 records**.

**Email coverage** after Step 2 is usually **60–80%** (many sites use contact forms only).  
**Owner name** is often **10–30%** when published on About/Contact pages.

---

## Project structure

```
uk-accommodations/
├── main.py                 # CLI entry point
├── step1_directories.py    # Directory scraping
├── step2_websites.py       # Website email/owner enrichment
├── config.py               # UK locations, categories, settings
├── models.py               # Data model
├── storage.py              # SQLite + CSV/XLSX export
├── scrapers/
│   ├── yell.py             # Yell.com scraper (Playwright)
│   └── overpass.py         # OpenStreetMap Overpass (free API)
└── enrichers/
    └── website.py          # Contact page crawler
```

---

## Compliance notes

- Use for **business prospect research** only.
- Respect website `robots.txt` and reasonable rate limits (built-in delays).
- Do not use scraped data for spam; follow UK GDPR and PECR rules for marketing.
- Some sites block automated access — skipped rows remain in the database as partial records.

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Yell returns 0 results | Site layout may have changed — run `python main.py test` and inspect HTML |
| Overpass timeout | Re-run with `--resume`; queries are split by UK region |
| Playwright not found | Run `playwright install chromium` |
| Low email count | Normal — many sites hide email behind contact forms |

---

## Upwork client answer (Step 1 directories)

> For Step 1 I use **OpenStreetMap Overpass API** and **Wikidata** (both free), with **Yell.com** as an optional supplement when accessible. OpenStreetMap provides business name, type, city, phone, and website for UK accommodations. Wikidata adds verified structured records. Yell adds directory listings when Cloudflare allows access. Records are deduplicated before Step 2 website enrichment.
