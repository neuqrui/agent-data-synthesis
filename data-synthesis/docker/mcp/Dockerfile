ARG BASE_IMAGE=office-synth:1
FROM ${BASE_IMAGE}

RUN uv pip install --system --no-cache \
    "pydantic>=2.7,<3" \
    "mcp>=2.0.0" \
    "pyyaml>=6.0" \
    "json5>=0.9" \
    "python-dateutil>=2.8" \
    "python-dotenv>=1.0" \
    "httpx>=0.27" \
    "openai>=1.50" \
    "rich>=13.0" \
    "loguru>=0.7" \
    "toml>=0.10"

# Simulation engines ONLY (zero benchmark tasks or datasets)
COPY automationbench /opt/engines/automationbench
COPY tau2 /opt/engines/tau2
ENV PYTHONPATH="/opt/engines"
