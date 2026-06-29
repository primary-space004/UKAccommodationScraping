from __future__ import annotations

import json
import re
import time
from html import unescape
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from config import CONTACT_PATHS, JUNK_EMAIL_DOMAINS, JUNK_EMAIL_PREFIXES, WEBSITE_DELAY_SEC, WEBSITE_TIMEOUT_SEC

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
OWNER_PATTERNS = [
    re.compile(r"(?:owner|proprietor|managed by|run by)[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})", re.I),
    re.compile(r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}),\s*(?:owner|proprietor)", re.I),
    re.compile(r"meet\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})", re.I),
]


def log(message: str) -> None:
    print(message, flush=True)


def normalize_website(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url.rstrip("/")


def is_valid_email(email: str) -> bool:
    email = email.lower().strip(".")
    if "@" not in email:
        return False
    local, domain = email.split("@", 1)
    if any(local.startswith(prefix) for prefix in JUNK_EMAIL_PREFIXES):
        return False
    if domain in JUNK_EMAIL_DOMAINS:
        return False
    if domain.endswith((".png", ".jpg", ".gif", ".webp", ".svg")):
        return False
    if len(local) > 64 or len(email) > 254:
        return False
    return True


def extract_emails(text: str) -> list[str]:
    found = []
    for match in EMAIL_RE.findall(unescape(text)):
        email = match.lower().strip(".")
        if is_valid_email(email):
            found.append(email)
    return list(dict.fromkeys(found))


def extract_owner(text: str) -> str:
    clean = re.sub(r"\s+", " ", unescape(text))
    for pattern in OWNER_PATTERNS:
        match = pattern.search(clean)
        if match:
            candidate = match.group(1).strip()
            if 3 <= len(candidate) <= 60:
                return candidate
    return ""


def extract_phones(text: str) -> list[str]:
    patterns = [
        re.compile(r"\+44[\d\s\-()]{9,15}"),
        re.compile(r"0[\d\s\-()]{9,13}"),
    ]
    phones: list[str] = []
    for pattern in patterns:
        phones.extend(m.strip() for m in pattern.findall(text))
    return list(dict.fromkeys(phones))


def extract_json_ld(soup: BeautifulSoup) -> tuple[list[str], str]:
    emails: list[str] = []
    owner = ""
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(script.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        items = data if isinstance(data, list) else [data]
        for item in items:
            if not isinstance(item, dict):
                continue
            if item.get("email"):
                emails.extend(extract_emails(str(item["email"])))
            contact = item.get("contactPoint")
            if isinstance(contact, dict) and contact.get("email"):
                emails.extend(extract_emails(str(contact["email"])))
            if item.get("founder") and isinstance(item["founder"], dict):
                owner = item["founder"].get("name", owner)
            if item.get("employee") and isinstance(item["employee"], dict):
                owner = owner or item["employee"].get("name", "")
    return emails, owner


class WebsiteEnricher:
    def __init__(self, delay_sec: float = WEBSITE_DELAY_SEC) -> None:
        self.delay_sec = delay_sec
        self.client = httpx.Client(
            follow_redirects=True,
            timeout=WEBSITE_TIMEOUT_SEC,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
                )
            },
        )

    def close(self) -> None:
        self.client.close()

    def fetch(self, url: str) -> str:
        try:
            response = self.client.get(url)
            if response.status_code >= 400:
                return ""
            content_type = response.headers.get("content-type", "")
            if "text/html" not in content_type and "application/xhtml" not in content_type:
                return ""
            return response.text
        except httpx.HTTPError:
            return ""

    def parse_page(self, html: str) -> tuple[list[str], str, list[str]]:
        if not html:
            return [], "", []
        soup = BeautifulSoup(html, "html.parser")
        text = soup.get_text(" ", strip=True)

        emails = extract_emails(html)
        for link in soup.select("a[href^='mailto:']"):
            href = link.get("href", "")
            emails.extend(extract_emails(href.replace("mailto:", "")))

        ld_emails, ld_owner = extract_json_ld(soup)
        emails.extend(ld_emails)
        emails = list(dict.fromkeys(e for e in emails if is_valid_email(e)))

        owner = ld_owner or extract_owner(text)
        phones = extract_phones(text)
        return emails, owner, phones

    def enrich_website(self, website: str) -> dict[str, str]:
        base = normalize_website(website)
        if not base:
            return {"email": "", "owner_name": "", "phone": ""}

        parsed = urlparse(base)
        root = f"{parsed.scheme}://{parsed.netloc}"
        candidate_urls = [base]
        for path in CONTACT_PATHS:
            candidate_urls.append(urljoin(root, path))

        all_emails: list[str] = []
        owner = ""
        phones: list[str] = []
        for url in candidate_urls:
            html = self.fetch(url)
            page_emails, page_owner, page_phones = self.parse_page(html)
            all_emails.extend(page_emails)
            if page_owner and not owner:
                owner = page_owner
            phones.extend(page_phones)
            if all_emails and owner:
                break
            time.sleep(self.delay_sec)

        email = all_emails[0] if all_emails else ""
        phone = phones[0] if phones else ""
        return {"email": email, "owner_name": owner, "phone": phone}
