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

# When the Wikipedia seed scrape fails (exit 3, see SCRAPE_FAILED_EXIT in
# scraper/run.py), the API still starts so the site comes up with whatever the
# database holds, and the next start tries the seed again. Any other seed failure
# (for example Mongo unreachable) stops the container so the orchestrator restarts it.
# exec makes uvicorn PID 1 so it receives SIGTERM from the container runtime and shuts down cleanly
CMD ["sh", "-c", "python -m scraper.run; rc=$?; if [ \"$rc\" -eq 3 ]; then echo \"[WARN] Seed scrape failed; starting the API anyway\" >&2; elif [ \"$rc\" -ne 0 ]; then exit \"$rc\"; fi; exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
