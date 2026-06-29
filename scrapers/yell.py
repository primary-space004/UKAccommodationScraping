from __future__ import annotations

import re
import time
from urllib.parse import parse_qs, urlencode, urlparse

from bs4 import BeautifulSoup
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from config import YELL_CATEGORIES, YELL_PAGE_DELAY_SEC, YELL_SEARCH
from models import AccommodationRecord


def log(message: str) -> None:
    print(message, flush=True)


def normalize_website(url: str) -> str:
    url = (url or "").strip()
    if not url or url.lower() in {"n/a", "none", "#"}:
        return ""
    if url.startswith("//"):
        url = "https:" + url
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url.rstrip("/")


def parse_yell_listing(card: BeautifulSoup, city: str, business_type: str, page_url: str) -> AccommodationRecord | None:
    name_el = card.select_one("h2.businessCapsule--name, h2[class*='businessCapsule--name']")
    if not name_el:
        return None
    name = name_el.get_text(" ", strip=True)
    if not name:
        return None

    address_el = card.select_one('[itemprop="streetAddress"], span[itemprop="address"]')
    address = address_el.get_text(" ", strip=True) if address_el else ""

    phone = ""
    phone_el = card.select_one(".businessCapsule--telephoneNumber, [class*='telephoneNumber']")
    if phone_el:
        phone = phone_el.get_text(" ", strip=True)

    website = ""
    for link in card.select("a[href]"):
        href = link.get("href", "")
        text = link.get_text(" ", strip=True).lower()
        classes = " ".join(link.get("class", [])).lower()
        if "website" in text or "cta" in classes or "businesscapsule--cta" in classes:
            if href.startswith("http") and "yell.com" not in href:
                website = normalize_website(href)
                break

    if not website:
        web_el = card.select_one("a[href*='http']:not([href*='yell.com'])")
        if web_el:
            website = normalize_website(web_el.get("href", ""))

    listing_url = ""
    profile_link = card.select_one("a.businessCapsule--link, a[href*='/biz/']")
    if profile_link and profile_link.get("href"):
        href = profile_link["href"]
        listing_url = href if href.startswith("http") else f"https://www.yell.com{href}"

    return AccommodationRecord(
        business_name=name,
        business_type=business_type,
        website=website,
        city=city,
        phone=phone,
        source="Yell.com",
        source_url=listing_url or page_url,
    )


def scrape_yell_page(html: str, city: str, business_type: str, page_url: str) -> list[AccommodationRecord]:
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("article.businessCapsule, div.businessCapsule")
    if not cards:
        cards = soup.select("[class*='businessCapsule']")
    records: list[AccommodationRecord] = []
    seen: set[str] = set()
    for card in cards:
        record = parse_yell_listing(card, city, business_type, page_url)
        if not record:
            continue
        key = (record.business_name.lower(), record.city.lower())
        if key in seen:
            continue
        seen.add(key)
        records.append(record)
    return records


def has_next_page(html: str, current_page: int) -> bool:
    soup = BeautifulSoup(html, "html.parser")
    next_link = soup.select_one("a[rel='next'], a.pagination--next, a[aria-label*='Next']")
    if next_link:
        return True
    text = soup.get_text(" ", strip=True).lower()
    return f"page {current_page + 1}" in text or "next page" in text


class YellScraper:
    def __init__(self, headless: bool = True) -> None:
        self.headless = headless

    def scrape_search(
        self,
        keyword: str,
        location: str,
        business_type: str,
        max_pages: int = 20,
    ) -> list[AccommodationRecord]:
        records: list[AccommodationRecord] = []
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=self.headless)
            page = browser.new_page(user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            ))
            for page_num in range(1, max_pages + 1):
                params = urlencode({"keywords": keyword, "location": location, "pageNum": page_num})
                url = f"{YELL_SEARCH}?{params}"
                log(f"  Yell: {keyword!r} in {location!r} (page {page_num})")
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=45000)
                    page.wait_for_timeout(2000)
                    html = page.content()
                except PlaywrightTimeoutError:
                    log(f"  Timeout on {url}")
                    break

                if "just a moment" in html.lower() or "cf-browser-verification" in html.lower():
                    log("  Yell returned a Cloudflare challenge page. Use --source overpass or run from a residential network.")
                    break

                page_records = scrape_yell_page(html, location, business_type, url)
                if not page_records:
                    log("  No listings found on this page; stopping pagination.")
                    break
                records.extend(page_records)
                if not has_next_page(html, page_num):
                    break
                time.sleep(YELL_PAGE_DELAY_SEC)
            browser.close()
        return records

    def scrape_all(
        self,
        locations: list[str],
        categories: dict[str, str] | None = None,
        max_pages: int = 20,
        completed: set[tuple[str, str]] | None = None,
    ) -> tuple[list[AccommodationRecord], set[tuple[str, str]]]:
        categories = categories or YELL_CATEGORIES
        completed = completed or set()
        all_records: list[AccommodationRecord] = []
        for location in locations:
            for keyword, business_type in categories.items():
                key = (keyword, location)
                if key in completed:
                    log(f"Skipping completed: {keyword!r} / {location!r}")
                    continue
                batch = self.scrape_search(keyword, location, business_type, max_pages=max_pages)
                all_records.extend(batch)
                completed.add(key)
                log(f"  Found {len(batch)} listings ({len(all_records)} total this run)")
                time.sleep(YELL_PAGE_DELAY_SEC)
        return all_records, completed
