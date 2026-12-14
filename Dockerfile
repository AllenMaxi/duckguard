FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-server.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements-server.txt && \
    mkdir /state /vault /client && chown 10001:10001 /state /vault /client
COPY server.py server_lab.py gate.py ./
COPY clients/duckguard.py ./clients/
COPY deploy/policy.json ./deploy/
USER 10001:10001
CMD ["python", "server.py", "--help"]
