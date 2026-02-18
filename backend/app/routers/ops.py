from __future__ import annotations
from fastapi import APIRouter, Query
from celery.result import AsyncResult

from app.core.auth import require_admin
from app.core.db import get_pool
from app.worker.celery_app import celery_app
from app.worker.tasks import refresh_mdc_permits, refresh_miami_permits, run_linking, recompute_scores

router = APIRouter()

# ---------- Jobs / Task runs ----------
@router.get("/jobs/recent", dependencies=[require_admin])
async def recent_jobs(limit: int = Query(50, ge=1, le=200)):
    pool = await get_pool()
    async with pool.acquire() as con:
        rows = await con.fetch(
            """SELECT job_run_id, job_type, task_id, requested_by, status,
                      started_at, finished_at, meta, created_at
               FROM job_runs
               ORDER BY created_at DESC
               LIMIT $1""", limit
        )
    return [dict(r) for r in rows]

@router.get("/jobs/{task_id}", dependencies=[require_admin])
async def job_status(task_id: str):
    res = AsyncResult(task_id, app=celery_app)
    return {"task_id": task_id, "state": res.state, "result": res.result if res.successful() else None}

async def _create_job_run(job_type: str, requested_by: str | None):
    pool = await get_pool()
    async with pool.acquire() as con:
        row = await con.fetchrow(
            """INSERT INTO job_runs(job_type, requested_by, status)
                 VALUES ($1, $2, 'queued')
                 RETURNING job_run_id""",
            job_type, requested_by
        )
        return row["job_run_id"]

async def _attach_task(job_run_id, task_id: str):
    pool = await get_pool()
    async with pool.acquire() as con:
        await con.execute(
            """UPDATE job_runs SET task_id=$2 WHERE job_run_id=$1""",
            job_run_id, task_id
        )

@router.post("/jobs/mdc/refresh", dependencies=[require_admin])
async def enqueue_refresh_mdc(requested_by: str | None = None):
    job_run_id = await _create_job_run("refresh_mdc", requested_by)
    r = refresh_mdc_permits.delay()
    await _attach_task(job_run_id, r.id)
    return {"job_run_id": str(job_run_id), "task_id": r.id}

@router.post("/jobs/miami/refresh", dependencies=[require_admin])
async def enqueue_refresh_miami(requested_by: str | None = None):
    job_run_id = await _create_job_run("refresh_miami", requested_by)
    r = refresh_miami_permits.delay()
    await _attach_task(job_run_id, r.id)
    return {"job_run_id": str(job_run_id), "task_id": r.id}

@router.post("/jobs/linking/run", dependencies=[require_admin])
async def enqueue_linking(requested_by: str | None = None):
    job_run_id = await _create_job_run("run_linking", requested_by)
    r = run_linking.delay()
    await _attach_task(job_run_id, r.id)
    return {"job_run_id": str(job_run_id), "task_id": r.id}

@router.post("/jobs/scores/recompute", dependencies=[require_admin])
async def enqueue_scores(requested_by: str | None = None):
    job_run_id = await _create_job_run("recompute_scores", requested_by)
    r = recompute_scores.delay()
    await _attach_task(job_run_id, r.id)
    return {"job_run_id": str(job_run_id), "task_id": r.id}

# ---------- Review queues ----------
@router.get("/review/license-entity", dependencies=[require_admin])
async def pending_license_entity(limit: int = Query(50, ge=1, le=200), status: str = "pending"):
    pool = await get_pool()
    async with pool.acquire() as con:
        rows = await con.fetch(
            """SELECT le.link_id, le.status, le.match_method, le.match_score, le.created_at,
                      l.license_number, l.licensee_name_raw, l.status AS license_status,
                      e.sunbiz_doc_number, e.entity_name_raw, e.status AS entity_status
               FROM license_entity_links le
               JOIN dbpr_licenses l ON l.license_id=le.license_id
               JOIN sunbiz_entities e ON e.entity_id=le.entity_id
               WHERE le.status=$1::link_status
               ORDER BY le.match_score DESC, le.created_at DESC
               LIMIT $2""", status, limit
        )
    return [dict(r) for r in rows]

@router.post("/review/license-entity/{link_id}", dependencies=[require_admin])
async def review_license_entity(link_id: str, action: str = Query(..., pattern="^(approved|rejected)$"), reviewer: str | None = None, note: str | None = None):
    pool = await get_pool()
    async with pool.acquire() as con:
        await con.execute(
            """UPDATE license_entity_links
                 SET status=$2::link_status,
                     reviewed_by=$3,
                     reviewed_at=now(),
                     review_note=$4
                 WHERE link_id=$1""", link_id, action, reviewer, note
        )
    return {"ok": True}

@router.get("/review/permit-license", dependencies=[require_admin])
async def pending_permit_license(limit: int = Query(50, ge=1, le=200), status: str = "pending"):
    pool = await get_pool()
    async with pool.acquire() as con:
        rows = await con.fetch(
            """SELECT pl.link_id, pl.status, pl.match_method, pl.match_score, pl.created_at, pl.source,
                      pl.permit_id, l.license_number, l.licensee_name_raw
               FROM contractor_permit_links pl
               JOIN dbpr_licenses l ON l.license_id=pl.license_id
               WHERE pl.status=$1::link_status
               ORDER BY pl.match_score DESC, pl.created_at DESC
               LIMIT $2""", status, limit
        )
    return [dict(r) for r in rows]

@router.post("/review/permit-license/{link_id}", dependencies=[require_admin])
async def review_permit_license(link_id: str, action: str = Query(..., pattern="^(approved|rejected)$"), reviewer: str | None = None, note: str | None = None):
    pool = await get_pool()
    async with pool.acquire() as con:
        await con.execute(
            """UPDATE contractor_permit_links
                 SET status=$2::link_status,
                     reviewed_by=$3,
                     reviewed_at=now(),
                     review_note=$4
                 WHERE link_id=$1""", link_id, action, reviewer, note
        )
    return {"ok": True}
