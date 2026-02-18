from fastapi import APIRouter, HTTPException
from app.core.db import get_pool

router = APIRouter()

@router.get("/{source}/{permit_id}")
async def get_permit(source: str, permit_id: str):
    if source not in ("mdc","miami"):
        raise HTTPException(status_code=400, detail="source must be mdc or miami")
    pool = await get_pool()
    table = "permits_mdc" if source=="mdc" else "permits_miami"
    async with pool.acquire() as con:
        row = await con.fetchrow(f"SELECT * FROM {table} WHERE permit_id=$1", permit_id)
        if not row:
            raise HTTPException(status_code=404, detail="Permit not found")
        addr = None
        if row.get("address_id"):
            addr = await con.fetchrow("SELECT address_id::text, std_address, city, state, zip FROM addresses WHERE address_id=$1", row["address_id"])
        # linked contractor licenses if any
        links = await con.fetch(
            """SELECT l.license_number, l.licensee_name_raw, cpl.match_method, cpl.match_score
                FROM contractor_permit_links cpl
                JOIN dbpr_licenses l ON l.license_id = cpl.license_id
                WHERE cpl.source = $1 AND cpl.permit_id = $2
                ORDER BY cpl.match_score DESC""", source, permit_id
        )
    d=dict(row)
    d["address"]=dict(addr) if addr else None
    d["linked_licenses"]=[dict(x) for x in links]
    return d
