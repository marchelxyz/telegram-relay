# telegram-relay

Небольшой FastAPI relay для Telegram Bot API. Нужен, когда основной сервер не
может стабильно обращаться к `api.telegram.org`.

## Endpoints

Все рабочие endpoints, кроме `/health`, требуют заголовок:

```txt
X-Relay-Secret: <RELAY_SECRET>
```

- `GET /health` — проверка, что сервис жив.
- `POST /send-message` — проксирует `sendMessage`.
- `POST /answer-callback-query` — проксирует `answerCallbackQuery` для inline-кнопок.
- `POST /get-file` — проксирует `getFile`.
- `POST /download-file` — скачивает файл Telegram по `file_path`.
- `POST /fetch-url` — скачивает Telegram photo URL (`https://t.me/...`).

## Environment

```env
TELEGRAM_BOT_TOKEN=...
RELAY_SECRET=long-random-secret
```
