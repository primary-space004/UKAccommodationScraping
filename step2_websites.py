from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from enrichers.website import WebsiteEnricher
from storage import Storage


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Step 2: enrich contacts from business websites")
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Max number of websites to enrich (for testing)",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume pending enrichment (default behavior)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    storage = Storage()
    pending = storage.fetch_pending_enrichment(limit=args.limit)
    print(f"=== Step 2: Website enrichment ===")
    print(f"Pending websites: {len(pending)}")

    enricher = WebsiteEnricher()
    enriched = 0
    try:
        for idx, row in enumerate(pending, start=1):
            website = row["website"]
            print(f"[{idx}/{len(pending)}] {row['business_name']} -> {website}")
            result = enricher.enrich_website(website)
            storage.update_enrichment(
                row_id=row["id"],
                email=result["email"],
                owner_name=result["owner_name"],
                phone=result["phone"],
            )
            enriched += 1
            if enriched % 25 == 0:
                storage.export()
                print(f"Checkpoint export at {enriched} enriched sites")
    finally:
        enricher.close()

    storage.export()
    print(f"Step 2 complete. Enriched {enriched} websites.")
    print(f"Total records in database: {storage.count()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
