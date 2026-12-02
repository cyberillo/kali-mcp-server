import asyncio
from pathlib import Path

import pytest

from kali_mcp.server import create_server
from kali_mcp.tools import assessment, auth_audit, recon, scanning, web
from kali_mcp.tools.system import TOOL_BINARIES


@pytest.fixture
def catalog(monkeypatch, tmp_path):
    monkeypatch.delenv("KALI_MCP_ALLOWED_TARGETS", raising=False)
    monkeypatch.setattr(recon, "_KALI_AMASS_BINARY", tmp_path / "not-installed")
    monkeypatch.setattr(recon, "_LIBPOSTAL_DATA", tmp_path / "not-provisioned")
    calls = []

    async def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        if command[0] in {"john", "hashcat"}:
            path = Path(command[-1] if command[0] == "john" else command[5])
            assert path.read_text() == "owner_supplied_hash\n"
        return "test output"

    for module in (assessment, auth_audit, recon, scanning, web):
        monkeypatch.setattr(module, "run_cmd", fake_run)
    server = create_server()
    # Test Python functions directly; separate protocol tests cover the public API.
    return server, calls


def invoke(server, name, **arguments):
    return asyncio.run(server._tool_manager.get_tool(name).fn(**arguments))


def test_registration_and_schemas(catalog):
    server, _ = catalog
    tools = asyncio.run(server.list_tools())
    assert {tool.name for tool in tools} == {name for name, _ in TOOL_BINARIES.values()} | {"list_available_tools"}
    assert len(tools) == 22
    for name in ("john_crack", "hashcat_crack"):
        schema = next(tool.inputSchema for tool in tools if tool.name == name)
        assert "hash_string" in schema["properties"] and "hash_file" not in schema["properties"]


@pytest.mark.parametrize("name,args,expected", [
    ("whois_lookup", {"domain": "lab.example"}, ["whois", "lab.example"]),
    ("dnsenum_scan", {"domain": "lab.example"}, ["dnsenum", "--noreverse", "--nocolor", "lab.example"]),
    ("whatweb_scan", {"target_url": "https://lab.example", "verbose": True}, ["whatweb", "--color=never", "-v", "https://lab.example"]),
    ("amass_enum", {"domain": "lab.example", "timeout_minutes": 0}, ["amass", "enum", "-passive", "-d", "lab.example", "-timeout", "1"]),
    ("netdiscover_scan", {"ip_range": "192.0.2.0/24"}, ["netdiscover", "-P", "-N", "-r", "192.0.2.0/24"]),
    ("nmap_scan", {"target": "192.0.2.1"}, ["nmap", "-sV", "-F", "192.0.2.1"]),
    ("enum4linux_scan", {"target_ip": "192.0.2.1"}, ["enum4linux", "-a", "192.0.2.1"]),
    ("smbclient_list", {"target_ip": "192.0.2.1"}, ["smbclient", "-L", "//192.0.2.1", "-N"]),
    ("nikto_scan", {"target_url": "https://lab.example"}, ["nikto", "-h", "https://lab.example", "-Tuning", "123"]),
    ("wpscan_enum", {"target_url": "https://lab.example"}, ["wpscan", "--url", "https://lab.example", "--enumerate", "vp", "--no-banner", "--no-color"]),
    ("sqlmap_scan", {"target_url": "https://lab.example", "params": "--level=2"}, ["sqlmap", "-u", "https://lab.example", "--batch", "--disable-coloring", "--level=2"]),
    ("tcpdump_sniff", {}, ["tcpdump", "-i", "eth0", "-c", "10", "-n", "-l"]),
])
def test_arguments(catalog, name, args, expected):
    server, calls = catalog
    assert invoke(server, name, **args) == "test output"
    assert calls[0][0] == expected


@pytest.mark.parametrize("name", ["gobuster_dir", "dirb_scan", "ffuf_scan", "wfuzz_scan", "hydra_bruteforce", "john_crack", "hashcat_crack"])
def test_wordlist_and_hash_wrappers(catalog, tmp_path, name):
    server, calls = catalog
    words = tmp_path / "words.txt"
    words.write_text("test\n")
    args = {"wordlist": str(words)}
    if name in {"john_crack", "hashcat_crack"}:
        args["hash_string"] = "owner_supplied_hash"
    elif name == "hydra_bruteforce":
        args.update(target="192.0.2.1", service="ssh", user="test-account")
    else:
        args["target_url"] = "https://lab.example/FUZZ"
    assert "test output" in invoke(server, name, **args)
    if name == "john_crack":
        assert "--show" in calls[1][0]
        assert not Path(calls[0][0][-1]).exists()
    if name == "hashcat_crack":
        assert not Path(calls[0][0][5]).exists()


def test_msf_scanner(catalog):
    server, calls = catalog
    invoke(server, "metasploit_exploit", module="auxiliary/scanner/http/http_version", options="RHOSTS=192.0.2.1,RPORT=80")
    script = calls[0][0][-1]
    assert script.endswith("run; exit -y")
    assert "set RHOSTS 192.0.2.1" in script


def test_kali_amass_does_not_download_data(catalog, monkeypatch, tmp_path):
    server, calls = catalog
    binary = tmp_path / "amass"
    binary.touch()
    data = tmp_path / "transliteration"
    monkeypatch.setattr(recon, "_KALI_AMASS_BINARY", binary)
    monkeypatch.setattr(recon, "_LIBPOSTAL_DATA", data)
    result = invoke(server, "amass_enum", domain="lab.example")
    assert "pre-provisioned" in result
    assert not calls
    data.mkdir()
    invoke(server, "amass_enum", domain="lab.example")
    assert calls[0][0][0] == str(binary)


@pytest.mark.parametrize("name,args", [
    ("nmap_scan", {"target": "192.0.2.1", "flags": "-iL targets.txt"}),
    ("sqlmap_scan", {"target_url": "https://lab.example", "params": "--dbs"}),
    ("tcpdump_sniff", {"packet_count": "0"}),
    ("metasploit_exploit", {"module": "auxiliary/scanner/http/http_version", "options": "RHOSTS=192.0.2.1,PAYLOAD=anything"}),
    ("metasploit_exploit", {"module": "auxiliary/scanner/http/http_version", "options": "RHOSTS=192.0.2.1;exit"}),
])
def test_rejected_inputs_do_not_execute(catalog, name, args):
    server, calls = catalog
    assert invoke(server, name, **args).startswith("Error:")
    assert not calls


def test_scope_blocks_tool(catalog, monkeypatch):
    server, calls = catalog
    monkeypatch.setenv("KALI_MCP_ALLOWED_TARGETS", "lab.example")
    assert "outside" in invoke(server, "nmap_scan", target="192.0.2.1")
    assert not calls


def test_public_tool_call(catalog):
    server, _ = catalog
    result = asyncio.run(server.call_tool("whois_lookup", {"domain": "lab.example"}))
    content = result[0] if isinstance(result, tuple) else result
    assert content[0].text == "test output"
