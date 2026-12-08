# Image for the RQ worker, the scheduler, and the dashboard.
# Python 3.8 matches the project runtime. The default command is the lane worker.
FROM python:3.8-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY source ./source
COPY support ./support

ENV PYTHONPATH=/app/source

CMD ["rq", "worker", "lane", "--url", "redis://redis:6379/0"]
