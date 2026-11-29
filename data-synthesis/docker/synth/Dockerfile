ARG RUNTIME_IMAGE=office-runtime:1
FROM ghcr.io/astral-sh/uv:0.11.26 AS uv

FROM python:3.11-slim-bookworm AS download
ARG OPENCODE_VERSION=2.3.2
ARG TARGETARCH
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
RUN set -eux; \
    case "${TARGETARCH:-amd64}" in amd64) arch=x64 ;; arm64) arch=arm64 ;; *) exit 1 ;; esac; \
    curl -fsSL --retry 3 "https://opencode.ai/files/bin/${OPENCODE_VERSION}/opencode-linux-${arch}.tar.gz" -o /tmp/opencode.tar.gz; \
    mkdir /tmp/opencode-release; \
    tar -xzf /tmp/opencode.tar.gz -C /tmp/opencode-release; \
    install -m 755 /tmp/opencode-release/opencode /usr/local/bin/opencode; \
    /usr/local/bin/opencode --version

FROM ${RUNTIME_IMAGE}
COPY --from=download /usr/local/bin/opencode /usr/local/bin/opencode
COPY --from=uv /uv /usr/local/bin/uv
COPY entrypoint.sh /usr/local/bin/office-synth-entrypoint
RUN chmod 755 /usr/local/bin/office-synth-entrypoint
ENTRYPOINT ["/usr/local/bin/office-synth-entrypoint"]
WORKDIR /work
