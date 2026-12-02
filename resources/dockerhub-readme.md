![image](https://raw.githubusercontent.com/cyberillo/kali-mcp-server/refs/heads/main/resources/kali-mcp-server-banner.png)

### 🐉 Kali Linux MCP Server

**GitHub:** [https://github.com/cyberillo/kali-mcp-server](https://github.com/cyberillo/kali-mcp-server)  
**Website:** [https://cyberillo.com/kali-mcp-server](https://cyberillo.com/kali-mcp-server)

---

#### 📖 Project Overview

The **Kali Linux MCP Server** is a specialized Model Context Protocol (MCP) implementation designed to connect Large Language Models natively to a comprehensive suite of offensive security, reconnaissance, and enumeration tools. Powered by the [FastMCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), this server translates natural language requests into safe, encapsulated command-line executions of standard Kali Linux utilities.

By exposing these tools as MCP resources, AI agents can autonomously perform WHOIS lookups, run Nmap scans, fuzz web directories, search exploit databases, audit password hashes, and interface with the Metasploit Framework, all while returning clean, structured output and error logs back to the LLM's context window.

> **Authorized Use Only:** This container is intended for authorized security assessments, defensive research, and lab environments. Always ensure you have explicit permission before scanning or testing target systems.

---

#### Key Features

- **🎯 Comprehensive Offensive Security Toolkit:** Natively exposes 22 distinct tools organized into reconnaissance, scanning, web assessment, password auditing, and exploitation research.
- **📦 Two Container Tiers (`:slim` & `:latest`):** Choose `:slim` for fast pulls and day-to-day web/network assessment, or `:latest` for the full Kali toolkit with Metasploit, WPScan, Hashcat, John the Ripper, and `rockyou.txt`.
- **🛡️ Target Scope Guardrails:** Restrict operations to explicit hosts, IP ranges, or CIDRs using the `KALI_MCP_ALLOWED_TARGETS` environment variable.
- **⚡ Standardized `stdio` Transport:** Connects effortlessly via standard input/output (`stdio`) to AI IDEs (Cursor, VS Code / GitHub Copilot) and desktop assistants (Claude Desktop).
- **🧹 Clean Context Management:** Automatic ANSI color stripping, process execution timeouts with tree cleanup, and head/tail output truncation preserving essential summaries for the model.

---

#### Demo

##### Hash Crack
![image](https://raw.githubusercontent.com/cyberillo/kali-mcp-server/refs/heads/main/resources/claude-hash-crack-demo.gif)

##### Vulnerability Scan
[![Autonomous Vulnerability Scanning with GitHub Copilot & Kali MCP Server](https://raw.githubusercontent.com/cyberillo/kali-mcp-server/refs/heads/main/resources/vulnerability-scan-demo-thumbnail.png)](https://www.youtube.com/watch?v=kSBlrEDb4P0)

---

#### Prerequisites

By using Docker, the server runs in an isolated container that automatically provisions Python, dependencies, and Kali Linux tools without needing local penetration testing packages on your host.

- **Docker Engine / Docker Desktop:** Must be installed and running. Works across **macOS**, **Windows**, and **Linux**.

---

#### Image Variants & Tags

| Tag | Image Type | Description & Tools |
| --- | --- | --- |
| `cyberillo/kali-mcp-server:slim` | **Lightweight (Recommended)** | Fast download. Includes `whois`, `dnsenum`, `whatweb`, `nmap`, `smbclient`, `nikto`, `gobuster`, `dirb`, `ffuf`, `wfuzz`, `sqlmap`, `tcpdump`, and DIRB wordlists. |
| `cyberillo/kali-mcp-server:latest` (or `:full`) | **Full Toolkit** | Complete environment. Everything in `:slim` plus `amass`, `netdiscover`, `enum4linux`, `wpscan`, `hydra`, `john`, `hashcat`, `searchsploit`, `msfconsole`, and decompressed `rockyou.txt`. |

---

#### How to Set Up

The fastest way to get started is to pull the official image from Docker Hub.

```bash
# Pull the slim image (recommended for quick startup)
docker pull cyberillo/kali-mcp-server:slim

# Or pull the full toolkit
docker pull cyberillo/kali-mcp-server:latest
```

To run the container interactively using the `stdio` transport required by MCP clients:

```bash
docker run -i --rm \
  -e KALI_MCP_ALLOWED_TARGETS=192.0.2.0/24,lab.example \
  cyberillo/kali-mcp-server:slim
```

*(Note: Always use `-i` and **never** `-t`. Some tools like `tcpdump` or `netdiscover` require elevated raw packet permissions; append `--cap-add=NET_RAW` if you need raw network capture).*

---

#### 🤖 How to Use

##### 1. Claude Desktop Configuration

Add the following to your `claude_desktop_config.json` file (accessible via **Settings** > **Developer** > **Edit Config** in Claude Desktop):

```json
{
  "mcpServers": {
    "kali-tools": {
      "command": "docker",
      "args": [
        "run",
        "-i",
        "--rm",
        "-e", "KALI_MCP_ALLOWED_TARGETS=192.0.2.0/24,lab.example",
        "cyberillo/kali-mcp-server:slim"
      ]
    }
  }
}
```

##### 2. GitHub Copilot (VS Code)

1. If it does not exist, add a directory `.vscode` in your workspace.
2. Add the MCP server by creating or updating `.vscode/mcp.json`:

```json
{
  "servers": {
    "kali-mcp-server": {
      "type": "stdio",
      "command": "docker",
      "args": [
        "run",
        "-i",
        "--rm",
        "-e", "KALI_MCP_ALLOWED_TARGETS=192.0.2.0/24,lab.example",
        "cyberillo/kali-mcp-server:slim"
      ]
    }
  },
  "inputs": []
}
```

##### 3. Cursor & Other IDEs

For IDEs supporting the Model Context Protocol, configure a new MCP server utilizing the `stdio` transport:

- **Type:** `stdio`
- **Command:** `docker`
- **Arguments:** `run -i --rm -e KALI_MCP_ALLOWED_TARGETS=192.0.2.0/24,lab.example cyberillo/kali-mcp-server:slim`

---

#### 🧰 Available Tools (22 Total)

Once connected, ask your AI assistant to run `list_available_tools` to view all active tools, detection tiers, and wordlists:

- **Environment & Status:** `list_available_tools`
- **Reconnaissance:** `whois_lookup`, `dnsenum_scan`, `whatweb_scan`, `amass_enum`, `netdiscover_scan`
- **Network Scanning:** `nmap_scan`, `enum4linux_scan`, `smbclient_list`
- **Web Assessment:** `nikto_scan`, `gobuster_dir`, `dirb_scan`, `ffuf_scan`, `wfuzz_scan`, `sqlmap_scan`, `wpscan_enum`
- **Password Auditing:** `hydra_bruteforce`, `john_crack`, `hashcat_crack`
- **Advisories & Capture:** `searchsploit_query`, `tcpdump_sniff`, `metasploit_exploit`

---

#### ⚙️ Configuration & Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `KALI_MCP_ALLOWED_TARGETS` | *(unset)* | Comma-separated target allowlist (e.g. `192.0.2.0/24,lab.example,*.internal.example`). |
| `KALI_MCP_MAX_OUTPUT_CHARS` | `30000` | Max characters returned before head/tail truncation. |
| `KALI_MCP_DEFAULT_TIMEOUT` | `300` | Fallback timeout in seconds for commands without custom timers. |
| `WPSCAN_API_TOKEN` | *(unset)* | Optional token for WPScan vulnerability database queries. |

---

#### 📁 Mounting Custom Wordlists

To supply your own wordlists from your host filesystem, mount a local folder read-only into `/wordlists`:

```bash
docker run -i --rm \
  -v "$PWD/wordlists:/wordlists:ro" \
  -e KALI_MCP_ALLOWED_TARGETS=lab.example \
  cyberillo/kali-mcp-server:slim
```

Then specify the mounted path in tool calls, e.g. `wordlist: "/wordlists/custom.txt"`.
