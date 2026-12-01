# Pin both the Python patch version and the multi-platform image digest.
FROM python:3.12.10-slim-bookworm@sha256:fd95fa221297a88e1cf49c55ec1828edd7c5a428187e67b5d1805692d11588db

WORKDIR /app
ENV PYTHONPATH=/app/src \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# The current prototype has no third-party runtime dependencies.
COPY src/ /app/src/
COPY tests/ /app/tests/
COPY config/ /app/config/
COPY requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir -r /app/requirements.txt

ENTRYPOINT ["python", "-m", "cms_datadrift"]
CMD ["run", "--input", "data/raw/Dimuon_DoubleMu.csv", "--config", "config/experiment.json", "--output-dir", "results/final"]
