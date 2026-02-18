from fastapi import APIRouter, HTTPException
from app.core.db import get_pool

router = APIRouter()

@router.get("/{address_id}")
async def get_address(address_id: str):
    pool = await get_pool()
    async with pool.acquire() as con:
        addr = await con.fetchrow("SELECT * FROM addresses WHERE address_id::text=$1", address_id)
        if not addr:
            raise HTTPException(status_code=404, detail="Address not found")

        entities = await con.fetch(
            """SELECT sunbiz_doc_number, entity_name_raw, status
                FROM sunbiz_entities
                WHERE principal_address_id = $1 OR mailing_address_id = $1 OR registered_agent_address_id = $1
                ORDER BY entity_name_raw
                LIMIT 200""", addr["address_id"]
        )
        licenses = await con.fetch(
            """SELECT license_number, licensee_name_raw, status, expires_on
                FROM dbpr_licenses
                WHERE main_address_id = $1 OR mailing_address_id = $1 OR location_address_id = $1
                ORDER BY licensee_name_raw
                LIMIT 200""", addr["address_id"]
        )
        permits_mdc = await con.fetch(
            """SELECT permit_id, permit_type, status, issued_date, job_value
                FROM permits_mdc
                WHERE address_id = $1
                ORDER BY issued_date DESC NULLS LAST
                LIMIT 200""", addr["address_id"]
        )
        permits_miami = await con.fetch(
            """SELECT permit_id, permit_type, status, issued_date, job_value
                FROM permits_miami
                WHERE address_id = $1
                ORDER BY issued_date DESC NULLS LAST
                LIMIT 200""", addr["address_id"]
        )
    d=dict(addr)
    d["entities"]=[dict(x) for x in entities]
    d["licenses"]=[dict(x) for x in licenses]
    d["permits"]={"mdc":[dict(x) for x in permits_mdc], "miami":[dict(x) for x in permits_miami]}
    return d
