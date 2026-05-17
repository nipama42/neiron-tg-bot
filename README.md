# neiron-tg-bot — Telegram Bot

Python-бот для платформы Neiron на базе `aiogram 3`. Обрабатывает команды пользователей, выполняет bot-login flow (авторизацию через бот для браузерных сессий) и работает с той же PostgreSQL-базой, что и `neiron-be`.

---

## Содержание

- [Функциональность](#функциональность)
- [Технологический стек](#технологический-стек)
- [Быстрый старт (разработка)](#быстрый-старт-разработка)
- [Переменные окружения](#переменные-окружения)
- [Команды бота](#команды-бота)
- [Bot-Login Flow](#bot-login-flow)
- [Структура проекта](#структура-проекта)
- [Docker](#docker)

---

## Функциональность

- **Onboarding**: при первом `/start` создаёт пользователя в БД, начисляет приветственные монеты, отправляет видео и кнопку для открытия Web App.
- **Bot-Login Flow**: позволяет войти в Web App через браузер (без Telegram), авторизуя пользователя через бот с одноразовым токеном.
- **Реферальная система**: команда `/ref` генерирует персональную реферальную ссылку.
- **Информация**: команда `/info` — ссылки на документы и поддержку.
- **Партнёрская интеграция**: при переходе по deep link `?start=<partner_slug>_<ref>` автоматически привязывает пользователя к партнёру.

---

## Технологический стек

| Слой | Технология |
|------|-----------|
| Язык | Python 3.12 |
| Telegram-фреймворк | aiogram 3 (async, FSM, Router) |
| База данных | PostgreSQL через `asyncpg` (connection pool) |
| JWT | PyJWT |
| Конфигурация | pydantic-settings + python-dotenv |
| Контейнеризация | Docker |

---

## Быстрый старт (разработка)

### Требования

- Python 3.12+
- PostgreSQL 15+ (та же база, что у `neiron-be`)
- pip / venv

### Установка

```bash
git clone https://github.com/your-org/neiron-tg-bot.git
cd neiron-tg-bot

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# Заполните BOT_TOKEN, DATABASE_URL, JWT_SECRET
```

### Запуск

```bash
python main.py
```

Бот запустится в режиме long polling. Логи выводятся в stdout.

---

## Переменные окружения

| Переменная | Обязательная | Описание |
|-----------|:---:|---------|
| `BOT_TOKEN` | ✓ | Telegram Bot Token от BotFather |
| `DATABASE_URL` | ✓ | Строка подключения PostgreSQL. Формат: `postgresql://user:pass@host:5432/db` |
| `PG_POOL_MAX` | — | Макс. кол-во соединений в пуле (по умолчанию `5`) |
| `JWT_SECRET` | ✓ | Секрет для подписи JWT. **Должен совпадать** с `JWT_SECRET` в `neiron-be` |
| `WEB_APP_URL` | ✓ | URL фронтенда (напр. `https://neiron.space`) |
| `BOT_START_VIDEO_PATH` | — | Путь к mp4-файлу внутри контейнера для welcome-видео |
| `BOT_START_VIDEO_URL` | — | HTTPS-ссылка на видео (фолбэк, если файл не найден) |
| `INITIAL_COINS` | — | Кол-во монет при регистрации (по умолчанию `20`) |
| `TELEGRAPH_TERMS_URL` | — | URL пользовательского соглашения (Telegra.ph) |
| `TELEGRAPH_PRIVACY_URL` | — | URL политики конфиденциальности (Telegra.ph) |

---

## Команды бота

| Команда | Описание |
|---------|---------|
| `/start` | Онбординг нового пользователя или повторное приветствие. Поддерживает deep links: `/start <token>` (bot-login) и `/start <partner>_<ref>` (реферал) |
| `/ref` | Показывает персональную реферальную ссылку |
| `/info` | Ссылки на поддержку, пользовательское соглашение и политику конфиденциальности |

---

## Bot-Login Flow

Этот механизм позволяет пользователю войти в Web App через обычный браузер (не внутри Telegram), используя бот как верификатор личности.

```
Браузер                   neiron-be              neiron-tg-bot           PostgreSQL
   │                          │                        │                      │
   │ GET /auth/telegram/       │                        │                      │
   │     bot-login-url         │                        │                      │
   │ ─────────────────────────►│                        │                      │
   │                          │ INSERT bot_login_sessions                      │
   │                          │ (token, status=pending) ├─────────────────────►│
   │ ◄─────────────────────── │                        │                      │
   │ { url: "t.me/Bot?start=TOKEN" }                   │                      │
   │                          │                        │                      │
   │ [Polling /bot-login-poll] │                        │                      │
   │ ─────────────────────────►│ SELECT status …        │                      │
   │                          │ ◄───────────────────────────────────────────  │
   │ (status=pending, ждём…)  │                        │                      │
   │                          │                        │                      │
   │         Пользователь открывает бот                 │                      │
   │                          │          /start TOKEN  │                      │
   │                          │ ◄──────────────────────│                      │
   │                          │                        │ find_or_create user  │
   │                          │                        ├─────────────────────►│
   │                          │                        │ sign JWT tokens      │
   │                          │                        │ UPDATE sessions      │
   │                          │                        │ (status=ok, tokens)  │
   │                          │                        ├─────────────────────►│
   │                          │                        │                      │
   │ [Polling возвращает ответ]│                        │                      │
   │ ◄─────────────────────── │ SELECT (status=ok)     │                      │
   │ { token, refreshToken }  │ ◄───────────────────────────────────────────  │
```

**Безопасность**:
- Токен сессии — криптографически случайный UUID (генерируется `neiron-be`)
- TTL сессии — 5 минут (поле `expires_at`)
- Завершение сессии атомарно (`UPDATE … WHERE token=? AND status='pending'`)
- Использованные и просроченные сессии удаляются при следующем запросе polling

---

## Структура проекта

```
neiron-tg-bot/
├── main.py               # Точка входа: создание Bot/Dispatcher, регистрация хендлеров
├── requirements.txt
├── bot/
│   ├── config.py         # Настройки через pydantic-settings
│   ├── db.py             # asyncpg connection pool
│   ├── jwt_utils.py      # Подпись JWT (sign_tokens)
│   ├── sessions.py       # Bot-login flow: работа с bot_login_sessions
│   ├── user_service.py   # Поиск/создание/синхронизация пользователей в PostgreSQL
│   └── handlers/
│       ├── start.py      # /start — онбординг, bot-login, deep links
│       ├── ref.py        # /ref — реферальная ссылка
│       └── info.py       # /info — документы, поддержка
├── Dockerfile
├── docker-compose.yml    # Standalone запуск (только бот + внешняя БД)
└── .env.example
```

---

## Docker

### Standalone запуск (только бот)

```bash
# Убедитесь, что .env заполнен и DATABASE_URL указывает на доступную БД
docker compose up --build
```

### В составе полного стека

Используйте `general-deploy/docker-compose.yml`. Сервис `neiron-tg-bot` стартует после успешного health-check `neiron-be`.

### Передача видео в контейнер

Если вы хотите отправлять welcome-видео из файла (а не по URL), примонтируйте директорию:

```yaml
# В docker-compose.yml добавьте в сервис neiron-tg-bot:
volumes:
  - /your/videos:/app/dist
environment:
  BOT_START_VIDEO_PATH: /app/dist/welcome.mp4
```
