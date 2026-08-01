FROM python:3.10-slim

WORKDIR /app

COPY pyproject.toml README.md /app/
COPY socaity_mcp /app/socaity_mcp

ENV PIP_NO_CACHE_DIR=1

RUN pip install --upgrade pip \
    && pip install .

ENV SOCAITY_BACKEND_URL=https://webapi.socaity.ai

EXPOSE 8080

CMD ["python", "-m", "socaity_mcp.server", "--transport", "http", "--host", "0.0.0.0", "--port", "8080"]
