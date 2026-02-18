"""Sunbiz loader (MVP)

This loader expects you to download Sunbiz quarterly datasets and provide file paths.

Because Sunbiz offers multiple formats and occasionally changes layouts, the loader is designed as:
- A robust CSV/TSV reader with configurable column mapping
- A safe upsert pipeline

Usage:
python -m app.etl.sunbiz_loader --entities path/to/entities.csv --officers path/to/officers.csv

You may need to adjust the column mappings below to match the dataset you downloaded:
https://dos.fl.gov/sunbiz/other-services/data-downloads/
"""

import argparse
import csv
from datetime import datetime, timezone
from app.core.db import get_pool
from app.etl.normalize import normalize_address
from app.utils.text import norm_name

def guess_dialect(path: str):
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        sample = f.read(4096)
    try:
        return csv.Sniffer().sniff(sample)
    except:
        return csv.excel

async def upsert_address(con, raw_address: str | None, city: str | None, state: str | None, zip_code: str | None):
    std = normalize_address(raw_address)
    row = await con.fetchrow(
        """SELECT address_id FROM addresses
            WHERE std_address=$1 AND coalesce(city,'')=coalesce($2,'') AND coalesce(state,'')=coalesce($3,'') AND coalesce(zip,'')=coalesce($4,'')
            LIMIT 1""", std, city, state, zip_code
    )
    if row:
        return row["address_id"]
    row = await con.fetchrow(
        """INSERT INTO addresses(raw_address, std_address, city, state, zip)
            VALUES ($1,$2,$3,$4,$5)
            RETURNING address_id""", raw_address, std, city, state, zip_code
    )
    return row["address_id"]

async def load_entities(path: str):
    pool = await get_pool()
    dialect = guess_dialect(path)
    with open(path, "r", encoding="utf-8", errors="ignore", newline="") as f:
        reader = csv.DictReader(f, dialect=dialect)
        async with pool.acquire() as con:
            async with con.transaction():
                for i, r in enumerate(reader, start=1):
                    # ---- Column mappings (EDIT if needed) ----
                    doc = (r.get("document_number") or r.get("DOC_NUMBER") or r.get("DocumentNumber") or "").strip()
                    name = (r.get("entity_name") or r.get("ENTITY_NAME") or r.get("EntityName") or "").strip()
                    status = (r.get("status") or r.get("STATUS") or "").strip()
                    inc_date = (r.get("incorporation_date") or r.get("INC_DATE") or "").strip()

                    principal_addr = (r.get("principal_address") or r.get("PRINCIPAL_ADDRESS") or "").strip()
                    principal_city = (r.get("principal_city") or r.get("PRINCIPAL_CITY") or "").strip() or None
                    principal_state = (r.get("principal_state") or r.get("PRINCIPAL_STATE") or "FL").strip() or "FL"
                    principal_zip = (r.get("principal_zip") or r.get("PRINCIPAL_ZIP") or "").strip() or None

                    mailing_addr = (r.get("mailing_address") or r.get("MAILING_ADDRESS") or "").strip()
                    mailing_city = (r.get("mailing_city") or r.get("MAILING_CITY") or "").strip() or None
                    mailing_state = (r.get("mailing_state") or r.get("MAILING_STATE") or "FL").strip() or "FL"
                    mailing_zip = (r.get("mailing_zip") or r.get("MAILING_ZIP") or "").strip() or None

                    ra_name = (r.get("registered_agent_name") or r.get("RA_NAME") or "").strip()
                    ra_addr = (r.get("registered_agent_address") or r.get("RA_ADDRESS") or "").strip()
                    ra_city = (r.get("registered_agent_city") or r.get("RA_CITY") or "").strip() or None
                    ra_state = (r.get("registered_agent_state") or r.get("RA_STATE") or "FL").strip() or "FL"
                    ra_zip = (r.get("registered_agent_zip") or r.get("RA_ZIP") or "").strip() or None

                    if not doc:
                        continue

                    principal_id = await upsert_address(con, principal_addr, principal_city, principal_state, principal_zip) if principal_addr else None
                    mailing_id = await upsert_address(con, mailing_addr, mailing_city, mailing_state, mailing_zip) if mailing_addr else None
                    ra_addr_id = await upsert_address(con, ra_addr, ra_city, ra_state, ra_zip) if ra_addr else None

                    inc_dt = None
                    if inc_date:
                        for fmt in ("%Y-%m-%d","%m/%d/%Y","%Y%m%d"):
                            try:
                                inc_dt = datetime.strptime(inc_date, fmt).date()
                                break
                            except:
                                pass

                    await con.execute(
                        """INSERT INTO sunbiz_entities(
                                sunbiz_doc_number, entity_name_raw, status, incorporation_date,
                                principal_address_id, mailing_address_id,
                                registered_agent_name_raw, registered_agent_address_id, last_seen_at
                             )
                             VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
                             ON CONFLICT (sunbiz_doc_number) DO UPDATE SET
                                entity_name_raw=EXCLUDED.entity_name_raw,
                                status=EXCLUDED.status,
                                incorporation_date=EXCLUDED.incorporation_date,
                                principal_address_id=EXCLUDED.principal_address_id,
                                mailing_address_id=EXCLUDED.mailing_address_id,
                                registered_agent_name_raw=EXCLUDED.registered_agent_name_raw,
                                registered_agent_address_id=EXCLUDED.registered_agent_address_id,
                                last_seen_at=EXCLUDED.last_seen_at,
                                updated_at=now()""",
                        doc, name, status, inc_dt,
                        principal_id, mailing_id,
                        ra_name, ra_addr_id, datetime.now(timezone.utc)
                    )

                    if i % 5000 == 0:
                        print(f"Loaded {i} entities...")

async def load_officers(path: str):
    pool = await get_pool()
    dialect = guess_dialect(path)
    with open(path, "r", encoding="utf-8", errors="ignore", newline="") as f:
        reader = csv.DictReader(f, dialect=dialect)
        async with pool.acquire() as con:
            async with con.transaction():
                for i, r in enumerate(reader, start=1):
                    doc = (r.get("document_number") or r.get("DOC_NUMBER") or "").strip()
                    officer = (r.get("officer_name") or r.get("OFFICER_NAME") or "").strip()
                    title = (r.get("title") or r.get("TITLE") or "").strip() or None
                    off_addr = (r.get("officer_address") or r.get("OFFICER_ADDRESS") or "").strip()
                    off_city = (r.get("officer_city") or r.get("OFFICER_CITY") or "").strip() or None
                    off_state = (r.get("officer_state") or r.get("OFFICER_STATE") or "FL").strip() or "FL"
                    off_zip = (r.get("officer_zip") or r.get("OFFICER_ZIP") or "").strip() or None

                    if not doc or not officer:
                        continue

                    ent = await con.fetchrow("SELECT entity_id FROM sunbiz_entities WHERE sunbiz_doc_number=$1", doc)
                    if not ent:
                        continue
                    addr_id = await upsert_address(con, off_addr, off_city, off_state, off_zip) if off_addr else None

                    await con.execute(
                        """INSERT INTO sunbiz_officers(entity_id, officer_name_raw, title, officer_address_id)
                             VALUES ($1,$2,$3,$4)""",
                        ent["entity_id"], officer, title, addr_id
                    )

                    if i % 10000 == 0:
                        print(f"Loaded {i} officers...")

async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entities", required=True, help="Path to Sunbiz entities file (CSV/TSV)")
    ap.add_argument("--officers", required=False, help="Path to Sunbiz officers file (CSV/TSV)")
    args = ap.parse_args()

    await load_entities(args.entities)
    if args.officers:
        await load_officers(args.officers)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
