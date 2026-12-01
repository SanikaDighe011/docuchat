from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import models  # noqa: F401  (importing it registers the tables)
from database import Base, engine
from routes_auth import router as auth_router

# Create the tables if they don't exist yet
Base.metadata.create_all(bind=engine)

app = FastAPI(title="DocuChat API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)


@app.get("/")
def home():
    return {"message": "DocuChat API is running. See /docs for the API list."}


@app.get("/api/health")
def health():
    return {"status": "ok", "message": "DocuChat backend is running"}