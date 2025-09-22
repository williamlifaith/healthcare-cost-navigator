# app/main.py
from fastapi import FastAPI
from app.routers import providers, ask

app = FastAPI(title="Healthcare Cost Navigator", version="0.1.0")

@app.get("/")
def root():
    return {"ok": True, "service": "Healthcare Cost Navigator"}

app.include_router(providers.router, prefix="/providers", tags=["providers"])
app.include_router(ask.router, prefix="/ask", tags=["ask"])