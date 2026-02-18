from fastapi import APIRouter, HTTPException
from app.core.db import get_pool

router = APIRouter()

@router.get("/{license_number}")
async def get_license(license_number: str):
    pool = await get_pool()
    async with pool.acquire() as con:
        row = await con.fetchrow(
            """SELECT l.*, 
                       a1.std_address AS main_address,
                       a2.std_address AS mailing_address,
                       a3.std_address AS location_address
                FROM dbpr_licenses l
                LEFT JOIN addresses a1 ON a1.address_id = l.main_address_id
                LEFT JOIN addresses a2 ON a2.address_id = l.mailing_address_id
                LEFT JOIN addresses a3 ON a3.address_id = l.location_address_id
                WHERE l.license_number = $1
                LIMIT 1""", license_number
        )
        if not row:
            raise HTTPException(status_code=404, detail="License not found")
        # linked entities
        links = await con.fetch(
            """SELECT e.sunbiz_doc_number, e.entity_name_raw, le.match_method, le.match_score
                FROM license_entity_links le
                JOIN sunbiz_entities e ON e.entity_id = le.entity_id
                WHERE le.license_id = $1
                ORDER BY le.match_score DESC""", row["license_id"]
        )
    d = dict(row)
    d["linked_entities"] = [dict(x) for x in links]
    return d
