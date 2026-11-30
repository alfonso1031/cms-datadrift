# Pin both the Python patch version and the multi-platform image digest.
FROM python:3.12.10-slim-bookworm@sha256:fd95fa221297a88e1cf49c55ec1828edd7c5a428187e67b5d1805692d11588db

WORKDIR /app
ENV PYTHONPATH=/app/src \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# The current prototype has no third-party runtime dependencies.
COPY src/ /app/src/
COPY tests/ /app/tests/

ENTRYPOINT ["python", "-m", "cms_datadrift"]
CMD ["data/raw/Dimuon_DoubleMu.csv", "--output", "results/docker-inspection.json"]
