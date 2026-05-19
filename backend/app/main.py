from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import auth, contacts, calendar

app = FastAPI(title="EAS PoC API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(contacts.router)
app.include_router(calendar.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
