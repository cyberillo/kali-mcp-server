"""Input validation and optional target scope enforcement."""

from __future__ import annotations

import ipaddress
import os
import re
import shlex
from urllib.parse import urlparse

from kali_mcp.config import ServerConfig, get_config

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")
_DOMAIN_RE = re.compile(r"^(?=.{1,253}$)(?!-)[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*\.?$")
_INTERFACE_RE = re.compile(r"^[a-zA-Z0-9_.:-]+$")
_SERVICE_RE = re.compile(r"^[a-zA-Z0-9_-]+$")
_MSF_MODULE_RE = re.compile(r"^[a-zA-Z0-9_/-]+$")
_MSF_KEY_RE = re.compile(r"^[a-zA-Z0-9_]+$")


class ValidationError(ValueError):
    """Raised when a tool input fails safety or format validation."""


def _ensure_clean_text(value: str, label: str, *, allow_leading_dash: bool = False) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"Invalid {label}: value must be a non-empty string.")
    cleaned = value.strip()
    if _CONTROL_CHAR_RE.search(value):
        raise ValidationError(f"Invalid {label}: control characters and newlines are not permitted.")
    if not allow_leading_dash and cleaned.startswith("-"):
        raise ValidationError(f"Invalid {label}: value cannot start with '-'.")
    return cleaned


def _parse_network(value: str) -> ipaddress.IPv4Network | ipaddress.IPv6Network | None:
    try:
        return ipaddress.ip_network(value, strict=False)
    except ValueError:
        return None


def _host_matches_rule(target: str, rule: str) -> bool:
    target_net = _parse_network(target)
    rule_net = _parse_network(rule)
    if target_net is not None and rule_net is not None:
        if target_net.version != rule_net.version:
            return False
        return target_net.subnet_of(rule_net)

    normalized_target = target.lower().rstrip(".")
    normalized_rule = rule.lower().rstrip(".")
    if normalized_rule.startswith("*."):
        suffix = normalized_rule[2:]
        return normalized_target == suffix or normalized_target.endswith(f".{suffix}")
    if rule_net is not None or target_net is not None:
        return False
    return normalized_target == normalized_rule


def check_target_scope(target: str, config: ServerConfig | None = None) -> None:
    """Enforce KALI_MCP_ALLOWED_TARGETS when configured."""
    cfg = config or get_config()
    if not cfg.allowed_targets:
        return

    for rule in cfg.allowed_targets:
        if _host_matches_rule(target, rule):
            return

    allowed_display = ", ".join(cfg.allowed_targets)
    raise ValidationError(
        f"Target '{target}' is outside the configured KALI_MCP_ALLOWED_TARGETS scope "
        f"({allowed_display})."
    )


def validate_domain(domain: str, config: ServerConfig | None = None) -> str:
    """Validate a DNS domain/hostname and verify scope."""
    cleaned = _ensure_clean_text(domain, "domain")
    if "://" in cleaned or "/" in cleaned or any(ch.isspace() for ch in cleaned):
        raise ValidationError(f"Invalid domain '{cleaned}': provide a bare hostname without scheme or path.")
    if not _DOMAIN_RE.fullmatch(cleaned) or any(
        not label or len(label) > 63 or label.startswith("-") or label.endswith("-")
        for label in cleaned.rstrip(".").split(".")
    ):
        raise ValidationError(f"Invalid domain '{cleaned}': contains unsupported hostname characters.")
    check_target_scope(cleaned, config)
    return cleaned


def validate_ip_or_cidr(value: str, config: ServerConfig | None = None) -> str:
    """Validate an IPv4/IPv6 address or CIDR range and verify scope."""
    cleaned = _ensure_clean_text(value, "IP/CIDR")
    if _parse_network(cleaned) is None:
        raise ValidationError(f"Invalid IP or CIDR '{cleaned}'. Example: '192.168.1.10' or '192.168.1.0/24'.")
    check_target_scope(cleaned, config)
    return cleaned


def validate_target(target: str, config: ServerConfig | None = None) -> str:
    """Validate a hostname, IP address, or CIDR target and verify scope."""
    cleaned = _ensure_clean_text(target, "target")
    if "://" in cleaned or any(ch.isspace() for ch in cleaned):
        raise ValidationError(f"Invalid target '{cleaned}': provide an IP, CIDR, or hostname (no URL scheme or spaces).")
    if _parse_network(cleaned) is None:
        return validate_domain(cleaned, config)
    check_target_scope(cleaned, config)
    return cleaned


def validate_url(
    url: str,
    *,
    require_fuzz: bool = False,
    config: ServerConfig | None = None,
) -> str:
    """Validate an HTTP(S) URL, optionally requiring the FUZZ placeholder, and verify scope."""
    cleaned = _ensure_clean_text(url, "target_url")
    if any(ch.isspace() for ch in cleaned):
        raise ValidationError(f"Invalid URL '{cleaned}': URL must not contain whitespace.")

    try:
        parsed = urlparse(cleaned)
        port = parsed.port
    except ValueError as exc:
        raise ValidationError("Invalid URL host or port.") from exc
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValidationError(
            f"Invalid URL '{cleaned}': must start with http:// or https:// and include a valid host."
        )
    if parsed.username is not None or parsed.password is not None:
        raise ValidationError("URL credentials are not permitted.")
    if port is not None and not 1 <= port <= 65535:
        raise ValidationError("Invalid URL port.")
    validate_target(parsed.hostname, config)
    if "FUZZ" in parsed.netloc:
        raise ValidationError("FUZZ must be in the path or query, not the host or port.")
    if require_fuzz and "FUZZ" not in parsed.path + parsed.query:
        raise ValidationError(
            f"Invalid URL '{cleaned}': target_url must contain the literal 'FUZZ' keyword "
            "(e.g., 'http://target/FUZZ')."
        )

    return cleaned


def validate_wordlist(wordlist: str, *, check_exists: bool = True) -> str:
    """Validate a wordlist file path and optionally ensure it exists on disk."""
    cleaned = _ensure_clean_text(wordlist, "wordlist")
    if check_exists and not os.path.isfile(cleaned):
        hint = ""
        if "rockyou" in cleaned:
            hint = " (Note: rockyou.txt is included in the :latest/full image, not in :slim.)"
        raise ValidationError(f"Wordlist file not found: '{cleaned}'.{hint}")
    return cleaned


def parse_flags(flags: str, label: str = "flags") -> list[str]:
    """Safely tokenize CLI flags using shlex."""
    if _CONTROL_CHAR_RE.search(flags):
        raise ValidationError(f"Invalid {label}: control characters and newlines are not permitted.")
    if not flags or not flags.strip():
        return []
    try:
        return shlex.split(flags)
    except ValueError as exc:
        raise ValidationError(f"Invalid {label}: failed to parse arguments ({exc}).") from exc


def validate_interface(interface: str) -> str:
    """Validate a network interface name (e.g., eth0, wlan0, any)."""
    cleaned = _ensure_clean_text(interface, "interface")
    if not _INTERFACE_RE.match(cleaned):
        raise ValidationError(f"Invalid network interface '{cleaned}'.")
    return cleaned


def validate_service(service: str) -> str:
    """Validate a Hydra service name (e.g., ssh, ftp, http-get)."""
    cleaned = _ensure_clean_text(service, "service")
    if not _SERVICE_RE.match(cleaned):
        raise ValidationError(f"Invalid service '{cleaned}'.")
    return cleaned


def validate_username(user: str) -> str:
    """Validate a non-empty username without control chars or leading dashes."""
    return _ensure_clean_text(user, "user")


def validate_msf_module(module: str) -> str:
    """Validate a Metasploit module path (e.g., auxiliary/scanner/smb/smb_version)."""
    cleaned = _ensure_clean_text(module, "module")
    if not _MSF_MODULE_RE.fullmatch(cleaned) or not cleaned.startswith("auxiliary/scanner/") or ".." in cleaned:
        raise ValidationError(
            "Only auxiliary/scanner/ modules are supported for authorized service assessment."
        )
    return cleaned


def parse_msf_options(options: str) -> list[tuple[str, str]]:
    """Parse KEY=VALUE pairs for Metasploit safely (blocking command separators)."""
    if not options or not options.strip():
        return []

    pairs: list[tuple[str, str]] = []
    # Support newline-separated or comma-separated KEY=VALUE entries.
    # Commas inside values like RHOSTS=10.0.0.1,10.0.0.2 are preserved when
    # splitting only before tokens that look like `<KEY>=`.
    raw_entries = re.split(r"[\r\n]+|,(?=\s*[a-zA-Z_][a-zA-Z0-9_]*\s*=)", options)
    for entry in raw_entries:
        item = entry.strip()
        if not item:
            continue
        if "=" not in item:
            raise ValidationError(
                f"Invalid Metasploit option '{item}': expected KEY=VALUE format."
            )
        key, value = item.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not _MSF_KEY_RE.match(key):
            raise ValidationError(f"Invalid Metasploit option name '{key}'.")
        if not value or not re.fullmatch(r"[a-zA-Z0-9_.:/,-]+", value):
            raise ValidationError(
                f"Invalid Metasploit option value for '{key}': semicolons and control characters are not permitted."
            )
        pairs.append((key, value))
    return pairs


def validate_hash(hash_string: str) -> str:
    """Accept one inline hash, not a path or multiline record."""
    cleaned = _ensure_clean_text(hash_string, "hash_string")
    if len(cleaned) > 4096 or any(ch.isspace() for ch in cleaned):
        raise ValidationError("Provide a single hash of at most 4096 characters without whitespace.")
    return cleaned


def parse_nmap_flags(flags: str) -> list[str]:
    """Allow scan controls, not alternate targets, scripts, or file operations."""
    tokens = parse_flags(flags)
    switches = {"-sV", "-sT", "-sS", "-sU", "-sn", "-Pn", "-n", "-F", "-O", "--open", "--reason", "-v", "-vv"}
    result: list[str] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token in switches or re.fullmatch(r"-T[0-4]", token):
            result.append(token)
        elif token == "-p" and index + 1 < len(tokens):
            index += 1
            ports = tokens[index]
            if not re.fullmatch(r"[0-9,-]+", ports):
                raise ValidationError("Invalid Nmap port selection.")
            for part in ports.split(","):
                bounds = part.split("-")
                if len(bounds) > 2 or any(not p or not 1 <= int(p) <= 65535 for p in bounds):
                    raise ValidationError("Ports must be between 1 and 65535.")
                if len(bounds) == 2 and int(bounds[0]) > int(bounds[1]):
                    raise ValidationError("Invalid descending port range.")
            result.extend([token, ports])
        else:
            raise ValidationError(f"Unsupported Nmap flag '{token}'. Use scan switches, -T0..4, or -p PORTS.")
        index += 1
    return result


def parse_sqlmap_params(params: str) -> list[str]:
    """Limit SQLMap to detection controls with no data extraction or command execution."""
    tokens = parse_flags(params, "params")
    allowed = {"--batch", "--smart", "--text-only", "--titles", "--disable-coloring"}
    result = []
    for token in tokens:
        if token in allowed or re.fullmatch(r"--(?:level=[1-3]|risk=1|threads=[1-4]|timeout=[1-9][0-9]?|retries=[0-3])", token):
            if token != "--batch":
                result.append(token)
        else:
            raise ValidationError(f"Unsupported SQLMap parameter '{token}': only detection controls are allowed.")
    return result
