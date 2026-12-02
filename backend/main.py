from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

import models
from database import Base, SessionLocal, engine
from routes_account import router as account_router
from routes_auth import router as auth_router
from routes_chat import router as chat_router
from routes_documents import router as documents_router

Base.metadata.create_all(bind=engine)


def ensure_columns():
    """create_all never changes existing tables, so add new columns by hand."""
    columns = {c["name"] for c in inspect(engine).get_columns("users")}
    if "token_version" not in columns:
        with engine.begin() as conn:
            conn.execute(
                text("ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 0")
            )


ensure_columns()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Any document still "uploaded"/"processing" at startup lost its background job.
    db = SessionLocal()
    try:
        stuck = (
            db.query(models.Document)
            .filter(models.Document.status.in_(["uploaded", "processing"]))
            .all()
        )
        for d in stuck:
            d.status = "failed"
            d.stage = "Failed"
            d.error_message = "Processing was interrupted (the server restarted). Please upload the file again."
        db.commit()
    finally:
        db.close()
    yield


app = FastAPI(title="DocuChat API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(documents_router)
app.include_router(chat_router)
app.include_router(account_router)


@app.get("/")
def home():
    return {"message": "DocuChat API is running. See /docs for the API list."}


@app.get("/api/health")
def health():
    return {"status": "ok", "message": "DocuChat backend is running"}