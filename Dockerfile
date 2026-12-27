# One image: the React build is compiled in the first stage and served by the FastAPI app.
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/app ./app
COPY --chmod=a+rX models.yaml models.hosted.yaml /
COPY --chmod=a+rX data /data
COPY --from=web /web/dist ./app/static
RUN useradd --system --no-create-home app
USER app
ENV PATH="/app/.venv/bin:$PATH" DATA_DIR=/data
EXPOSE 8000
# Shell form so ${PORT} (set by Render) is expanded; 8000 when unset.
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips="*"
