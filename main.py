from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from storage import Storage


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="UK accommodations prospect list pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    step1 = sub.add_parser("step1", help="Scrape free directories (Yell + OpenStreetMap)")
    step1.add_argument("--source", choices=["yell", "overpass", "wikidata", "both"], default="both")
    step1.add_argument("--locations", nargs="*", default=None)
    step1.add_argument("--max-pages", type=int, default=20)
    step1.add_argument("--resume", action="store_true")
    step1.add_argument("--limit-locations", type=int, default=None)

    step2 = sub.add_parser("step2", help="Scrape emails/owner names from business websites")
    step2.add_argument("--limit", type=int, default=None)
    step2.add_argument("--resume", action="store_true")

    sub.add_parser("export", help="Export database to CSV and Excel")
    sub.add_parser("stats", help="Show database stats")

    test = sub.add_parser("test", help="Quick test: 1 location + enrich up to 10 sites")
    return parser.parse_args()


def cmd_stats(storage: Storage) -> None:
    total = storage.count()
    pending = storage.count_pending_enrichment()
    print(f"Total records:      {total}")
    print(f"Pending enrichment: {pending}")
    print(f"With website done:  {total - pending}")


def cmd_test(storage: Storage) -> int:
    from scrapers.overpass import OverpassScraper
    from enrichers.website import WebsiteEnricher

    print("=== Test mode: London bbox from OpenStreetMap + enrich up to 10 sites ===")
    scraper = OverpassScraper()
    records = scraper.scrape_bbox("London", 51.28, -0.55, 51.70, 0.35)
    storage.upsert_many(records)
    storage.export()
    print(f"Saved {len(records)} OpenStreetMap records")

    pending = storage.fetch_pending_enrichment(limit=10)
    enricher = WebsiteEnricher()
    try:
        for row in pending:
            print(f"Enriching: {row['business_name']} -> {row['website']}")
            result = enricher.enrich_website(row["website"])
            storage.update_enrichment(row["id"], **result)
    finally:
        enricher.close()
    storage.export()
    cmd_stats(storage)
    return 0


def main() -> int:
    args = parse_args()
    storage = Storage()

    if args.command == "stats":
        cmd_stats(storage)
        return 0

    if args.command == "export":
        storage.export()
        return 0

    if args.command == "test":
        return cmd_test(storage)

    if args.command == "step1":
        argv = ["step1_directories.py"]
        if args.source:
            argv += ["--source", args.source]
        if args.locations:
            argv += ["--locations", *args.locations]
        argv += ["--max-pages", str(args.max_pages)]
        if args.resume:
            argv.append("--resume")
        if args.limit_locations:
            argv += ["--limit-locations", str(args.limit_locations)]
        sys.argv = argv
        from step1_directories import main as step1_main

        return step1_main()

    if args.command == "step2":
        argv = ["step2_websites.py"]
        if args.limit:
            argv += ["--limit", str(args.limit)]
        if args.resume:
            argv.append("--resume")
        sys.argv = argv
        from step2_websites import main as step2_main

        return step2_main()

    return 1


if __name__ == "__main__":
    sys.exit(main())
