FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14 AS base
RUN mkdir -p /sandbox && chmod 1777 /sandbox
WORKDIR /sandbox
COPY intake.py pgx.py case_map.py worker.py /app/
COPY sources/health.py /vault/life/
COPY sources/carbon.py /vault/genome/
COPY sources/atlas.py /vault/atlas/
COPY fixtures/mail/receipt.eml /vault/mail/
COPY fixtures/genome/variant.json /vault/genome/

# Use --build-context upstream=.local/upstream. Never publish this target.
FROM base AS linked
COPY --from=upstream /life/apps/api/requirements.lock /tmp/requirements.lock
RUN pip install --no-cache-dir -r /tmp/requirements.lock httpx==0.28.1
COPY --from=upstream /life/apps/api/ /vault/life/apps/api/
COPY --from=upstream /genome/apps/api/ /vault/genome/apps/api/
COPY --from=upstream /atlas/apps/api/ /vault/atlas/apps/api/
COPY sources/health.json sources/scenario.json /vault/life/
COPY sources/mark-demo.tsv /vault/genome/

FROM base AS snapshot
COPY fixtures/life/day.json /vault/life/
COPY fixtures/genome/pgx.json /vault/genome/
COPY fixtures/pathways.json /vault/atlas/
