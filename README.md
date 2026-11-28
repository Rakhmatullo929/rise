# Rise

Интернет-магазин мужской одежды Rise (Бухара): сайт, приложение для iOS и Android, общий API и примерочная по фото.

Документы: [архитектура](docs/ARCHITECTURE.md) · [ТЗ](docs/TZ.md) · [дизайн](docs/DESIGN.md) · [памятка фотографу](docs/PHOTO-GUIDE.md) · [макеты](https://claude.ai/artifact/MTDT4JGriTdWJrPvkGHrvM)

## Что где лежит

```
backend/          Django + DRF: API /api/v1, админка /admin/, задачи Celery
web/              Next.js: сайт на трёх языках (/ru, /uz, /en)
mobile/           React Native CLI: приложение iOS и Android
packages/
  api-client/     типизированный клиент API, генерируется из схемы бэкенда
  shared/         общие функции: языки, цены, телефоны
  tokens/         дизайн-токены: цвета, скругления, стекло
infra/            Dockerfile, Caddy, compose для сервера, скрипт выкладки
tools/            бейк-офф примерочной
compose.yaml      локальный запуск всего стека
```

`web` и `packages/*` — рабочие пространства npm с общими `node_modules` в корне. `mobile` ставится отдельно и подключает пакеты ссылками `file:../packages/*`: инструменты React Native ожидают свои зависимости внутри проекта.

## Что нужно на машине

- Docker
- Node.js 26 и npm
- [uv](https://docs.astral.sh/uv/) — Python-зависимости бэкенда
- для iOS: Xcode 26 и CocoaPods
- для Android: JDK 17 и Android SDK

## Запуск одной командой

```bash
docker compose up --build
```

- сайт — http://localhost:3000
- API — http://localhost:8000/api/v1/health, документация — http://localhost:8000/api/v1/docs
- админка — http://localhost:8000/admin/

Администратор для админки:

```bash
docker compose exec backend python manage.py createsuperuser
```

Демо-каталог: 14 товаров на синтетических фото, категории, размеры, баннер, подборка и текстовые страницы.

```bash
docker compose exec backend python manage.py seed_demo
```

Остановить: `docker compose down`. Данные базы сохраняются в томе `db-data`.

После изменения зависимостей бэкенда пересоздайте контейнеры вместе с окружением Python:

```bash
docker compose up -d --build -V
```

## Разработка без Docker для кода

Быстрее для ежедневной работы: в Docker только база и Redis, код — на машине.

```bash
npm run setup
```

```bash
npm run dev:services
```

```bash
npm run dev:backend
```

```bash
npm run dev:web
```

Бэкенд берёт настройки по умолчанию из `backend/config/settings/dev.py`, файл `.env` не нужен.

### Приложение

```bash
cd mobile/ios && pod install
```

```bash
cd mobile && npm start
```

```bash
cd mobile && npm run ios
```

```bash
cd mobile && npm run android
```

В разработке приложение ходит в API по адресу `localhost:8000` (симулятор iOS) или `10.0.2.2:8000` (эмулятор Android) — `mobile/src/config.ts`.

## Каталог в админке

- **Товар**: заполните основное и цену, добавьте цвета и сохраните. Кнопка «Создать варианты» внизу страницы создаёт все сочетания цвет × размер — останется заполнить остатки. Фото привязываются к цвету.
- **Размерный ряд** берётся из товара, иначе из его категории, иначе из родительской категории.
- **Импорт**: «Товары» → «Импорт из CSV или Excel». Одна строка — один вариант. Если в файле хоть одна ошибка, ничего не загружается, а страница показывает номера строк и причины. Колонки описаны на странице импорта и в `backend/apps/catalog/importer.py`.
- **Обновление сайта**: после сохранения Django сообщает сайту, какие страницы обновить, и новые цены и остатки видны сразу. Если сигнал не дошёл, сайт обновится сам не позже чем через минуту.

## Вход, SMS и корзина

- **Регистрация**: телефон → код из SMS → пароль. Дальше вход по телефону и паролю, без SMS. Забытый пароль восстанавливается кодом из SMS.
- **SMS в разработке** не отправляются: код пишется в лог бэкенда (`docker compose logs backend | grep "SMS на"`).
- **Сессия сайта** хранится в httpOnly-cookie: JavaScript страницы токенов не видит. Приложение получает токены в теле ответа и передаёт их в заголовке `Authorization: Bearer`.
- **Гость** собирает корзину и избранное по токену гостя (cookie `rise_guest` на сайте, заголовок `X-Guest-Token` в приложении). При входе всё переходит в аккаунт.

Переменные для сервера — в `infra/.env` (в `infra/compose.prod.yaml` у них есть значения по умолчанию):

| Переменная | Что это |
| --- | --- |
| `SMS_PROVIDER` | `console` — коды в лог, `eskiz` — настоящие SMS |
| `ESKIZ_EMAIL`, `ESKIZ_PASSWORD` | Вход в кабинет Eskiz |
| `ESKIZ_SENDER` | Имя отправителя; по умолчанию `4546` — тестовое имя Eskiz |
| `GOOGLE_CLIENT_IDS` | Client ID из Google Cloud через запятую: сначала для сайта, затем для iOS и Android |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_NAME` | Бот для входа через Telegram; домен сайта привязывается к боту командой `/setdomain` в @BotFather |

Пока Google или Telegram не настроены, их кнопки не показываются. Тексты SMS нужно заранее согласовать в кабинете Eskiz — тексты лежат в `backend/apps/users/codes.py`.

## Как менять API

1. Меняете модели, сериализаторы или представления в `backend/`.
2. Обновляете схему и типы клиента:

   ```bash
   npm run api
   ```

3. Проверяете сайт и приложение:

   ```bash
   npm run typecheck
   ```

Если поле переименовано или удалено, `typecheck` покажет каждое место на сайте и в приложении, где оно используется. CI падает, если схема или типы не обновлены после изменения бэкенда.

Соглашения API: адреса без косой черты в конце (`/api/v1/health`), язык ответа — заголовок `Accept-Language`, ошибки — `{"error": {"code", "message", "fields"}}`.

## Дизайн-токены

Цвета и размеры правятся в `packages/tokens/src/index.ts`. Сайт получает их как тему Tailwind CSS — после правки:

```bash
npm run tokens
```

Приложение импортирует токены напрямую.

## Проверки

```bash
cd backend && uv run pytest && uv run ruff check .
```

```bash
npm run typecheck && npm run lint && npm test
```

Те же проверки, сборка сайта, бандлы и нативные сборки приложения запускаются в GitHub Actions — `.github/workflows/ci.yml`.

## Выкладка на сервер

Сервер — Contabo Cloud VPS с Docker. Один раз:

1. Создать пользователя `deploy` с доступом к Docker и SSH-ключом.
2. Склонировать репозиторий в `/srv/rise`.
3. Скопировать `infra/.env.example` в `infra/.env` и заполнить секреты.
4. Направить домен на сервер. Если перед сервером Cloudflare с прокси, Caddy не сможет сам получить сертификат по HTTP: на время первого запуска отключите прокси (серое облако) или поставьте сертификат Cloudflare Origin.

Выкладка — на сервере:

```bash
./infra/deploy.sh
```

Скрипт собирает образы, применяет миграции, перезапускает сервисы и проверяет `/api/v1/health`.

Автовыкладка из `main`: в настройках репозитория на GitHub задать переменную `STAGING_HOST` и секрет `STAGING_SSH_KEY` в окружении `staging`.
