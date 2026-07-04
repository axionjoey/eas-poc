import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import auth, contacts, calendar, mail, rules
from app.poller import rules_poller


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(rules_poller())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(title="EAS PoC API", version="0.1.0", lifespan=lifespan)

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
app.include_router(mail.router)
app.include_router(rules.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
