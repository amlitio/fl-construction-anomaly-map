"""DBPR on-demand fetch (MVP)

DBPR public search is not a stable API. This module provides:
- A minimal fetcher that stores results in `dbpr_licenses`
- A cache strategy using `last_seen_at` and TTL

For production you will likely:
- Build a more robust HTML parser
- Add rate limiting and retry/backoff
- Respect DBPR terms of use

Source: https://www.myfloridalicense.com/wl11.asp?SID=&mode=0
"""

import re
from datetime import datetime, timezone, timedelta
import httpx
from fastapi import HTTPException
from app.core.config import settings
from app.core.db import get_pool
from app.utils.text import norm_name

# Very light HTML parsing (MVP). You should improve this parser using structured selectors.
STATUS_RE = re.compile(r"Status\s*</[^>]+>\s*<[^>]+>\s*([^<]+)", re.I)
EXP_RE = re.compile(r"Expires\s*</[^>]+>\s*<[^>]+>\s*([^<]+)", re.I)
NAME_RE = re.compile(r"Name\s*</[^>]+>\s*<[^>]+>\s*([^<]+)", re.I)

def _parse_date(s: str):
    s = s.strip()
    for fmt in ("%m/%d/%Y","%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except:
            pass
    return None

async def fetch_and_cache(license_number: str, board_category: str = "") -> dict:
    pool = await get_pool()
    ttl = timedelta(hours=int(settings.dbpr_cache_ttl_hours))

    async with pool.acquire() as con:
        existing = await con.fetchrow(
            """SELECT * FROM dbpr_licenses
                WHERE license_number=$1 AND board_category=$2
                LIMIT 1""", license_number, board_category
        )
        if existing and existing.get("last_seen_at") and (datetime.now(timezone.utc) - existing["last_seen_at"]) < ttl:
            return dict(existing)

    # Fetch: use a simple query form. DBPR uses postbacks; this is a best-effort MVP.
    url = "https://www.myfloridalicense.com/wl11.asp"
    params = {"mode": "0"}
    headers = {"User-Agent": "flmap-mvp/0.1"}

    async with httpx.AsyncClient(timeout=30) as client:
        # Best-effort: direct query by license number is not documented; we store placeholder if fetch fails.
        r = await client.get(url, params=params, headers=headers)
        html = r.text

    # MVP: we can't reliably locate a specific license without the proper DBPR postback sequence.
    # So we store an "unknown" placeholder and expect manual enrichment or improved parser.
    name = None
    status = None
    expires = None

    # If someone pasted a license detail page HTML into this function later, these regexes help.
    m = NAME_RE.search(html); 
    if m: name = m.group(1).strip()
    m = STATUS_RE.search(html)
    if m: status = m.group(1).strip()
    m = EXP_RE.search(html)
    if m: expires = _parse_date(m.group(1))

    async with pool.acquire() as con:
        row = await con.fetchrow(
            """INSERT INTO dbpr_licenses(
                    license_number, license_type, board_category,
                    licensee_name_raw, status, expires_on,
                    discipline_flag, source_url, last_seen_at
                )
                VALUES ($1,NULL,$2,$3,$4,$5,false,$6,$7)
                ON CONFLICT (license_number, board_category) DO UPDATE SET
                    licensee_name_raw=COALESCE(EXCLUDED.licensee_name_raw, dbpr_licenses.licensee_name_raw),
                    status=COALESCE(EXCLUDED.status, dbpr_licenses.status),
                    expires_on=COALESCE(EXCLUDED.expires_on, dbpr_licenses.expires_on),
                    source_url=EXCLUDED.source_url,
                    last_seen_at=EXCLUDED.last_seen_at,
                    updated_at=now()
                RETURNING *""",
            license_number, board_category, name, status, expires, url, datetime.now(timezone.utc)
        )
    return dict(row)
