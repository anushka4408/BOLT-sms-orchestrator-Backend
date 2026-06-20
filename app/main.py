from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import engine, Base
from app.routers.templates import router as templates_router
import app.models

from app.routers.auth_router import router as auth_router
from app.routers.triggers import router as triggers_router
from app.routers.monitoring import router as monitoring_router

app = FastAPI(title="SMS Orchestrator API")

# ✅ CORS CONFIG
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)

# Register routers
app.include_router(auth_router)
app.include_router(triggers_router)
app.include_router(monitoring_router)
app.include_router(templates_router)

@app.get("/health")
def health():
    return {"status": "ok"}