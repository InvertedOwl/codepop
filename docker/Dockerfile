# One CodePop node: the Django backend and its Celery worker run from this image.
# Built by docker/compose.yaml (see docker/README.md); not used for single-node development.
FROM python:3.13-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
# pg_dump/pg_restore copy the first node's seeded database to the others. The client's major version must
# match the database image in compose.yaml (postgres:17): a newer pg_dump writes settings an older server
# rejects (e.g. transaction_timeout), so the restore fails.
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client-17 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements/ requirements/
RUN pip install -r requirements/base.txt
COPY codepop_backend/ codepop_backend/
COPY docker/node-entrypoint.sh /usr/local/bin/node-entrypoint
RUN sed -i 's/\r$//' /usr/local/bin/node-entrypoint && chmod +x /usr/local/bin/node-entrypoint

WORKDIR /app/codepop_backend
ENTRYPOINT ["node-entrypoint"]
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
