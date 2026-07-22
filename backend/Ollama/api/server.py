from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routes import router


app = FastAPI(title="Riko Ollama Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8081",   # Eel UI
        "http://localhost:8081",
        "http://127.0.0.1:8001",   # FastAPI backend itself
        "http://localhost:8001",
        "http://127.0.0.1:5500",   # VS Code Live Server (dev)
        "http://localhost:5500",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(router)

