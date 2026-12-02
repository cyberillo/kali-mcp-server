"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _parse_positive_int(env_var: str, default: int) -> int:
    raw = os.environ.get(env_var, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
        return value if value > 0 else default
    except ValueError:
        return default


def _parse_csv(env_var: str) -> tuple[str, ...]:
    raw = os.environ.get(env_var, "").strip()
    if not raw:
        return ()
    return tuple(item.strip() for item in raw.split(",") if item.strip())


@dataclass(frozen=True)
class ServerConfig:
    """Configuration for command execution and safety guardrails."""

    default_timeout: int = 300
    max_output_chars: int = 30_000
    allowed_targets: tuple[str, ...] = ()
    image_variant: str = "local"
    wpscan_api_token: str = ""

    @classmethod
    def from_env(cls) -> "ServerConfig":
        return cls(
            default_timeout=_parse_positive_int("KALI_MCP_DEFAULT_TIMEOUT", 300),
            max_output_chars=_parse_positive_int("KALI_MCP_MAX_OUTPUT_CHARS", 30_000),
            allowed_targets=_parse_csv("KALI_MCP_ALLOWED_TARGETS"),
            image_variant=os.environ.get("KALI_MCP_IMAGE_VARIANT", "local").strip() or "local",
            wpscan_api_token=os.environ.get("WPSCAN_API_TOKEN", "").strip(),
        )


def get_config() -> ServerConfig:
    """Return the current configuration read from environment variables."""
    return ServerConfig.from_env()
