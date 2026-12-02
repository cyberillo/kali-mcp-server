from kali_mcp.config import ServerConfig


def test_config(monkeypatch):
    monkeypatch.setenv("KALI_MCP_DEFAULT_TIMEOUT", "bad")
    monkeypatch.setenv("KALI_MCP_MAX_OUTPUT_CHARS", "-1")
    monkeypatch.setenv("KALI_MCP_ALLOWED_TARGETS", "lab.example, 192.0.2.0/24, ,")
    cfg = ServerConfig.from_env()
    assert cfg.default_timeout == 300
    assert cfg.max_output_chars == 30000
    assert cfg.allowed_targets == ("lab.example", "192.0.2.0/24")
    monkeypatch.setenv("KALI_MCP_DEFAULT_TIMEOUT", "60")
    assert ServerConfig.from_env().default_timeout == 60
