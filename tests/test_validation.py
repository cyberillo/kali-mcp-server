import pytest

from kali_mcp.config import ServerConfig
from kali_mcp.validation import (
    ValidationError, check_target_scope, parse_msf_options, parse_nmap_flags,
    parse_sqlmap_params, validate_domain, validate_hash, validate_interface,
    validate_ip_or_cidr, validate_msf_module, validate_target, validate_url,
    validate_wordlist,
)


@pytest.mark.parametrize("target", ["192.0.2.10", "192.0.2.0/25", "lab.example", "a.lab.example"])
def test_scope_accepts(target):
    check_target_scope(target, ServerConfig(allowed_targets=("192.0.2.0/24", "*.lab.example")))


@pytest.mark.parametrize("target", ["192.0.3.1", "192.0.2.0/23", "notlab.example", "lab.example.evil", "a.192.0.2.1", "2001:db8::1"])
def test_scope_rejects(target):
    with pytest.raises(ValidationError):
        check_target_scope(target, ServerConfig(allowed_targets=("192.0.2.0/24", "*.lab.example", "192.0.2.1")))


def test_exact_domain_scope():
    cfg = ServerConfig(allowed_targets=("lab.example",))
    validate_domain("LAB.EXAMPLE.", cfg)
    with pytest.raises(ValidationError):
        validate_domain("sub.lab.example", cfg)


@pytest.mark.parametrize("value", ["-n", "example.com\n", "https://lab.example", "bad label", "label-.example", "a..example"])
def test_invalid_domain(value):
    with pytest.raises(ValidationError):
        validate_domain(value)


@pytest.mark.parametrize("url", ["file:///etc/hosts", "https://", "https://lab.example:bad", "https://lab.example:0", "https://[bad]", "https://user:secret@lab.example", "https://FUZZ.lab.example/path", "https://lab.example/\n"])
def test_invalid_url(url):
    with pytest.raises(ValidationError):
        validate_url(url)


def test_fuzz_and_url_scope():
    cfg = ServerConfig(allowed_targets=("lab.example",))
    assert validate_url("https://lab.example/FUZZ", require_fuzz=True, config=cfg)
    with pytest.raises(ValidationError):
        validate_url("https://lab.example/", require_fuzz=True)
    with pytest.raises(ValidationError):
        validate_url("https://outside.example/FUZZ", config=cfg)


def test_ip_and_interface():
    assert validate_ip_or_cidr("2001:db8::/64")
    assert validate_target("192.0.2.0/24")
    assert validate_interface("eth0") == "eth0"
    for value in ("-i", "eth0;other"):
        with pytest.raises(ValidationError):
            validate_interface(value)


@pytest.mark.parametrize("value", ["label-.example", "a..example", "-label.example", "a" * 64 + ".example"])
def test_target_hostname_labels(value):
    with pytest.raises(ValidationError):
        validate_target(value)


def test_wordlist(tmp_path):
    path = tmp_path / "words.txt"
    path.write_text("test\n")
    assert validate_wordlist(str(path)) == str(path)
    with pytest.raises(ValidationError, match="not found"):
        validate_wordlist(str(tmp_path / "missing.txt"))


def test_nmap_flags():
    assert parse_nmap_flags("-sV -T3 -p 22,80-81") == ["-sV", "-T3", "-p", "22,80-81"]
    for flags in ("-iL targets.txt", "192.0.2.1", "--script anything", "-p 0", "-p 80-22", "-p 1,,2", "'", "-sV\n"):
        with pytest.raises(ValidationError):
            parse_nmap_flags(flags)


def test_detection_params():
    assert parse_sqlmap_params("--batch --level=2") == ["--level=2"]
    for params in ("--dbs", "--dump", "-u https://outside.example", "--risk=3"):
        with pytest.raises(ValidationError):
            parse_sqlmap_params(params)


def test_msf_input():
    assert validate_msf_module("auxiliary/scanner/http/http_version")
    assert parse_msf_options("RHOSTS=192.0.2.1,RPORT=80") == [("RHOSTS", "192.0.2.1"), ("RPORT", "80")]
    for value in ("exploit/example", "auxiliary/scanner/../other", "auxiliary/scanner/http/http_version;exit"):
        with pytest.raises(ValidationError):
            validate_msf_module(value)
    for value in ("RHOSTS=192.0.2.1;exit", "BAD", "RHOSTS=\"192.0.2.1\"", "KEY=$(command)"):
        with pytest.raises(ValidationError):
            parse_msf_options(value)


def test_hash_validation():
    assert validate_hash("owner_supplied_hash")
    for value in ("", "-mode", "one\ntwo", "a b"):
        with pytest.raises(ValidationError):
            validate_hash(value)
