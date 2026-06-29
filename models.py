from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class AccommodationRecord:
    business_name: str
    business_type: str
    website: str = ""
    city: str = ""
    phone: str = ""
    email: str = ""
    owner_name: str = ""
    source: str = ""
    source_url: str = ""
    data_quality: str = "Partial"
    website_enriched: int = 0
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    def to_row(self) -> dict[str, Any]:
        return {
            "Business name": self.business_name,
            "Business type": self.business_type,
            "Website": self.website,
            "City": self.city,
            "Phone": self.phone,
            "Email address": self.email,
            "Owner name": self.owner_name,
            "Source": self.source,
            "Source URL": self.source_url,
            "Data quality": self.data_quality,
        }

    def compute_quality(self) -> None:
        has_core = bool(self.business_name and self.city)
        has_contact = bool(self.phone or self.email)
        has_web = bool(self.website)
        if has_core and has_web and self.email and self.phone:
            self.data_quality = "Complete"
        elif has_core and (has_web or has_contact):
            self.data_quality = "Partial"
        else:
            self.data_quality = "Minimal"

    def as_db_dict(self) -> dict[str, Any]:
        data = asdict(self)
        return data
