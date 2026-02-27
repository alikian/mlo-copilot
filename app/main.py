from fastapi import FastAPI
from app.core.config import settings
from app.routers.cases import router as cases_router

app = FastAPI(title=settings.app_name)

app.include_router(cases_router)

@app.get("/health")
def health():
    return {"ok": True, "service": settings.app_name}