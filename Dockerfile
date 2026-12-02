# syntax=docker/dockerfile:1
FROM kalilinux/kali-rolling AS base
ENV DEBIAN_FRONTEND=noninteractive

# Bootstrap trust using Kali's signed package metadata, then use HTTPS for tools.
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates \
    && printf '%s\n' 'deb https://kali.download/kali kali-rolling main contrib non-free non-free-firmware' > /etc/apt/sources.list \
    && rm -rf /etc/apt/sources.list.d/* \
    && apt-get update && apt-get install -y --no-install-recommends python3 python3-venv \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

FROM base AS python-builder
WORKDIR /build
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir .

FROM base AS slim-tools
LABEL org.opencontainers.image.source="https://github.com/cyberillo/kali-mcp-server" \
      org.opencontainers.image.description="MCP tools for authorized security assessments"
ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    KALI_MCP_IMAGE_VARIANT=slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    whois dnsenum whatweb nmap smbclient nikto gobuster dirb ffuf wfuzz sqlmap tcpdump \
    && mkdir -p /usr/share/wordlists \
    && ln -s /usr/share/dirb/wordlists /usr/share/wordlists/dirb \
    && apt-get clean && rm -rf /var/lib/apt/lists/*
# Keep system-tool layers independent of Python source changes.
FROM slim-tools AS full-tools
ENV KALI_MCP_IMAGE_VARIANT=full
RUN apt-get update && apt-get install -y --no-install-recommends \
    amass netdiscover enum4linux wpscan hydra john hashcat exploitdb unzip wordlists metasploit-framework \
    && gzip -d /usr/share/wordlists/rockyou.txt.gz \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

FROM slim-tools AS slim
COPY --from=python-builder /opt/venv /opt/venv
WORKDIR /app
COPY kali-mcp-server.py ./
ENTRYPOINT ["kali-mcp-server"]
CMD ["--transport", "stdio"]

FROM full-tools AS full
COPY --from=python-builder /opt/venv /opt/venv
WORKDIR /app
COPY kali-mcp-server.py ./
ENTRYPOINT ["kali-mcp-server"]
CMD ["--transport", "stdio"]
