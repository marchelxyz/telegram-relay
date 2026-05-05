# telegram-relay

Небольшой FastAPI relay для Telegram Bot API. Нужен, когда основной сервер не
может стабильно обращаться к `api.telegram.org`.

## Endpoints

Все рабочие endpoints, кроме `/health`, требуют заголовок:

```txt
X-Relay-Secret: <RELAY_SECRET>
```

- `GET /health` — проверка, что сервис жив.
- `POST /telegram/webhook` — принимает входящие Telegram updates и пересылает их в основной backend.
- `POST /send-message` — проксирует `sendMessage`.
- `POST /answer-callback-query` — проксирует `answerCallbackQuery` для inline-кнопок.
- `POST /get-file` — проксирует `getFile`.
- `POST /download-file` — скачивает файл Telegram по `file_path`.
- `POST /fetch-url` — скачивает Telegram photo URL (`https://t.me/...`).

## Environment

```env
TELEGRAM_BOT_TOKEN=...
RELAY_SECRET=long-random-secret
MAIN_TELEGRAM_WEBHOOK_URL=https://your-main-backend.example/telegram/webhook
# Опционально, если setWebhook использует secret_token:
TELEGRAM_WEBHOOK_SECRET=long-random-webhook-secret
```

## Telegram webhook

Чтобы inline-кнопки из админ-беседы проходили через relay, Telegram webhook
нужно назначить на Railway:

```txt
https://your-telegram-relay.up.railway.app/telegram/webhook
```

Relay перешлёт update в `MAIN_TELEGRAM_WEBHOOK_URL`. Основной backend уже
ответит на `answerCallbackQuery` через исходящий relay, если у него настроены
`TELEGRAM_RELAY_URL` и `TELEGRAM_RELAY_SECRET`.
