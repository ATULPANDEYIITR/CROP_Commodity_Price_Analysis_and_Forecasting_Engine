FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/tmp

WORKDIR /app

COPY requirements.txt ./requirements.txt
RUN python -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt \
    && groupadd --system --gid 10001 cropapp \
    && useradd --system --uid 10001 --gid cropapp --home-dir /app --shell /usr/sbin/nologin cropapp

COPY crop_engine ./crop_engine
COPY pages ./pages
COPY migrations ./migrations
COPY alembic.ini ./alembic.ini
COPY .streamlit ./.streamlit
COPY app.py ./app.py
COPY main.py ./main.py

USER 10001:10001

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3).read()" || exit 1

CMD ["sh", "-c", "migration_url=\"$MIGRATION_DATABASE_URL\"; unset MIGRATION_DATABASE_URL; DATABASE_URL=\"$migration_url\" python -m alembic upgrade head && unset migration_url && exec python -m streamlit run app.py --server.address=0.0.0.0 --server.port=8501 --server.headless=true --browser.gatherUsageStats=false"]
