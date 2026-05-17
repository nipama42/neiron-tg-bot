# neiron-tg-bot

Telegram-бот для платформы **NEIRON** — написан на Python с использованием [aiogram 3](https://docs.aiogram.dev/).

## Функциональность

| Команда | Описание |
|---------|----------|
| `/start` | Приветствие с видео + кнопка открыть Mini App |
| `/start login_<token>` | Bot-login flow: авторизация через Telegram для веб-сайта |
| `/start <CODE8>` | Deep link: регистрация с партнёрским/реферальным кодом |
| `/ref` | Генерация персональной реферальной ссылки |
| `/info` | Ссылки на поддержку и документы (Telegraph) |

## Быстрый старт

```bash
cp .env.example .env
# отредактируйте .env — заполните BOT_TOKEN, DATABASE_URL, JWT_SECRET

# Локально
pip install -r requirements.txt
python main.py

# Docker
docker compose up --build
```

## Структура

```
neiron-tg-bot/
├── bot/
│   ├── config.py          # Конфигурация из .env
│   ├── db.py              # asyncpg-пул
│   ├── jwt_utils.py       # Генерация JWT
│   ├── sessions.py        # In-memory сессии bot-login (5 мин TTL)
│   ├── user_service.py    # Операции с БД (users, partners, site_events)
│   └── handlers/
│       ├── start.py       # /start
│       ├── ref.py         # /ref
│       └── info.py        # /info
├── main.py                # Точка входа
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```

## Переменные окружения

| Переменная | Обязательная | Описание |
|---|---|---|
| `BOT_TOKEN` | ✅ | Токен бота от @BotFather |
| `DATABASE_URL` | ✅ | PostgreSQL DSN (`postgresql://user:pass@host:5432/db`) |
| `JWT_SECRET` | ✅ | Должен совпадать с `JWT_SECRET` в neiron-be |
| `WEB_APP_URL` | — | URL Mini App (`https://...`), нужен для кнопки |
| `BOT_START_VIDEO_PATH` | — | Путь к mp4-файлу внутри контейнера |
| `BOT_START_VIDEO_URL` | — | HTTPS-ссылка на видео (фолбэк) |
| `INITIAL_COINS` | — | Начальный баланс монет (по умолчанию `20`) |
| `PG_POOL_MAX` | — | Макс. соединений в пуле asyncpg (по умолчанию `5`) |

## Bot-login и neiron-be

Bot-login сессии хранятся **in-memory** — подходит для одного инстанса.  
Для горизонтального масштабирования замените `bot/sessions.py` на Redis-реализацию.

JWT-токены подписываются тем же секретом что и neiron-be, поэтому после авторизации через бота пользователь сразу может работать с API без повторного входа.
