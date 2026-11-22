FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py schemas.py ./
COPY detectors ./detectors
# detectors/evil_twin.py resolves this relative to its own file, so enabling
# EvilTwinDetector later must not need an image change.
COPY config ./config

CMD ["python", "main.py"]
