FROM python:3.12-slim AS build
WORKDIR /build
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir --prefix=/install . \
 && PYTHONPATH=/install/lib/python3.12/site-packages CASELENS_MODEL_DIR=/model \
    python -c "from caselens.embed import download; download()"

FROM python:3.12-slim
RUN useradd --create-home --uid 10001 app
COPY --from=build /install /usr/local
COPY --from=build --chown=app /model /app/models/minilm
WORKDIR /app
RUN mkdir -p data && chown app data
USER app
ENV PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 PORT=8000
EXPOSE 8000
HEALTHCHECK --start-period=60s CMD python -c "import os,urllib.request as u; u.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health')"
CMD ["sh", "-c", "caselens fetch && exec caselens serve --host 0.0.0.0 --port $PORT"]
