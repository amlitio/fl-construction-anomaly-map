from fastapi import APIRouter, HTTPException
from app.core.db import get_pool

router = APIRouter()

@router.get("/{sunbiz_doc_number}")
async def get_entity(sunbiz_doc_number: str):
    pool = await get_pool()
    async with pool.acquire() as con:
        row = await con.fetchrow(
            """SELECT e.*,
                       ap.std_address AS principal_address,
                       am.std_address AS mailing_address,
                       ar.std_address AS registered_agent_address
                FROM sunbiz_entities e
                LEFT JOIN addresses ap ON ap.address_id = e.principal_address_id
                LEFT JOIN addresses am ON am.address_id = e.mailing_address_id
                LEFT JOIN addresses ar ON ar.address_id = e.registered_agent_address_id
                WHERE e.sunbiz_doc_number = $1
                LIMIT 1""", sunbiz_doc_number
        )
        if not row:
            raise HTTPException(status_code=404, detail="Entity not found")
        officers = await con.fetch(
            """SELECT officer_name_raw, title
                FROM sunbiz_officers
                WHERE entity_id = $1
                ORDER BY officer_name_raw""", row["entity_id"]
        )
        linked_licenses = await con.fetch(
            """SELECT l.license_number, l.licensee_name_raw, le.match_method, le.match_score
                FROM license_entity_links le
                JOIN dbpr_licenses l ON l.license_id = le.license_id
                WHERE le.entity_id = $1
                ORDER BY le.match_score DESC""", row["entity_id"]
        )
        # Related entities (same RA or principal address)
        related = await con.fetch(
            """SELECT sunbiz_doc_number, entity_name_raw, status
                FROM sunbiz_entities
                WHERE (registered_agent_name_norm = $1 AND $1 <> '')
                   OR (principal_address_id = $2 AND $2 IS NOT NULL)
                ORDER BY entity_name_raw
                LIMIT 50""", row["registered_agent_name_norm"] or "", row["principal_address_id"]
        )
    d=dict(row)
    d["officers"]=[dict(x) for x in officers]
    d["linked_licenses"]=[dict(x) for x in linked_licenses]
    d["related_entities"]=[dict(x) for x in related]
    return d
