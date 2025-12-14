AI for Pharmacy Judge (Продуктовая часть)
=====================
AI-судья и система улучшения подсказок для фармацевтов: оцениваем релевантность/корректность/полноту подсказок, предлагаем улучшения и подкрепляем их внешними данными. Проект сделан на хакатоне AI challenge в кейсе от центра индустрии здоровья Сбербанка.

Установка и запуск
------------------
### Требования
- Python 3.11+, [`uv`](https://github.com/astral-sh/uv)
- Node.js 20+ и npm
- Docker (для контейнеров)
- Запущенный Postgres (или контейнер)

### Быстрый старт локально
1) Backend (FastAPI):
```bash
uv sync --directory backend --no-dev
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/pharmacist \
OPENAI_JUDGE_MODEL=gpt-4o-mini \
OPENAI_JUDGE_API_KEY=... \
uv --directory backend run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
2) Frontend (React + Vite):
```bash
cd frontend
npm install
VITE_API_BASE_URL=http://localhost:8000 npm run dev -- --host --port 8501
```
3) Проверка:
- API: `http://localhost:8000/health`
- Основные эндпоинты: `/api/v1/suggestions/judge`, `/api/v1/suggestions/rewrite`, `/api/v1/metrics/summary`
- UI: `http://localhost:8501`

### Запуск в Docker Compose
1) Создайте `.env` в корне (используется `docker-compose.yml`):
```env
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
VITE_API_BASE_URL=http://backend:8000
OPENAI_JUDGE_MODEL=gpt-4o-mini
OPENAI_JUDGE_API_KEY=...             # подставьте ключ или используйте self-hosted vLLM
```
При необходимости добавьте `OPENAI_JUDGE_BASE_URL` и `OPENAI_JUDGE_USE_REASONING=true`.

2) Создайте `backend/.env` (используется сервисом backend):
```env
DATABASE_URL=postgresql+psycopg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@db:5432/pharmacist
OPENAI_JUDGE_MODEL=${OPENAI_JUDGE_MODEL}
OPENAI_JUDGE_API_KEY=${OPENAI_JUDGE_API_KEY}
```

3) Соберите и запустите:
```bash
docker compose up --build
```
После старта:
- Postgres: `localhost:5433` (логин/пароль из `.env`)
- Backend API: `http://localhost:8000`
- Frontend UI: `http://localhost:8501`
Замените модель/ключ на доступные (можно использовать self-hosted vLLM).

Основной функционал
-------------------
- AI-Judge: оценка подсказки по релевантности, корректности и полноте (интерпретируемые комментарии).
- AI-Rewriter: улучшение подсказок с учётом оценок, истории диалога и найденных источников (RAG + инвентарь).
- История сессий: сохранение запросов, первоначальных/улучшенных подсказок, комментариев и оценок.
- Обратная связь: сбор пользовательского фидбэка по подсказкам и источникам.
- Метрики: агрегированные показатели улучшений и предпочтений пользователей.

Технологии и инструменты продуктовой части
------------------------
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)]() [![Python](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)]() [![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?logo=postgresql&logoColor=white)]() [![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)]() [![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)]() [![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)]() [![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)]() [![vLLM](https://img.shields.io/badge/vLLM-111?logo=lightning&logoColor=white)]() [![OpenAI](https://img.shields.io/badge/OpenAI_API-412991?logo=openai&logoColor=white)]() [![DuckDuckGo](https://img.shields.io/badge/DuckDuckGo_Search-FF6600?logo=duckduckgo&logoColor=white)]()
- Backend: FastAPI, SQLAlchemy, uvicorn; настройки в `backend/app/settings.py`.
- Frontend: React + TypeScript + Vite, кастомный UI без готовых шаблонов.
- Инфраструктура: Dockerfile для фронта/бэка; хранение в Postgres.
- LLM-инференс: OpenAI совместимый клиент (в т.ч. vLLM/SGLang/HF/LLama CPP), retrieval через DuckDuckGo, опциональная инвентаризация.

Команда
-------
- Иван — Data Scientist @ AlfaBank (MISIS)
- Андрей — ML Engineer @ AlfaBank (MISIS)
- Тимур — Research Scientist @ MWS AI, ITMO PhD

Архитектура и структура проекта
-------------------------------
![alt text](additionals/images/final_pres_page-0015.jpg)
![alt text](additionals/images/final_pres_page-0017.jpg)


Демонстрация
------------
![alt text](additionals/images/final_pres_page-0020.jpg)
![alt text](additionals/images/final_pres_page-0021.jpg)
![alt text](additionals/images/final_pres_page-0022.jpg)

Финальное заключение
--------------------
Проект снижает риск некорректных AI-подсказок в аптечных консультациях: судья даёт объяснимые оценки, улучшатель усиливает подсказки внешними источниками, а метрики фиксируют прирост использования (по слайду: улучшенные подсказки используются на ~78% чаще). Дальнейшие шаги: добавить аптечную БД, углубить интеграцию в диалог, расширить интенты, протестировать GigaChat/YandexGPT/Cotype.