from fastapi import APIRouter, Query, HTTPException
from app.core.db import get_pool
from app.models.schemas import GeoJSONFeatureCollection, GeoJSONFeature
from app.utils.geo import parse_bbox

router = APIRouter()

@router.get("/permits", response_model=GeoJSONFeatureCollection)
async def map_permits(
    source: str = Query("mdc"),
    bbox: str = Query(..., description="minLon,minLat,maxLon,maxLat"),
    limit: int = 500,
    permit_type: str | None = None,
    status: str | None = None,
):
    if source not in ("mdc","miami"):
        raise HTTPException(status_code=400, detail="source must be mdc or miami")
    minx, miny, maxx, maxy = parse_bbox(bbox)
    table = "permits_mdc" if source=="mdc" else "permits_miami"

    where = ["a.geom && ST_MakeEnvelope($1,$2,$3,$4,4326)::geometry"]
    params = [minx, miny, maxx, maxy]
    idx = 5
    if permit_type:
        where.append(f"p.permit_type = ${idx}"); params.append(permit_type); idx+=1
    if status:
        where.append(f"p.status = ${idx}"); params.append(status); idx+=1

    sql = f"""SELECT p.permit_id, p.permit_type, p.status, p.issued_date, p.job_value,
                      ST_AsGeoJSON(a.geom::geometry) AS geojson,
                      a.address_id::text AS address_id,
                      a.std_address
               FROM {table} p
               JOIN addresses a ON a.address_id = p.address_id
               WHERE {' AND '.join(where)}
               LIMIT {limit}"""

    pool = await get_pool()
    async with pool.acquire() as con:
        rows = await con.fetch(sql, *params)

    features=[]
    for r in rows:
        if not r["geojson"]:
            continue
        features.append(GeoJSONFeature(
            geometry=json.loads(r["geojson"]),
            properties={
                "permit_id": r["permit_id"],
                "permit_type": r["permit_type"],
                "status": r["status"],
                "issued_date": str(r["issued_date"]) if r["issued_date"] else None,
                "job_value": float(r["job_value"]) if r["job_value"] is not None else None,
                "address_id": r["address_id"],
                "std_address": r["std_address"],
                "source": source,
            }
        ))
    return GeoJSONFeatureCollection(features=features)

import json
from datetime import date, timedelta

@router.get("/hotspots")
async def hotspots(metric: str = Query("permit_volume"), time_window: str = "90d", source: str = "mdc"):
    # MVP hotspot: aggregate to a simple grid using ST_SnapToGrid and count.
    if metric not in ("permit_volume","entity_density"):
        raise HTTPException(status_code=400, detail="metric must be permit_volume or entity_density")
    if source not in ("mdc","miami"):
        raise HTTPException(status_code=400, detail="source must be mdc or miami")

    days = 90
    if time_window.endswith("d"):
        try:
            days = int(time_window[:-1])
        except:
            days = 90

    pool = await get_pool()
    async with pool.acquire() as con:
        if metric == "entity_density":
            rows = await con.fetch(
                """SELECT ST_AsGeoJSON(ST_Centroid(ST_SnapToGrid(geom::geometry, 0.01)) ) AS pt,
                          count(*) AS n
                   FROM addresses a
                   JOIN sunbiz_entities e
                     ON e.principal_address_id=a.address_id OR e.mailing_address_id=a.address_id OR e.registered_agent_address_id=a.address_id
                   WHERE a.geom IS NOT NULL
                   GROUP BY 1
                   ORDER BY n DESC
                   LIMIT 500"""
            )
        else:
            table = "permits_mdc" if source=="mdc" else "permits_miami"
            rows = await con.fetch(
                f"""SELECT ST_AsGeoJSON(ST_Centroid(ST_SnapToGrid(a.geom::geometry, 0.01))) AS pt,
                            count(*) AS n
                      FROM {table} p
                      JOIN addresses a ON a.address_id = p.address_id
                      WHERE p.issued_date >= (CURRENT_DATE - INTERVAL '{days} days')
                        AND a.geom IS NOT NULL
                      GROUP BY 1
                      ORDER BY n DESC
                      LIMIT 500"""
            )

    return {
        "metric": metric,
        "time_window": time_window,
        "source": source,
        "points": [{"geometry": json.loads(r["pt"]), "count": int(r["n"])} for r in rows if r["pt"]]
    }
