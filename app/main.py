from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import hotspots, metrics, report, feedback, simulation

app = FastAPI(
    title="NormShield Seoul API",
    description="도시 규범 붕괴 조기감지 및 행동 전파 차단 플랫폼",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "http://127.0.0.1:3000", "http://127.0.0.1:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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
    }
