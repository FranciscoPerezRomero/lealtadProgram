# Sellify

Tarjetas de lealtad digitales con QR para negocios locales. Plan completo: [`../SELLiFY_PLAN.md`](../SELLiFY_PLAN.md).

```
backend/    FastAPI + SQLAlchemy async + Alembic
frontend/   React + TypeScript + Vite
deploy/     SQL de creación, systemd, Nginx y guía del VPS (FASE0_VPS.md)
```

## Desarrollo local — backend

```bash
cd backend
cp .env.example .env        # apuntar SELLIFY_DATABASE_URL a un Postgres local
uv sync
uv run alembic upgrade head
uv run pytest
uv run uvicorn app.main:app --reload --port 8050
```

Base local: con el superusuario de tu Postgres,
`psql -v pass="'devpass'" -f deploy/sql/01_crear_bd.sql`.

## Desarrollo local — frontend

```bash
cd frontend
npm install
npm run dev
```
