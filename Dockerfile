# SAROS public demo backend (Render, Docker runtime). Read-only FastAPI adapter over curated, checksummed evidence.
# The build context is restricted by .dockerignore to the files listed in deploy/demo_manifest.json plus the backend
# and saros package sources. No QNX, QEMU, MuJoCo, simulator or virtual environment from the host is involved.

# ---- stage 1: build and verify the curated demo tree (only verified files leave this stage)
FROM python:3.12-slim AS demo-data
WORKDIR /src
COPY . .
RUN python3 deploy/build_demo_data.py build --out /demo \
 && python3 deploy/build_demo_data.py verify --out /demo

# ---- stage 2: runtime
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    SAROS_DEPLOYMENT_MODE=demo \
    SAROS_REPO=/app/demo \
    SAROS_HOST=/app/host \
    PORT=10000
WORKDIR /app
COPY dashboard/backend/requirements-deploy.txt /app/requirements-deploy.txt
RUN pip install --no-compile -r /app/requirements-deploy.txt \
 && useradd --system --uid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin saros
COPY host/saros /app/host/saros
COPY dashboard/backend/saros_dash /app/backend/saros_dash
COPY --from=demo-data /demo /app/demo
# code and data are owned by root (COPY default) and therefore read-only for the unprivileged service user
USER 10001:10001
EXPOSE 10000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python3 -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT','10000'),timeout=4)"
CMD ["sh", "-c", "exec uvicorn saros_dash.app:app --app-dir /app/backend --host 0.0.0.0 --port ${PORT:-10000} --proxy-headers --forwarded-allow-ips='*' --no-server-header --no-access-log"]
