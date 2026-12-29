FROM python:3.15.3-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ARG GIT_SHA=dev
ENV GIT_SHA=$GIT_SHA

# Run as non-root user
RUN addgroup --system app && adduser --system --ingroup app app
USER app

# The seed scrape may fail when Wikipedia is down. The API still starts, so the
# site comes up with whatever the database holds. A failed seed is logged, and
# the next start tries the seed again.
# exec makes uvicorn PID 1 so it receives SIGTERM from the container runtime and shuts down cleanly
CMD ["sh", "-c", "python -m scraper.run || echo \"[WARN] Seed scrape failed; starting the API anyway\" >&2; exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
