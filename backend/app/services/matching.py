from __future__ import annotations
from app.core.db import get_pool

# Thresholds (tune in production)
LICENSE_ENTITY_AUTO = 0.85
LICENSE_ENTITY_PENDING = 0.75

PERMIT_LICENSE_AUTO = 0.86
PERMIT_LICENSE_PENDING = 0.78

async def run_license_entity_linking(limit: int = 200000):
    """Link DBPR licenses to Sunbiz entities using trigram similarity + optional address boosts.
    Writes status='auto' for high-confidence; 'pending' for borderline."""
    pool = await get_pool()
    async with pool.acquire() as con:
        rows = await con.fetch(
            """WITH cand AS (
                   SELECT l.license_id, e.entity_id,
                          similarity(l.licensee_name_norm, e.entity_name_norm) AS sim,
                          (CASE WHEN l.main_address_id IS NOT NULL AND (l.main_address_id = e.principal_address_id OR l.main_address_id = e.mailing_address_id OR l.main_address_id = e.registered_agent_address_id)
                                THEN 0.05 ELSE 0 END) AS addr_boost,
                          (CASE WHEN e.status ILIKE '%INACTIVE%' OR e.status ILIKE '%DISSOL%' THEN -0.10 ELSE 0 END) AS status_penalty
                   FROM dbpr_licenses l
                   JOIN sunbiz_entities e
                     ON (l.licensee_name_norm % e.entity_name_norm)
                   WHERE l.licensee_name_norm <> '' AND e.entity_name_norm <> ''
                 )
                 SELECT license_id, entity_id,
                        GREATEST(0, LEAST(1, sim + addr_boost + status_penalty)) AS match_score,
                        sim, addr_boost
                 FROM cand
                 ORDER BY match_score DESC
                 LIMIT $1""", limit
        )
        async with con.transaction():
            for r in rows:
                score = float(r["match_score"])
                if score < LICENSE_ENTITY_PENDING:
                    continue
                method = "fuzzy_name"
                if float(r["sim"]) >= 0.95:
                    method = "exact_name"
                if float(r["addr_boost"]) > 0:
                    method = method + "+address"
                status = "auto" if score >= LICENSE_ENTITY_AUTO else "pending"
                await con.execute(
                    """INSERT INTO license_entity_links(license_id, entity_id, match_method, match_score, status)
                         VALUES ($1,$2,$3,$4,$5::link_status)
                         ON CONFLICT (license_id, entity_id) DO UPDATE SET
                            match_method=EXCLUDED.match_method,
                            match_score=EXCLUDED.match_score,
                            status=CASE
                              WHEN license_entity_links.status IN ('approved','rejected') THEN license_entity_links.status
                              ELSE EXCLUDED.status
                            END,
                            created_at=now()""",
                    r["license_id"], r["entity_id"], method, score, status
                )

async def run_permit_linking(source: str = "mdc", limit: int = 200000):
    """Link permits to licenses via name similarity.
    Writes status='auto' for high-confidence; 'pending' for borderline."""
    if source not in ("mdc","miami"):
        return
    table = "permits_mdc" if source=="mdc" else "permits_miami"
    pool = await get_pool()
    async with pool.acquire() as con:
        rows = await con.fetch(
            f"""WITH cand AS (
                    SELECT p.permit_id, l.license_id,
                           similarity(p.contractor_name_norm, l.licensee_name_norm) AS sim
                    FROM {table} p
                    JOIN dbpr_licenses l
                      ON (p.contractor_name_norm % l.licensee_name_norm)
                    WHERE p.contractor_name_norm <> '' AND l.licensee_name_norm <> ''
                 )
                 SELECT permit_id, license_id, sim
                 FROM cand
                 WHERE sim >= 0.70
                 ORDER BY sim DESC
                 LIMIT $1""", limit
        )
        async with con.transaction():
            for r in rows:
                sim = float(r["sim"])
                if sim < PERMIT_LICENSE_PENDING:
                    continue
                status = "auto" if sim >= PERMIT_LICENSE_AUTO else "pending"
                await con.execute(
                    """INSERT INTO contractor_permit_links(license_id, source, permit_id, match_method, match_score, status)
                         VALUES ($1,$2,$3,'fuzzy_name',$4,$5::link_status)
                         ON CONFLICT (source, permit_id, license_id) DO UPDATE SET
                            match_method=EXCLUDED.match_method,
                            match_score=EXCLUDED.match_score,
                            status=CASE
                              WHEN contractor_permit_links.status IN ('approved','rejected') THEN contractor_permit_links.status
                              ELSE EXCLUDED.status
                            END,
                            created_at=now()""",
                    r["license_id"], source, r["permit_id"], sim, status
                )

async def run_permit_linking_all():
    await run_permit_linking("mdc")
    await run_permit_linking("miami")
