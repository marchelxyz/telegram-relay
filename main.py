import os
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, Header, HTTPException, Request, Response
from pydantic import BaseModel

app = FastAPI()

TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
RELAY_SECRET = os.environ["RELAY_SECRET"]
MAIN_TELEGRAM_WEBHOOK_URL = (
    os.getenv("MAIN_TELEGRAM_WEBHOOK_URL")
    or os.getenv("APP_TELEGRAM_WEBHOOK_URL")
    or ""
).strip()
TELEGRAM_WEBHOOK_SECRET = (os.getenv("TELEGRAM_WEBHOOK_SECRET") or "").strip()

TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"


class SendMessageRequest(BaseModel):
    chat_id: int | str
    text: str
    parse_mode: str | None = "HTML"
    reply_markup: dict | None = None
    message_thread_id: int | None = None


class AnswerCallbackQueryRequest(BaseModel):
    callback_query_id: str
    text: str | None = None
    show_alert: bool | None = None


class GetFileRequest(BaseModel):
    file_id: str


class DownloadFileRequest(BaseModel):
    file_path: str


class FetchUrlRequest(BaseModel):
    url: str


def require_secret(x_relay_secret: str | None) -> None:
    if x_relay_secret != RELAY_SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")


def telegram_error_response(response: httpx.Response) -> HTTPException:
    try:
        body = response.json()
    except Exception:
        body = {"ok": False, "description": response.text}
    status_code = response.status_code if response.status_code >= 400 else 502
    return HTTPException(status_code=status_code, detail=body)


async def post_telegram_method(method: str, data: dict) -> dict:
    timeout = httpx.Timeout(30.0, connect=20.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(f"{TELEGRAM_API}/{method}", json=data)

    try:
        body = response.json()
    except Exception:
        body = {"ok": False, "description": response.text}

    if response.status_code >= 400 or not body.get("ok"):
        status_code = response.status_code if response.status_code >= 400 else 502
        raise HTTPException(status_code=status_code, detail=body)

    return body


def validate_telegram_file_path(file_path: str) -> None:
    parsed = urlparse(file_path)
    if parsed.scheme or parsed.netloc or file_path.startswith("/"):
        raise HTTPException(status_code=400, detail="Invalid Telegram file path")


def validate_telegram_photo_url(url: str) -> None:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in {"t.me", "telegram.org"}:
        raise HTTPException(status_code=400, detail="Only Telegram photo URLs are allowed")


@app.get("/health")
async def health():
    return {
        "ok": True,
        "inbound_webhook_configured": bool(MAIN_TELEGRAM_WEBHOOK_URL),
    }


async def forward_telegram_update(update: dict) -> dict:
    if not MAIN_TELEGRAM_WEBHOOK_URL:
        raise HTTPException(
            status_code=503,
            detail="MAIN_TELEGRAM_WEBHOOK_URL is not configured",
        )

    timeout = httpx.Timeout(30.0, connect=20.0, read=25.0)
    headers = {
        "X-Forwarded-By": "telegram-relay",
        "X-Relay-Secret": RELAY_SECRET,
    }
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            MAIN_TELEGRAM_WEBHOOK_URL,
            json=update,
            headers=headers,
        )

    if response.status_code >= 400:
        raise HTTPException(
            status_code=502,
            detail={
                "message": "Main Telegram webhook rejected update",
                "status_code": response.status_code,
                "body": response.text[:1000],
            },
        )

    try:
        return response.json()
    except Exception:
        return {"ok": True, "body": response.text[:1000]}


@app.post("/telegram/webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
):
    if TELEGRAM_WEBHOOK_SECRET and x_telegram_bot_api_secret_token != TELEGRAM_WEBHOOK_SECRET:
        raise HTTPException(status_code=401, detail="Invalid Telegram webhook secret")

    try:
        update = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON body") from exc

    forwarded = await forward_telegram_update(update)
    return {"ok": True, "forwarded": forwarded}


@app.post("/send-message")
async def send_message(
    payload: SendMessageRequest,
    x_relay_secret: str | None = Header(default=None),
):
    require_secret(x_relay_secret)
    return await post_telegram_method("sendMessage", payload.model_dump(exclude_none=True))


@app.post("/answer-callback-query")
async def answer_callback_query(
    payload: AnswerCallbackQueryRequest,
    x_relay_secret: str | None = Header(default=None),
):
    require_secret(x_relay_secret)
    return await post_telegram_method("answerCallbackQuery", payload.model_dump(exclude_none=True))


@app.post("/get-file")
async def get_file(
    payload: GetFileRequest,
    x_relay_secret: str | None = Header(default=None),
):
    require_secret(x_relay_secret)
    return await post_telegram_method("getFile", payload.model_dump(exclude_none=True))


@app.post("/download-file")
async def download_file(
    payload: DownloadFileRequest,
    x_relay_secret: str | None = Header(default=None),
):
    require_secret(x_relay_secret)
    validate_telegram_file_path(payload.file_path)

    timeout = httpx.Timeout(60.0, connect=20.0, read=45.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        response = await client.get(f"https://api.telegram.org/file/bot{TELEGRAM_BOT_TOKEN}/{payload.file_path}")

    if response.status_code >= 400:
        raise telegram_error_response(response)

    media_type = response.headers.get("content-type") or "application/octet-stream"
    return Response(content=response.content, media_type=media_type)


@app.post("/fetch-url")
async def fetch_url(
    payload: FetchUrlRequest,
    x_relay_secret: str | None = Header(default=None),
):
    require_secret(x_relay_secret)
    validate_telegram_photo_url(payload.url)

    timeout = httpx.Timeout(30.0, connect=20.0, read=30.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        response = await client.get(payload.url)

    if response.status_code >= 400:
        raise telegram_error_response(response)

    media_type = response.headers.get("content-type") or "application/octet-stream"
    return Response(content=response.content, media_type=media_type)
