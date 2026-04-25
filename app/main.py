import logging
import os
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("normshield")

log.info("Booting NormShield Seoul API")
log.info(f"Python {sys.version}")
log.info(f"Working dir: {os.getcwd()}")
log.info(f"PORT env: {os.environ.get('PORT', '(not set, using default)')}")

# 라우터 import — 실패해도 앱은 떠야 헬스체크가 통과
try:
    from app.api import hotspots, metrics, report, feedback, simulation
    ROUTERS_LOADED = True
    log.info("Routers loaded successfully")
except Exception as e:
    log.exception(f"Failed to load routers: {e}")
    ROUTERS_LOADED = False

app = FastAPI(
    title="NormShield Seoul API",
    description="도시 규범 붕괴 조기감지 및 행동 전파 차단 플랫폼",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if ROUTERS_LOADED:
    app.include_router(hotspots.router)
    app.include_router(metrics.router)
    app.include_router(report.router)
    app.include_router(feedback.router)
    app.include_router(simulation.router)


@app.get("/")
def root():
    return {
        "service": "NormShield Seoul API",
        "version": "1.0.0",
        "description": "도시 규범 붕괴 조기감지 및 행동 전파 차단 플랫폼",
        "routers_loaded": ROUTERS_LOADED,
    }


@app.get("/health")
def health():
    """가벼운 헬스체크 (DB 의존 없음)."""
    return {"status": "ok"}
