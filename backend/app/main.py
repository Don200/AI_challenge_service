import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import init_db
from .routes.feedback import router as feedback_router
from .routes.history import router as history_router
from .routes.judge import router as judge_router
from .routes.rewrite import router as rewrite_router
from .routes.metrics import router as metrics_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


app = FastAPI(
    title="Pharmacist Assistant Judge",
    description="API orchestrating evaluation and improvement of pharmacist assistant hints.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    """Basic health endpoint for readiness checks."""
    return {"status": "ok"}


app.include_router(judge_router)
app.include_router(rewrite_router)
app.include_router(history_router)
app.include_router(feedback_router)
app.include_router(metrics_router)


@app.on_event("startup")
def on_startup() -> None:
    init_db()
