import os
import httpx
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

app = FastAPI()

TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
RELAY_SECRET = os.environ["RELAY_SECRET"]

TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"


class SendMessageRequest(BaseModel):
    chat_id: int | str
    text: str
    parse_mode: str | None = "HTML"
    reply_markup: dict | None = None
    message_thread_id: int | None = None


@app.get("/health")
async def health():
    return {"ok": True}


@app.post("/send-message")
async def send_message(
    payload: SendMessageRequest,
    x_relay_secret: str | None = Header(default=None),
):
    if x_relay_secret != RELAY_SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")

    data = payload.model_dump(exclude_none=True)

    timeout = httpx.Timeout(30.0, connect=20.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(f"{TELEGRAM_API}/sendMessage", json=data)

    try:
        body = response.json()
    except Exception:
        body = {"ok": False, "description": response.text}

    if response.status_code >= 400 or not body.get("ok"):
        raise HTTPException(status_code=response.status_code, detail=body)

    return body
