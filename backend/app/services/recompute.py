from __future__ import annotations
from app.core.db import get_pool
from app.services.scoring import assemble_score, score_address_cluster, score_license_row, score_network

async def recompute_all_scores(limit: int = 5000):
    """Nightly recompute snapshots for most recently updated licenses and addresses (MVP)."""
    pool = await get_pool()
    async with pool.acquire() as con:
        lic_rows = await con.fetch(
            """SELECT * FROM dbpr_licenses ORDER BY updated_at DESC NULLS LAST LIMIT $1""", limit
        )
        for lic in lic_rows:
            # Use existing score endpoint logic by reusing functions; keep it light.
            A, components, reasons, inputs = score_license_row(dict(lic))

            std_addr = None
            entity_count = 0
            license_count = 0
            if lic["main_address_id"]:
                addr = await con.fetchrow("SELECT std_address FROM addresses WHERE address_id=$1", lic["main_address_id"])
                std_addr = (addr["std_address"] if addr else None)
                entity_count = await con.fetchval(
                    """SELECT count(*) FROM sunbiz_entities
                        WHERE principal_address_id=$1 OR mailing_address_id=$1 OR registered_agent_address_id=$1""", lic["main_address_id"]
                ) or 0
                license_count = await con.fetchval(
                    """SELECT count(*) FROM dbpr_licenses
                        WHERE main_address_id=$1 OR mailing_address_id=$1 OR location_address_id=$1""", lic["main_address_id"]
                ) or 0
            B, breasons, binputs = score_address_cluster(std_addr, int(entity_count), int(license_count))
            components["address_cluster"] = B
            reasons.extend(breasons)
            inputs.update({"address_cluster": binputs})

            # Network using best entity link
            ra_count=0; top_officer_count=0; shared_officer_count=0
            best_entity = await con.fetchrow(
                """SELECT e.entity_id, e.registered_agent_name_norm
                    FROM license_entity_links le
                    JOIN sunbiz_entities e ON e.entity_id=le.entity_id
                    WHERE le.license_id=$1
                    ORDER BY le.match_score DESC
                    LIMIT 1""", lic["license_id"]
            )
            if best_entity and best_entity["registered_agent_name_norm"]:
                ra_count = await con.fetchval(
                    """SELECT count(*) FROM sunbiz_entities WHERE registered_agent_name_norm=$1""", best_entity["registered_agent_name_norm"]
                ) or 0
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
            C, creasons, cinputs = score_network(int(ra_count), int(top_officer_count), int(shared_officer_count))
            components["network_concentration"] = C
            reasons.extend(creasons)
            inputs.update({"network": cinputs})

            payload = assemble_score("license", str(lic["license_id"]), components, reasons, inputs)
            await con.execute(
                """INSERT INTO score_snapshots(subject_type, subject_id, score_total, score_components, reasons, inputs_hash, algo_version)
                     VALUES ('license', $1, $2, $3::jsonb, $4::jsonb, $5, $6)""",
                lic["license_id"], payload["score_total"], payload["components"], payload["reasons"], payload["inputs_hash"], payload["algo_version"]
            )

        addr_rows = await con.fetch(
            """SELECT * FROM addresses ORDER BY updated_at DESC NULLS LAST LIMIT $1""", limit
        )
        for addr in addr_rows:
            entity_count = await con.fetchval(
                """SELECT count(*) FROM sunbiz_entities
                    WHERE principal_address_id=$1 OR mailing_address_id=$1 OR registered_agent_address_id=$1""", addr["address_id"]
            ) or 0
            license_count = await con.fetchval(
                """SELECT count(*) FROM dbpr_licenses
                    WHERE main_address_id=$1 OR mailing_address_id=$1 OR location_address_id=$1""", addr["address_id"]
            ) or 0
            B, reasons, inputs = score_address_cluster(addr.get("std_address"), int(entity_count), int(license_count))
            components = {"license_health": 0, "address_cluster": B, "network_concentration": 0, "permit_outliers": 0}
            payload = assemble_score("address", str(addr["address_id"]), components, reasons, {"address_cluster": inputs})
            await con.execute(
                """INSERT INTO score_snapshots(subject_type, subject_id, score_total, score_components, reasons, inputs_hash, algo_version)
                     VALUES ('address', $1, $2, $3::jsonb, $4::jsonb, $5, $6)""",
                addr["address_id"], payload["score_total"], payload["components"], payload["reasons"], payload["inputs_hash"], payload["algo_version"]
            )
    return {"ok": True}
