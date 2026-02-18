from __future__ import annotations
import asyncio
from celery import shared_task
from app.etl.arcgis_mdc_loader import main as mdc_main
from app.etl.arcgis_miami_loader import main as miami_main
from app.services.matching import run_license_entity_linking, run_permit_linking_all
from app.services.recompute import recompute_all_scores
from app.core.db import get_pool

async def _mark_task(task_id: str, state: str, meta: dict | None = None):
    pool = await get_pool()
    async with pool.acquire() as con:
        if state == "started":
            await con.execute("UPDATE job_runs SET status='running', started_at=now() WHERE task_id=$1", task_id)
        elif state == "finished":
            await con.execute("UPDATE job_runs SET status='succeeded', finished_at=now(), meta=meta || $2::jsonb WHERE task_id=$1", task_id, meta or {})
        elif state == "failed":
            await con.execute("UPDATE job_runs SET status='failed', finished_at=now(), meta=meta || $2::jsonb WHERE task_id=$1", task_id, meta or {})

@shared_task(name="app.worker.tasks.refresh_mdc_permits", bind=True)
def refresh_mdc_permits(self):
    asyncio.run(_mark_task(self.request.id, "started"))
    try:
        result = asyncio.run(mdc_main())
        asyncio.run(_mark_task(self.request.id, "finished", {"result": result}))
        return result
    except Exception as e:
        asyncio.run(_mark_task(self.request.id, "failed", {"error": str(e)}))
        raise

@shared_task(name="app.worker.tasks.refresh_miami_permits", bind=True)
def refresh_miami_permits(self):
    asyncio.run(_mark_task(self.request.id, "started"))
    try:
        result = asyncio.run(miami_main())
        asyncio.run(_mark_task(self.request.id, "finished", {"result": result}))
        return result
    except Exception as e:
        asyncio.run(_mark_task(self.request.id, "failed", {"error": str(e)}))
        raise

@shared_task(name="app.worker.tasks.run_linking", bind=True)
def run_linking(self):
    asyncio.run(_mark_task(self.request.id, "started"))
    try:
        asyncio.run(run_license_entity_linking())
        asyncio.run(run_permit_linking_all())
        result = {"ok": True}
        asyncio.run(_mark_task(self.request.id, "finished", {"result": result}))
        return result
    except Exception as e:
        asyncio.run(_mark_task(self.request.id, "failed", {"error": str(e)}))
        raise

@shared_task(name="app.worker.tasks.recompute_scores", bind=True)
def recompute_scores(self):
    asyncio.run(_mark_task(self.request.id, "started"))
    try:
        result = asyncio.run(recompute_all_scores())
        asyncio.run(_mark_task(self.request.id, "finished", {"result": result}))
        return result
    except Exception as e:
        asyncio.run(_mark_task(self.request.id, "failed", {"error": str(e)}))
        raise
