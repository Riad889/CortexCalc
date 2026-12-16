FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /app

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY . .
COPY settings.toml.example settings.toml

ENV PATH="/opt/venv/Scripts:/opt/venv/bin:$PATH"

CMD ["uv", "run", "python", "manage.py", "runserver", "0.0.0.0:8000"]
