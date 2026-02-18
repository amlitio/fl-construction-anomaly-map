from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import health, search, map, license, entity, address, permit, score, admin, ops

app = FastAPI(title="FL Construction Anomaly Map API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/health", tags=["health"])
app.include_router(search.router, prefix="/search", tags=["search"])
app.include_router(map.router, prefix="/map", tags=["map"])
app.include_router(license.router, prefix="/license", tags=["license"])
app.include_router(entity.router, prefix="/entity", tags=["entity"])
app.include_router(address.router, prefix="/address", tags=["address"])
app.include_router(permit.router, prefix="/permit", tags=["permit"])
app.include_router(score.router, prefix="/score", tags=["score"])
app.include_router(admin.router, prefix="/admin", tags=["admin"])
app.include_router(ops.router, prefix="/ops", tags=["ops"])
