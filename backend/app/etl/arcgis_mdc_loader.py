"""ArcGIS loader for Miami-Dade permits (MVP)

This pulls features from the configured ArcGIS REST endpoint and upserts into:
- addresses
- permits_mdc

Endpoint config via env: MDC_ARCGIS_URL

Notes:
- ArcGIS servers may have max record limits; we paginate using resultOffset/resultRecordCount.
- Field names vary by dataset; adjust FIELD_MAP if the server schema differs.

Source: https://gis-mdc.opendata.arcgis.com/datasets/MDC::building-permit/about
"""

import os
import math
import asyncio
from datetime import datetime, timezone
import httpx
from app.core.config import settings
from app.core.db import get_pool
from app.etl.normalize import normalize_address

FIELD_MAP = {
    # Adjust based on the ArcGIS layer fields
    "permit_id": ["PERMITNO", "PermitNo", "permit_id", "PERMIT_ID"],
    "issued_date": ["ISSUEDDATE", "IssuedDate", "issued_date", "ISSUE_DATE"],
    "status": ["STATUS", "Status", "status"],
    "permit_type": ["PERMITTYPE", "PermitType", "permit_type", "TYPE"],
    "job_value": ["JOBVALUE", "JobValue", "job_value", "VALUATION"],
    "address": ["ADDRESS", "Address", "SITEADDR", "site_address"],
    "city": ["CITY", "City"],
    "zip": ["ZIP", "Zip", "ZIPCODE"],
}

def pick(attrs: dict, keys: list[str]):
    for k in keys:
        if k in attrs and attrs[k] not in (None, ""):
            return attrs[k]
    return None

async def upsert_address(con, raw_address: str | None, city: str | None, state: str | None, zip_code: str | None, lonlat: tuple[float,float] | None):
    std = normalize_address(raw_address)
    row = await con.fetchrow(
        """SELECT address_id FROM addresses
            WHERE std_address=$1 AND coalesce(city,'')=coalesce($2,'') AND coalesce(state,'')=coalesce($3,'') AND coalesce(zip,'')=coalesce($4,'')
            LIMIT 1""", std, city, state, zip_code
    )
    if row:
        return row["address_id"]
    geom = None
    if lonlat:
        lon, lat = lonlat
        geom = f"SRID=4326;POINT({lon} {lat})"
    row = await con.fetchrow(
        """INSERT INTO addresses(raw_address, std_address, city, state, zip, geom, source_best_latlon, geocode_confidence)
            VALUES ($1,$2,$3,$4,$5, CASE WHEN $6::text IS NULL THEN NULL ELSE ST_GeogFromText($6) END, $7, $8)
            RETURNING address_id""",
        raw_address, std, city, state, zip_code, geom,
        "arcgis", 0.9 if lonlat else None
    )
    return row["address_id"]

async def fetch_page(client: httpx.AsyncClient, base_url: str, offset: int, size: int):
    params = {
        "where": "1=1",
        "outFields": "*",
        "f": "json",
        "resultOffset": offset,
        "resultRecordCount": size,
        "outSR": 4326,
        "returnGeometry": "true",
    }
    r = await client.get(base_url.rstrip("/") + "/query", params=params)
    r.raise_for_status()
    return r.json()

async def main():
    url = settings.mdc_arcgis_url
    page_size = 2000

    async with httpx.AsyncClient(timeout=60) as client:
        # get count
        count_params = {"where":"1=1", "returnCountOnly":"true", "f":"json"}
        rc = await client.get(url.rstrip("/") + "/query", params=count_params)
        rc.raise_for_status()
        total = int(rc.json().get("count", 0))
        pages = math.ceil(total / page_size) if total else 0
        print(f"MDC permits: {total} records, {pages} pages")

        pool = await get_pool()
        async with pool.acquire() as con:
            for p in range(pages):
                offset = p * page_size
                data = await fetch_page(client, url, offset, page_size)
                feats = data.get("features", [])
                async with con.transaction():
                    for feat in feats:
                        attrs = feat.get("attributes", {}) or {}
                        geom = feat.get("geometry") or {}
                        permit_id = str(pick(attrs, FIELD_MAP["permit_id"]) or "").strip()
                        if not permit_id:
                            continue

                        raw_addr = pick(attrs, FIELD_MAP["address"])
                        city = pick(attrs, FIELD_MAP["city"])
                        zip_code = str(pick(attrs, FIELD_MAP["zip"]) or "").strip() or None
                        lonlat = None
                        if "x" in geom and "y" in geom:
                            lonlat = (float(geom["x"]), float(geom["y"]))

                        addr_id = await upsert_address(con, raw_addr, city, "FL", zip_code, lonlat)

                        issued = pick(attrs, FIELD_MAP["issued_date"])
                        issued_date = None
                        # ArcGIS dates can be epoch millis
                        if isinstance(issued, (int, float)):
                            try:
                                issued_date = datetime.fromtimestamp(issued/1000, tz=timezone.utc).date()
                            except:
                                pass

                        status = pick(attrs, FIELD_MAP["status"])
                        ptype = pick(attrs, FIELD_MAP["permit_type"])
                        job_value = pick(attrs, FIELD_MAP["job_value"])
                        try:
                            job_value = float(job_value) if job_value not in (None,"") else None
                        except:
                            job_value = None

                        await con.execute(
                            """INSERT INTO permits_mdc(permit_id, issued_date, status, permit_type, job_value, address_id, dataset_version, source_url, updated_at)
                                 VALUES ($1,$2,$3,$4,$5,$6,$7,$8, now())
                                 ON CONFLICT (permit_id) DO UPDATE SET
                                    issued_date=EXCLUDED.issued_date,
                                    status=EXCLUDED.status,
                                    permit_type=EXCLUDED.permit_type,
                                    job_value=EXCLUDED.job_value,
                                    address_id=EXCLUDED.address_id,
                                    dataset_version=EXCLUDED.dataset_version,
                                    source_url=EXCLUDED.source_url,
                                    updated_at=now()""",
                            permit_id, issued_date, status, ptype, job_value, addr_id, "arcgis", url
                        )
                if (p+1) % 1 == 0:
                    print(f"Loaded page {p+1}/{pages}")
    print("Done.")

if __name__ == "__main__":
    asyncio.run(main())
