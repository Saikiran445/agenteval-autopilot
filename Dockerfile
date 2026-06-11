FROM python:3.12-slim

# Install Node.js for Phoenix MCP server
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl ca-certificates && \
    curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && \
    apt-get install -y --no-install-recommends nodejs && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir -e . 2>/dev/null || pip install --no-cache-dir \
    "fastapi>=0.110" \
    "uvicorn[standard]>=0.27" \
    "pydantic>=2.0" \
    "httpx>=0.27" \
    "google-genai>=1.0" \
    "mcp>=1.0" \
    "opentelemetry-sdk>=1.24" \
    "opentelemetry-exporter-otlp>=1.24" \
    "openinference-instrumentation-google-genai>=0.1" \
    "arize-phoenix>=8.0" \
    "jinja2>=3.1" \
    "python-dotenv>=1.0"

# Copy app source
COPY . .

# Pre-cache Phoenix MCP npm package
RUN npx -y @arizeai/phoenix-mcp --help 2>/dev/null || true

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
