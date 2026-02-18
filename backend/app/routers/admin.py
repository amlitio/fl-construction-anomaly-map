from fastapi import APIRouter
from app.core.auth import require_admin
from app.worker.tasks import refresh_mdc_permits, refresh_miami_permits, run_linking, recompute_scores

router = APIRouter()

@router.post("/tasks/mdc/refresh", dependencies=[require_admin])
async def task_refresh_mdc():
    r = refresh_mdc_permits.delay()
    return {"task_id": r.id}

@router.post("/tasks/miami/refresh", dependencies=[require_admin])
async def task_refresh_miami():
    r = refresh_miami_permits.delay()
    return {"task_id": r.id}

@router.post("/tasks/linking/run", dependencies=[require_admin])
async def task_run_linking():
    r = run_linking.delay()
    return {"task_id": r.id}

@router.post("/tasks/scores/recompute", dependencies=[require_admin])
async def task_recompute_scores():
    r = recompute_scores.delay()
    return {"task_id": r.id}
