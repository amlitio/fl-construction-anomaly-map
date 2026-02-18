from fastapi import APIRouter, Query
from app.core.db import get_pool
from app.models.schemas import SearchResult
from app.utils.text import norm_name

router = APIRouter()

@router.get("", response_model=list[SearchResult])
async def search(q: str = Query(..., min_length=2), limit: int = 25):
    pool = await get_pool()
    qn = norm_name(q)

    async with pool.acquire() as con:
        # Licenses
        lic_rows = await con.fetch(
            """SELECT license_id::text AS id,
                       license_number,
                       licensee_name_raw,
                       status,
                       similarity(licensee_name_norm, $1) AS sim
                FROM dbpr_licenses
                WHERE licensee_name_norm % $1 OR license_number ILIKE '%'||$2||'%'
                ORDER BY sim DESC NULLS LAST
                LIMIT $3""", qn, q, limit
        )

        ent_rows = await con.fetch(
            """SELECT entity_id::text AS id,
                       sunbiz_doc_number,
                       entity_name_raw,
                       status,
                       similarity(entity_name_norm, $1) AS sim
                FROM sunbiz_entities
                WHERE entity_name_norm % $1 OR sunbiz_doc_number ILIKE '%'||$2||'%'
                ORDER BY sim DESC NULLS LAST
                LIMIT $3""", qn, q, limit
        )

        addr_rows = await con.fetch(
            """SELECT address_id::text AS id,
                       std_address,
                       city, state, zip,
                       similarity(coalesce(std_address,''), $2) AS sim
                FROM addresses
                WHERE std_address ILIKE '%'||$2||'%'
                ORDER BY sim DESC NULLS LAST
                LIMIT $1""", limit, q
        )

        permit_rows = await con.fetch(
            """(SELECT 'mdc' AS source, permit_id, permit_type, issued_date
                 FROM permits_mdc
                 WHERE permit_id ILIKE '%'||$1||'%'
                 LIMIT $2)
                UNION ALL
                (SELECT 'miami' AS source, permit_id, permit_type, issued_date
                 FROM permits_miami
                 WHERE permit_id ILIKE '%'||$1||'%'
                 LIMIT $2)""", q, limit
        )

    results: list[SearchResult] = []
    for r in lic_rows:
        results.append(SearchResult(
            type="license",
            id=r["id"],
            label=f'{r["license_number"]} — {r["licensee_name_raw"] or ""}'.strip(),
            subtitle=r["status"],
            score=float(r["sim"] or 0),
        ))
    for r in ent_rows:
        results.append(SearchResult(
            type="entity",
            id=r["id"],
            label=f'{r["sunbiz_doc_number"]} — {r["entity_name_raw"] or ""}'.strip(),
            subtitle=r["status"],
            score=float(r["sim"] or 0),
        ))
    for r in permit_rows:
        results.append(SearchResult(
            type="permit",
            id=f'{r["source"]}:{r["permit_id"]}',
            label=f'{r["permit_id"]} ({r["source"]})',
            subtitle=str(r["permit_type"] or ""),
        ))
    for r in addr_rows:
        label = f'{r["std_address"] or ""}, {r["city"] or ""} {r["state"] or ""} {r["zip"] or ""}'.strip()
        results.append(SearchResult(type="address", id=r["id"], label=label, score=float(r["sim"] or 0)))

    # Sort by score where present
    results.sort(key=lambda x: (x.score is None, -(x.score or 0)))
    return results[:limit]
