# Personal Finance API

Асинхронное приложение для учёта личных финансов: кошельки, доходы, расходы и история операций. Включает REST API, браузерный интерфейс и конфигурацию запуска в Docker.

## Возможности

- Регистрация, вход по JWT и отзыв всех токенов при выходе.
- Хеширование паролей Argon2; доступ только к собственным кошелькам и истории.
- Начальный остаток, доходы и расходы с сохранением истории в одной транзакции.
- Точные денежные суммы: хранение целыми копейками, до двух знаков после запятой на входе.
- Атомарные изменения баланса и защита от повторной операции через `request_key`.
- Пагинация истории и справочные курсы валют Frankfurter.
- Миграции Alembic, резервное копирование SQLite и автоматические проверки GitHub Actions.

## Стек и архитектура

Python 3.14, FastAPI, Pydantic 2, SQLAlchemy 2, aiosqlite, Alembic, PyJWT, pwdlib/Argon2 и HTTPX. Интерфейс использует HTML, CSS и JavaScript без сборки. Тесты: pytest, pytest-asyncio и Playwright.

| Каталог | Назначение |
| --- | --- |
| `app/api/v1/` | HTTP-эндпоинты и зависимости запросов |
| `app/service/` | Бизнес-правила и транзакции |
| `app/repository/` | SQL-запросы |
| `app/models.py`, `app/schemas.py` | Модели БД и контракты API |
| `app/security.py`, `app/dependency.py` | JWT и определение текущего пользователя |
| `app/static/` | Браузерный интерфейс |
| `migrations/` | Версии схемы БД |
| `scripts/` | Копирование и перенос старой БД |
| `tests/` | API, конкурентность, миграции и браузерный сценарий |

Работа с БД и внешним API асинхронная. Хеширование паролей выполняется в пуле потоков.

## Быстрый старт

Требуется Python 3.14. Из корня проекта:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Один раз создайте локальный файл с секретом. Команда не перезаписывает существующий `.env`:

```bash
python - <<'PY'
import os
import secrets
fd = os.open('.env', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, 'w') as stream:
    stream.write('export JWT_SECRET_KEY=' + secrets.token_hex(32) + '\n')
PY
```

Загрузите настройки, примените миграции и запустите сервер:

```bash
source .env
alembic upgrade head
uvicorn main:app --reload
```

- Интерфейс: http://127.0.0.1:8000/
- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI: http://127.0.0.1:8000/openapi.json

При следующих запусках повторная генерация секрета не нужна. Новый ключ делает старые токены недействительными. `.env` исключён из Git; приложение не загружает его автоматически.

## Настройки

| Переменная | Значение по умолчанию | Назначение |
| --- | --- | --- |
| `JWT_SECRET_KEY` | Обязательна | Случайный секрет не короче 32 символов |
| `DATABASE_URL` | `sqlite+aiosqlite:///./finance.db` | Подключение к БД |
| `TOKEN_MINUTES` | `30` | Срок жизни JWT |
| `TRUSTED_PROXY` | Не задана | Единственный доверенный адрес прокси для определения IP |
| `DOMAIN` | Для Compose обязательна | Домен Caddy |

`.env.example` содержит образцы, а не рабочие секреты. Все кошельки используют одну валюту учёта — EUR. Курс валют справочный и не меняет баланс.

## API

Регистрация и вход принимают JSON `{"login":"alice","password":"a-long-password"}`. Ответ входа содержит `access_token`. Для защищённых запросов передавайте `Authorization: Bearer <access_token>`; в Swagger используйте кнопку Authorize.

| Метод | Путь | Назначение |
| --- | --- | --- |
| POST | `/api/v1/users` | Регистрация |
| POST | `/api/v1/auth/login` | Получение JWT |
| POST | `/api/v1/auth/logout` | Отзыв всех токенов пользователя |
| GET | `/api/v1/users/me` | Текущий пользователь |
| GET / POST | `/api/v1/wallets` | Список / создание кошелька |
| GET | `/api/v1/balance` | Общий баланс или отдельный по `wallet_name` |
| POST | `/api/v1/operations/income` | Доход |
| POST | `/api/v1/operations/expense` | Расход |
| GET | `/api/v1/operations` | История: `limit` от 1 до 100, `offset` от 0 |
| GET | `/api/v1/rates?base=EUR&target=USD` | Справочный курс |
| GET | `/health/live` | Проверка процесса |
| GET | `/health/ready` | Проверка подключения к БД |

Пример создания кошелька:

```json
{"name":"Основной","initial_balance":"100.00"}
```

Пример операции:

```json
{
  "wallet_name": "Основной",
  "amount": "25.50",
  "description": "Возврат покупки",
  "request_key": "unique-client-request-001"
}
```

Один `request_key` с теми же данными возвращает прежний результат без изменения баланса. Другие данные с уже использованным ключом дают `409`. Без ключа каждый запрос является новой операцией. Интерфейс создаёт ключ автоматически.

Баланс ограничен диапазоном 0–999999999999.99. Превышение максимума или недостаток средств дают `400`. В ответах денежные значения могут сериализоваться строками. Запросы к поставщику курсов имеют таймаут 5 секунд: `504` при таймауте, `502` при ошибке ответа.

## Проверки

```bash
pip install -r requirements-dev.txt
python -m pytest -q
ruff check app main.py tests migrations scripts
ruff format --check app main.py tests migrations scripts
```

Для установленного Google Chrome:

```bash
RUN_BROWSER_TESTS=1 python -m pytest tests/test_browser.py -v
```

Для Chromium Playwright:

```bash
python -m playwright install chromium
RUN_BROWSER_TESTS=1 BROWSER_CHANNEL=chromium python -m pytest -q
```

Проверяются авторизация, изоляция данных, история, точность сумм, лимит баланса, конкурентные списания, идемпотентность, доверенный прокси, миграции и резервная копия. Тесты используют отдельные базы; внешние запросы подменяются MockTransport.

GitHub Actions запускает Ruff, pytest с Chromium и сборку Docker. `requirements-dev.lock` фиксирует набор пакетов окружения разработки macOS/Python 3.14; CI устанавливает зависимости из `requirements-dev.txt`.

## Docker

```bash
source .env
docker build -t finance:test .
docker run --rm --name finance \
  -p 127.0.0.1:8001:8000 \
  -e JWT_SECRET_KEY \
  -v finance-test-data:/data \
  finance:test
```

Интерфейс доступен на http://127.0.0.1:8001/. Контейнер работает без root и применяет миграции при запуске. Данные сохраняются в Docker volume после остановки контейнера.

### Compose и HTTPS

На сервере с доменом, направленным на его IP, и открытыми портами 80/443:

```bash
source .env
export DOMAIN=finance.example.com
docker compose up --build -d
docker compose logs -f
```

Caddy получает сертификат автоматически. Приложение не публикует порт наружу. В Compose Caddy использует 172.30.0.2, приложение — 172.30.0.3. При конфликте подсети измените адреса и `TRUSTED_PROXY` вместе. Заголовок IP принимается только от доверенного прокси; схема рассчитана на прямой доступ клиентов к Caddy.

## Миграции и резервные копии

Перед обновлением остановите запись и сохраните резервную копию. Схема обновляется командой `alembic upgrade head`; приложение проверяет версию при запуске. Уже применённые миграции не редактируйте.

```bash
python scripts/backup.py finance.db finance-backup.db
```

Имя копии должно быть новым. Скрипт использует SQLite backup API и проверяет целостность. Для контейнера:

```bash
docker compose exec app python scripts/backup.py /data/finance.db /data/finance-backup.db
docker compose cp app:/data/finance-backup.db ./finance-backup.db
```

Храните копии отдельно от сервера. Для проверки восстановления остановите приложение, укажите `DATABASE_URL` на копию и запустите его. Не заменяйте рабочую БД во время записи.

Перенос старой базы без версии схемы, но с хешами паролей и без истории:

```bash
python scripts/migrate_legacy.py finance.db finance-new.db
```

Исходный файл сохраняется. Отсутствующие пароли, владельцы, дробные копейки или существующая история требуют отдельного переноса; скрипт отклонит такие данные. Старая история не создаётся задним числом.

## Ограничения

- SQLite и ограничитель входа рассчитаны на один процесс; перед несколькими воркерами нужен общий счётчик, например Redis.
- Вход и регистрация ограничены 10 запросами в минуту с одного IP.
- Токен интерфейса хранится в памяти вкладки; обновление страницы требует повторного входа.
- Нет refresh-токенов, восстановления пароля, отдельных валют кошельков и административных ролей.
- Перед публичным запуском необходимы проверка HTTPS, резервных копий и мониторинга на целевом сервере. Ответы содержат `X-Request-ID` для сопоставления с журналом ошибок.
