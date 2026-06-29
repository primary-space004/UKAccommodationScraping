from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Iterable

import pandas as pd

from config import CHECKPOINT_DIR, DB_PATH, OUTPUT_COLUMNS, OUTPUT_CSV, OUTPUT_XLSX
from models import AccommodationRecord, utc_now


class Storage:
    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS accommodations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    business_name TEXT NOT NULL,
                    business_type TEXT NOT NULL,
                    website TEXT DEFAULT '',
                    city TEXT DEFAULT '',
                    phone TEXT DEFAULT '',
                    email TEXT DEFAULT '',
                    owner_name TEXT DEFAULT '',
                    source TEXT DEFAULT '',
                    source_url TEXT DEFAULT '',
                    data_quality TEXT DEFAULT 'Partial',
                    website_enriched INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(business_name, city, website)
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_website_enriched ON accommodations(website_enriched)"
            )

    def upsert(self, record: AccommodationRecord) -> bool:
        record.compute_quality()
        record.updated_at = utc_now()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO accommodations (
                    business_name, business_type, website, city, phone, email, owner_name,
                    source, source_url, data_quality, website_enriched, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(business_name, city, website) DO UPDATE SET
                    business_type=excluded.business_type,
                    phone=CASE WHEN excluded.phone != '' THEN excluded.phone ELSE phone END,
                    email=CASE WHEN excluded.email != '' THEN excluded.email ELSE email END,
                    owner_name=CASE WHEN excluded.owner_name != '' THEN excluded.owner_name ELSE owner_name END,
                    source=excluded.source,
                    source_url=CASE WHEN excluded.source_url != '' THEN excluded.source_url ELSE source_url END,
                    data_quality=excluded.data_quality,
                    website_enriched=CASE WHEN excluded.website_enriched = 1 THEN 1 ELSE website_enriched END,
                    updated_at=excluded.updated_at
                """,
                (
                    record.business_name.strip(),
                    record.business_type.strip(),
                    record.website.strip(),
                    record.city.strip(),
                    record.phone.strip(),
                    record.email.strip(),
                    record.owner_name.strip(),
                    record.source.strip(),
                    record.source_url.strip(),
                    record.data_quality,
                    record.website_enriched,
                    record.created_at,
                    record.updated_at,
                ),
            )
            return cur.rowcount > 0

    def upsert_many(self, records: Iterable[AccommodationRecord]) -> int:
        count = 0
        for record in records:
            if self.upsert(record):
                count += 1
        return count

    def count(self) -> int:
        with self._connect() as conn:
            return conn.execute("SELECT COUNT(*) FROM accommodations").fetchone()[0]

    def count_pending_enrichment(self) -> int:
        with self._connect() as conn:
            return conn.execute(
                """
                SELECT COUNT(*) FROM accommodations
                WHERE website != '' AND website_enriched = 0
                """
            ).fetchone()[0]

    def fetch_pending_enrichment(self, limit: int | None = None) -> list[sqlite3.Row]:
        query = """
            SELECT * FROM accommodations
            WHERE website != '' AND website_enriched = 0
            ORDER BY id
        """
        if limit:
            query += f" LIMIT {int(limit)}"
        with self._connect() as conn:
            return conn.execute(query).fetchall()

    def update_enrichment(
        self,
        row_id: int,
        email: str = "",
        owner_name: str = "",
        phone: str = "",
    ) -> None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM accommodations WHERE id = ?", (row_id,)).fetchone()
            if not row:
                return
            new_email = email or row["email"]
            new_owner = owner_name or row["owner_name"]
            new_phone = phone or row["phone"]
            record = AccommodationRecord(
                business_name=row["business_name"],
                business_type=row["business_type"],
                website=row["website"],
                city=row["city"],
                phone=new_phone,
                email=new_email,
                owner_name=new_owner,
                source=row["source"],
                source_url=row["source_url"],
                website_enriched=1,
                created_at=row["created_at"],
            )
            record.compute_quality()
            conn.execute(
                """
                UPDATE accommodations
                SET email = ?, owner_name = ?, phone = ?, data_quality = ?,
                    website_enriched = 1, updated_at = ?
                WHERE id = ?
                """,
                (new_email, new_owner, new_phone, record.data_quality, utc_now(), row_id),
            )

    def to_dataframe(self) -> pd.DataFrame:
        with self._connect() as conn:
            df = pd.read_sql_query("SELECT * FROM accommodations ORDER BY city, business_name", conn)
        if df.empty:
            return pd.DataFrame(columns=OUTPUT_COLUMNS)
        export_df = pd.DataFrame(
            {
                "Business name": df["business_name"],
                "Business type": df["business_type"],
                "Website": df["website"],
                "City": df["city"],
                "Phone": df["phone"],
                "Email address": df["email"],
                "Owner name": df["owner_name"],
                "Source": df["source"],
                "Source URL": df["source_url"],
                "Data quality": df["data_quality"],
            }
        )
        return export_df

    def export(self) -> None:
        df = self.to_dataframe()
        OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
        df.to_excel(OUTPUT_XLSX, index=False)
        print(f"Exported {len(df)} records to {OUTPUT_CSV} and {OUTPUT_XLSX}")

    def save_checkpoint(self, name: str, payload: dict) -> None:
        path = CHECKPOINT_DIR / f"{name}.json"
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def load_checkpoint(self, name: str) -> dict | None:
        path = CHECKPOINT_DIR / f"{name}.json"
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))
