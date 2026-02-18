from fastapi import APIRouter, HTTPException
from app.core.db import get_pool
from app.services.scoring import (
    score_license_row, score_address_cluster, score_network, score_permit_outliers, assemble_score
)

router = APIRouter()

@router.get("/license/{license_id}")
async def score_license(license_id: str):
    pool = await get_pool()
    async with pool.acquire() as con:
        lic = await con.fetchrow("SELECT * FROM dbpr_licenses WHERE license_id::text=$1", license_id)
        if not lic:
            raise HTTPException(status_code=404, detail="License not found")

        # Base A
        A, components, reasons, inputs = score_license_row(dict(lic))

        # Address clustering (main address)
        std_addr = None
        entity_count = 0
        license_count = 0
        if lic["main_address_id"]:
            addr = await con.fetchrow("SELECT std_address FROM addresses WHERE address_id=$1", lic["main_address_id"])
            std_addr = (addr["std_address"] if addr else None)
            entity_count = await con.fetchval(
                """SELECT count(*) FROM sunbiz_entities
                    WHERE principal_address_id=$1 OR mailing_address_id=$1 OR registered_agent_address_id=$1""", lic["main_address_id"]
            )
            license_count = await con.fetchval(
                """SELECT count(*) FROM dbpr_licenses
                    WHERE main_address_id=$1 OR mailing_address_id=$1 OR location_address_id=$1""", lic["main_address_id"]
            )
        B, breasons, binputs = score_address_cluster(std_addr, int(entity_count or 0), int(license_count or 0))
        components["address_cluster"] = B
        reasons.extend(breasons)
        inputs.update({"address_cluster": binputs})

        # Network concentration via linked entity (best match)
        ra_count = 0
        top_officer_count = 0
        shared_officer_count = 0
        best_entity = await con.fetchrow(
            """SELECT e.entity_id, e.registered_agent_name_norm
                FROM license_entity_links le
                JOIN sunbiz_entities e ON e.entity_id = le.entity_id
                WHERE le.license_id = $1
                ORDER BY le.match_score DESC
                LIMIT 1""", lic["license_id"]
        )
        if best_entity and best_entity["registered_agent_name_norm"]:
            ra_count = await con.fetchval(
                """SELECT count(*) FROM sunbiz_entities
                    WHERE registered_agent_name_norm = $1""", best_entity["registered_agent_name_norm"]
            )
        # Officer spread (top officer on many entities) using officers linked to best entity
        if best_entity:
            officers = await con.fetch(
                """SELECT officer_name_norm FROM sunbiz_officers WHERE entity_id=$1""", best_entity["entity_id"]
            )
            officer_norms = [o["officer_name_norm"] for o in officers if o["officer_name_norm"]]
            if officer_norms:
                top_officer_count = await con.fetchval(
                    """SELECT max(cnt) FROM (
                            SELECT officer_name_norm, count(distinct entity_id) AS cnt
                            FROM sunbiz_officers
                            WHERE officer_name_norm = ANY($1::text[])
                            GROUP BY officer_name_norm
                        ) s""", officer_norms
                ) or 0
                shared_officer_count = await con.fetchval(
                    """SELECT count(*) FROM (
                            SELECT officer_name_norm, count(distinct entity_id) AS cnt
                            FROM sunbiz_officers
                            WHERE officer_name_norm = ANY($1::text[])
                            GROUP BY officer_name_norm
                            HAVING count(distinct entity_id) >= 3
                        ) t""", officer_norms
                ) or 0

        C, creasons, cinputs = score_network(int(ra_count or 0), int(top_officer_count or 0), int(shared_officer_count or 0))
        components["network_concentration"] = C
        reasons.extend(creasons)
        inputs.update({"network": cinputs})

        # Permit outliers (MVP: compute vs peers across all permits for same permit_type and source in last 90d)
        # We use contractor_permit_links when available; otherwise fall back to name match is not done here.
        count_90d = 0
        value_90d = 0.0
        peer_median_count = 0.0
        peer_p95_count = 0.0
        peer_median_value = 0.0
        peer_p95_value = 0.0

        # compute on MDC only for MVP (extend by source later)
        permit_type = None
        # pick most common permit_type among linked permits
        permit_type = await con.fetchval(
            """SELECT p.permit_type
                FROM contractor_permit_links cpl
                JOIN permits_mdc p ON p.permit_id = cpl.permit_id
                WHERE cpl.license_id = $1 AND cpl.source='mdc' AND p.issued_date >= (CURRENT_DATE - INTERVAL '90 days')
                GROUP BY p.permit_type
                ORDER BY count(*) DESC
                LIMIT 1""", lic["license_id"]
        )
        if permit_type:
            count_90d = await con.fetchval(
                """SELECT count(*) FROM contractor_permit_links cpl
                    JOIN permits_mdc p ON p.permit_id=cpl.permit_id
                    WHERE cpl.license_id=$1 AND cpl.source='mdc' AND p.permit_type=$2
                      AND p.issued_date >= (CURRENT_DATE - INTERVAL '90 days')""", lic["license_id"], permit_type
            ) or 0
            value_90d = await con.fetchval(
                """SELECT coalesce(sum(p.job_value),0) FROM contractor_permit_links cpl
                    JOIN permits_mdc p ON p.permit_id=cpl.permit_id
                    WHERE cpl.license_id=$1 AND cpl.source='mdc' AND p.permit_type=$2
                      AND p.issued_date >= (CURRENT_DATE - INTERVAL '90 days')""", lic["license_id"], permit_type
            ) or 0.0

            # peer distribution: counts per contractor (license_id) for same type
            peer_median_count = await con.fetchval(
                """WITH counts AS (
                        SELECT cpl.license_id, count(*) AS n
                        FROM contractor_permit_links cpl
                        JOIN permits_mdc p ON p.permit_id=cpl.permit_id
                        WHERE cpl.source='mdc' AND p.permit_type=$1
                          AND p.issued_date >= (CURRENT_DATE - INTERVAL '90 days')
                        GROUP BY cpl.license_id
                     )
                     SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY n) FROM counts""", permit_type
            ) or 0.0
            peer_p95_count = await con.fetchval(
                """WITH counts AS (
                        SELECT cpl.license_id, count(*) AS n
                        FROM contractor_permit_links cpl
                        JOIN permits_mdc p ON p.permit_id=cpl.permit_id
                        WHERE cpl.source='mdc' AND p.permit_type=$1
                          AND p.issued_date >= (CURRENT_DATE - INTERVAL '90 days')
                        GROUP BY cpl.license_id
                     )
                     SELECT percentile_cont(0.95) WITHIN GROUP (ORDER BY n) FROM counts""", permit_type
            ) or 0.0

            peer_median_value = await con.fetchval(
                """WITH vals AS (
                        SELECT cpl.license_id, coalesce(sum(p.job_value),0) AS v
                        FROM contractor_permit_links cpl
                        JOIN permits_mdc p ON p.permit_id=cpl.permit_id
                        WHERE cpl.source='mdc' AND p.permit_type=$1
                          AND p.issued_date >= (CURRENT_DATE - INTERVAL '90 days')
                        GROUP BY cpl.license_id
                     )
                     SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY v) FROM vals""", permit_type
            ) or 0.0
            peer_p95_value = await con.fetchval(
                """WITH vals AS (
                        SELECT cpl.license_id, coalesce(sum(p.job_value),0) AS v
                        FROM contractor_permit_links cpl
                        JOIN permits_mdc p ON p.permit_id=cpl.permit_id
                        WHERE cpl.source='mdc' AND p.permit_type=$1
                          AND p.issued_date >= (CURRENT_DATE - INTERVAL '90 days')
                        GROUP BY cpl.license_id
                     )
                     SELECT percentile_cont(0.95) WITHIN GROUP (ORDER BY v) FROM vals""", permit_type
            ) or 0.0

        D, dreasons, dinputs = score_permit_outliers(
            int(count_90d),
            float(peer_median_count),
            float(peer_p95_count),
            float(value_90d),
            float(peer_median_value),
            float(peer_p95_value),
        )
        components["permit_outliers"] = D
        reasons.extend(dreasons)
        inputs.update({"permit_outliers": {"permit_type": permit_type, **dinputs}})

        payload = assemble_score("license", license_id, components, reasons, inputs)

        # persist snapshot
        await con.execute(
            """INSERT INTO score_snapshots(subject_type, subject_id, score_total, score_components, reasons, inputs_hash, algo_version)
                 VALUES ('license', $1::uuid, $2, $3::jsonb, $4::jsonb, $5, $6)""",
            license_id, payload["score_total"], payload["components"], payload["reasons"], payload["inputs_hash"], payload["algo_version"]
        )

    return payload

@router.get("/address/{address_id}")
async def score_address(address_id: str):
    pool = await get_pool()
    async with pool.acquire() as con:
        addr = await con.fetchrow("SELECT * FROM addresses WHERE address_id::text=$1", address_id)
        if not addr:
            raise HTTPException(status_code=404, detail="Address not found")

        entity_count = await con.fetchval(
            """SELECT count(*) FROM sunbiz_entities
                WHERE principal_address_id=$1 OR mailing_address_id=$1 OR registered_agent_address_id=$1""", addr["address_id"]
        ) or 0
        license_count = await con.fetchval(
            """SELECT count(*) FROM dbpr_licenses
                WHERE main_address_id=$1 OR mailing_address_id=$1 OR location_address_id=$1""", addr["address_id"]
        ) or 0

        B, breasons, binputs = score_address_cluster(addr.get("std_address"), int(entity_count), int(license_count))
        components = {"license_health": 0, "address_cluster": B, "network_concentration": 0, "permit_outliers": 0}
        reasons = breasons
        inputs = {"address_id": address_id, "address_cluster": binputs}

        payload = assemble_score("address", address_id, components, reasons, inputs)

        await con.execute(
            """INSERT INTO score_snapshots(subject_type, subject_id, score_total, score_components, reasons, inputs_hash, algo_version)
                 VALUES ('address', $1::uuid, $2, $3::jsonb, $4::jsonb, $5, $6)""",
            address_id, payload["score_total"], payload["components"], payload["reasons"], payload["inputs_hash"], payload["algo_version"]
        )
    return payload
