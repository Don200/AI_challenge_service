# AI_challenge_BE_FE

Прототип рабочей среды для фармацевта с AI-судьёй. 
## Запуск через Docker Compose

```bash
docker compose up --build
```

После старта:
- API доступно на http://localhost:8000 (`/api/v1/suggestions/judge`, `/api/v1/suggestions/rewrite`, `/health`).
- Web-интерфейс доступен на http://localhost:8501.
- Postgres доступен на http://localhost:5432 (пользователь и пароль по умолчанию `postgres`).

## Локальная разработка

1. Установите [`uv`](https://github.com/astral-sh/uv) (например, `pipx install uv`).
2. Синхронизируйте зависимости:
   ```bash
   uv sync --directory backend --no-dev
   uv sync --directory frontend --no-dev
   ```
3. Запустите сервисы:
   ```bash
   uv --directory backend run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   API_BASE_URL=http://localhost:8000 uv --directory frontend run streamlit run app.py
   ```
   Перед запуском убедитесь, что переменная `DATABASE_URL` указывает на доступный экземпляр Postgres.
