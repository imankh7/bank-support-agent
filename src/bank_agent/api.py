"""Web API for the Maple Ledger Bank assistant.

Run with `uv run bank-agent-api`, then open http://localhost:8000.
The server keeps nothing in memory: every request loads its chat from SQLite.
"""

import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

import uvicorn
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

from bank_agent import make_message, save_session_summary
from bank_agent.answer import answer
from bank_agent.database import (
    CUSTOMERS,
    get_last_summary,
    get_messages,
    get_session,
    save_message,
    setup,
    start_session,
)
from bank_agent.timing import log_latency

PAGE = Path(__file__).parent / "static" / "index.html"
NAMES = dict(CUSTOMERS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup()  # create the tables and test customers if they're missing
    yield


app = FastAPI(title="Maple Ledger Bank assistant", lifespan=lifespan)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


class NewSession(BaseModel):
    customer_id: int


class SessionOut(BaseModel):
    session_id: str
    customer_name: str


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class Source(BaseModel):
    title: str
    url: str


class MessageOut(BaseModel):
    reply: str
    sources: list[Source]
    route: str


class EndOut(BaseModel):
    summary: str | None


def check_key(key: str | None = Depends(api_key_header)) -> None:
    """Every Bedrock call costs money, so only callers with the key may chat."""
    expected = os.environ.get("BANK_API_KEY")
    if not expected:
        raise HTTPException(503, "BANK_API_KEY is not set on the server.")
    if not key or not secrets.compare_digest(key, expected):
        raise HTTPException(401, "Missing or wrong API key.")


def open_session(session_id: str) -> dict:
    session = get_session(session_id)
    if session is None:
        raise HTTPException(404, "No chat with that session ID.")
    if session["summary"] is not None:
        raise HTTPException(409, "This chat has ended. Start a new one.")
    return session


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.post("/sessions", dependencies=[Depends(check_key)])
def create_session(body: NewSession) -> SessionOut:
    if body.customer_id not in NAMES:
        raise HTTPException(404, "No test customer with that number.")
    session_id = str(uuid4())
    start_session(body.customer_id, session_id)
    return SessionOut(session_id=session_id, customer_name=NAMES[body.customer_id])


# `def`, not `async def`: boto3 calls block, and FastAPI runs plain `def`
# endpoints in a thread pool, so one slow Bedrock call doesn't stop the server.
@app.post("/sessions/{session_id}/messages", dependencies=[Depends(check_key)])
def send_message(session_id: str, body: MessageIn) -> MessageOut:
    session = open_session(session_id)
    customer_id = session["customer_id"]
    history = [make_message(m["role"], m["text"]) for m in get_messages(session_id)]
    question = body.text.strip()
    try:
        reply, sources, info = answer(
            history,
            question,
            customer_id,
            session_id,
            get_last_summary(customer_id),
            card_menu=False,
        )
    except (BotoCoreError, ClientError) as error:
        print(f"[API] Bedrock call failed: {error}")
        raise HTTPException(502, "The assistant isn't available right now. Please try again.")
    log_latency(info)
    save_message(session_id, "user", question)
    save_message(session_id, "assistant", reply)
    return MessageOut(
        reply=reply,
        sources=[Source(title=title, url=url) for url, title in sources.items()],
        route=info["route"],
    )


@app.post("/sessions/{session_id}/end", dependencies=[Depends(check_key)])
def end_session(session_id: str) -> EndOut:
    open_session(session_id)
    save_session_summary(session_id)
    return EndOut(summary=get_session(session_id)["summary"])


def main() -> None:
    uvicorn.run(
        "bank_agent.api:app",
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
    )
