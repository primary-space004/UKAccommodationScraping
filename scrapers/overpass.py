from __future__ import annotations

import time
from typing import Iterable

import httpx

from config import OSM_TOURISM_TYPES, OVERPASS_URL, REQUEST_DELAY_SEC
from models import AccommodationRecord


def log(message: str) -> None:
    print(message, flush=True)


def build_bbox_query(south: float, west: float, north: float, east: float) -> str:
    tags = "|".join(OSM_TOURISM_TYPES.keys())
    return f"""
    [out:json][timeout:180];
    (
      node["tourism"~"{tags}"]({south},{west},{north},{east});
      way["tourism"~"{tags}"]({south},{west},{north},{east});
      relation["tourism"~"{tags}"]({south},{west},{north},{east});
    );
    out center tags;
    """


# UK split into coarse bounding boxes to stay within Overpass limits.
UK_BBOXES: list[tuple[str, float, float, float, float]] = [
    ("Scotland North", 56.5, -8.0, 60.9, -0.5),
    ("Scotland Central", 55.0, -5.5, 56.6, -1.5),
    ("Northern England", 53.3, -3.5, 55.2, -0.5),
    ("Midlands", 51.8, -3.0, 53.4, 0.5),
    ("Wales", 51.3, -5.5, 53.5, -2.5),
    ("South West", 50.0, -5.8, 51.9, -1.5),
    ("South East", 50.7, -1.5, 52.2, 1.8),
    ("London", 51.28, -0.55, 51.70, 0.35),
    ("Northern Ireland", 54.0, -8.2, 55.4, -5.4),
]


def parse_osm_element(element: dict, region_name: str) -> AccommodationRecord | None:
    tags = element.get("tags", {})
    name = tags.get("name") or tags.get("brand")
    if not name:
        return None

    tourism = tags.get("tourism", "")
    business_type = OSM_TOURISM_TYPES.get(tourism, "Accommodation")

    city = (
        tags.get("addr:city")
        or tags.get("addr:town")
        or tags.get("addr:village")
        or tags.get("addr:suburb")
        or region_name
    )

    website = tags.get("website") or tags.get("contact:website") or ""
    if website and not website.startswith("http"):
        website = "https://" + website

    phone = tags.get("phone") or tags.get("contact:phone") or ""

    source_url = f"https://www.openstreetmap.org/{element.get('type', 'node')}/{element.get('id')}"

    return AccommodationRecord(
        business_name=name.strip(),
        business_type=business_type,
        website=website.strip(),
        city=city.strip(),
        phone=phone.strip(),
        source="OpenStreetMap",
        source_url=source_url,
    )


class OverpassScraper:
    def __init__(self, delay_sec: float = REQUEST_DELAY_SEC) -> None:
        self.delay_sec = delay_sec

    def scrape_bbox(
        self,
        region_name: str,
        south: float,
        west: float,
        north: float,
        east: float,
    ) -> list[AccommodationRecord]:
        query = build_bbox_query(south, west, north, east)
        log(f"  Overpass: {region_name}")
        with httpx.Client(timeout=180.0) as client:
            response = client.post(
                OVERPASS_URL,
                data={"data": query},
                headers={
                    "User-Agent": "uk-accommodations-scraper/1.0 (research; contact: local)",
                    "Accept": "application/json",
                },
            )
            response.raise_for_status()
            payload = response.json()

        records: list[AccommodationRecord] = []
        seen: set[tuple[str, str]] = set()
        for element in payload.get("elements", []):
            record = parse_osm_element(element, region_name)
            if not record:
                continue
            key = (record.business_name.lower(), record.city.lower())
            if key in seen:
                continue
            seen.add(key)
            records.append(record)
        log(f"  Overpass {region_name}: {len(records)} records")
        time.sleep(self.delay_sec)
        return records

    def scrape_all(
        self,
        bboxes: Iterable[tuple[str, float, float, float, float]] | None = None,
        completed_regions: set[str] | None = None,
    ) -> tuple[list[AccommodationRecord], set[str]]:
        bboxes = list(bboxes or UK_BBOXES)
        completed_regions = completed_regions or set()
        all_records: list[AccommodationRecord] = []
        for region_name, south, west, north, east in bboxes:
            if region_name in completed_regions:
                log(f"Skipping completed region: {region_name}")
                continue
            batch = self.scrape_bbox(region_name, south, west, north, east)
            all_records.extend(batch)
            completed_regions.add(region_name)
        return all_records, completed_regions
