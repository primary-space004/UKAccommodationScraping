from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import UK_LOCATIONS, YELL_CATEGORIES
from scrapers.overpass import OverpassScraper
from scrapers.wikidata import WikidataScraper
from scrapers.yell import YellScraper
from storage import Storage


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Step 1: scrape UK accommodation directories")
    parser.add_argument(
        "--source",
        choices=["yell", "overpass", "wikidata", "both"],
        default="both",
        help="Directory source: overpass (recommended), wikidata, yell, or both (default: both = overpass+wikidata+yell)",
    )
    parser.add_argument(
        "--locations",
        nargs="*",
        default=None,
        help="Override Yell locations (default: UK city list from config)",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=20,
        help="Max Yell pages per keyword/location (default: 20)",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from checkpoint",
    )
    parser.add_argument(
        "--limit-locations",
        type=int,
        default=None,
        help="Only process the first N locations (for testing)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    storage = Storage()
    locations = args.locations or UK_LOCATIONS
    if args.limit_locations:
        locations = locations[: args.limit_locations]

    checkpoint = storage.load_checkpoint("step1") if args.resume else None
    yell_completed = set(tuple(x) for x in (checkpoint or {}).get("yell_completed", []))
    overpass_completed = set((checkpoint or {}).get("overpass_completed", []))

    total_added = 0

    if args.source in {"overpass", "both"}:
        print("=== Step 1A: OpenStreetMap Overpass (free API) ===")
        scraper = OverpassScraper()
        records, overpass_completed = scraper.scrape_all(completed_regions=overpass_completed)
        added = storage.upsert_many(records)
        total_added += added
        print(f"Overpass: scraped {len(records)} listings, upserted {added}")

    if args.source in {"wikidata", "both"}:
        print("=== Step 1B: Wikidata SPARQL (free API) ===")
        scraper = WikidataScraper()
        records = scraper.scrape()
        added = storage.upsert_many(records)
        total_added += added
        print(f"Wikidata: scraped {len(records)} listings, upserted {added}")

    if args.source in {"yell", "both"}:
        print("=== Step 1C: Yell.com directory scraping ===")
        print("Note: Yell may show Cloudflare challenges from datacenter IPs.")
        scraper = YellScraper(headless=True)
        records, yell_completed = scraper.scrape_all(
            locations=locations,
            categories=YELL_CATEGORIES,
            max_pages=args.max_pages,
            completed=yell_completed,
        )
        added = storage.upsert_many(records)
        total_added += added
        print(f"Yell: scraped {len(records)} listings, upserted {added}")

    storage.save_checkpoint(
        "step1",
        {
            "yell_completed": [list(x) for x in yell_completed],
            "overpass_completed": list(overpass_completed),
        },
    )
    storage.export()
    print(f"Step 1 complete. Total records in database: {storage.count()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
