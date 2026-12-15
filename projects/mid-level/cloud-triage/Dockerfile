FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/source \
    PYDANTIC_AI_NO_BANNER=1 \
    PYDANTIC_AI_NO_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY source ./source
COPY migrations ./migrations
COPY prompts ./prompts
COPY documents ./documents
COPY samples ./samples
COPY tools ./tools

RUN useradd --create-home --uid 10001 app && mkdir -p /app/evaluations && chown app /app/evaluations
USER app

EXPOSE 8000
# The same image runs the API (default), the worker and the CLI.
CMD ["python", "-m", "interfaces.api.app"]
