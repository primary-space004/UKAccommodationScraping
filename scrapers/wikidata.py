from __future__ import annotations

import time
from typing import Iterable

import httpx

from config import REQUEST_DELAY_SEC
from models import AccommodationRecord

WIKIDATA_URL = "https://query.wikidata.org/sparql"

SPARQL_QUERY = """
SELECT ?item ?itemLabel ?website ?phone ?cityLabel ?instanceLabel WHERE {
  VALUES ?instance { wd:Q27686 wd:Q654772 wd:Q1631129 wd:Q367914 }
  ?item wdt:P31 ?instance ;
        wdt:P17 wd:Q145 .
  OPTIONAL { ?item wdt:P856 ?website . }
  OPTIONAL { ?item wdt:P1329 ?phone . }
  OPTIONAL { ?item wdt:P131 ?city . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
"""


INSTANCE_TYPES = {
    "hotel": "Hotel",
    "motel": "Motel",
    "bed and breakfast": "Bed & Breakfast",
    "guest house": "Guest House",
    "hostel": "Hostel",
}


def log(message: str) -> None:
    print(message, flush=True)


def normalize_type(label: str) -> str:
    lower = (label or "").lower()
    for key, value in INSTANCE_TYPES.items():
        if key in lower:
            return value
    return "Accommodation"


class WikidataScraper:
    def __init__(self, delay_sec: float = REQUEST_DELAY_SEC) -> None:
        self.delay_sec = delay_sec

    def scrape(self) -> list[AccommodationRecord]:
        log("  Wikidata SPARQL: UK accommodations")
        headers = {
            "User-Agent": "uk-accommodations-scraper/1.0 (research; contact: local)",
            "Accept": "application/sparql-results+json",
        }
        with httpx.Client(timeout=120.0, headers=headers) as client:
            response = client.get(WIKIDATA_URL, params={"query": SPARQL_QUERY, "format": "json"})
            response.raise_for_status()
            payload = response.json()

        records: list[AccommodationRecord] = []
        seen: set[tuple[str, str]] = set()
        for row in payload.get("results", {}).get("bindings", []):
            name = row.get("itemLabel", {}).get("value", "")
            if not name or name.startswith("Q"):
                continue
            city = row.get("cityLabel", {}).get("value", "")
            website = row.get("website", {}).get("value", "")
            phone = row.get("phone", {}).get("value", "")
            instance = row.get("instanceLabel", {}).get("value", "Accommodation")
            item_url = row.get("item", {}).get("value", "")

            record = AccommodationRecord(
                business_name=name.strip(),
                business_type=normalize_type(instance),
                website=website.strip(),
                city=city.strip() if city and not city.startswith("Q") else "",
                phone=phone.strip(),
                source="Wikidata",
                source_url=item_url,
            )
            key = (record.business_name.lower(), record.city.lower())
            if key in seen:
                continue
            seen.add(key)
            records.append(record)

        log(f"  Wikidata: {len(records)} records")
        time.sleep(self.delay_sec)
        return records
