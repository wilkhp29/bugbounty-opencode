#!/usr/bin/env python3
"""
Mapeia ferramentas de segurança disponíveis no sistema (pensado para Kali
Linux, mas funciona em qualquer ambiente com as ferramentas no PATH) e
escreve STATE/tools.md. Os agentes devem consultar esse arquivo antes de
escolher qual ferramenta usar em cada etapa do checklist — a lista abaixo é
só um ponto de partida comum, NÃO uma lista fechada: qualquer agente pode
(e deve) testar `which <ferramenta>` para qualquer outra ferramenta do
Kali que julgar útil e ainda não esteja nesta lista, e reportar o achado.
"""
import os
import shutil
import sys

STATE_DIR = os.environ.get("BB_STATE_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "STATE"))

CATALOG = {
    "recon-web/dns": [
        "subfinder", "amass", "dnsx", "massdns", "puredns", "assetfinder",
        "findomain",
    ],
    "recon-web/http": [
        "httpx", "httprobe", "whatweb", "wafw00f", "nmap",
    ],
    "recon-web/crawling-conteudo": [
        "katana", "gospider", "hakrawler", "gau", "waybackurls", "gowitness",
    ],
    "recon-web/parametros-fuzzing": [
        "ffuf", "gobuster", "feroxbuster", "wfuzz", "arjun", "dirsearch",
    ],
    "scanners-templates": [
        "nuclei", "nikto",
    ],
    "injecao-exploracao-web": [
        "sqlmap", "commix", "xsstrike", "dalfox",
    ],
    "api-graphql": [
        "graphqlmap", "postman", "newman",
    ],
    "proxy-intercept": [
        "burpsuite", "mitmproxy", "mitmdump", "zaproxy",
    ],
    "mobile-android": [
        "apktool", "jadx", "jadx-gui", "adb", "frida", "objection",
        "mobsf", "dex2jar",
    ],
    "mobile-ios": [
        "ideviceinstaller", "class-dump", "otool", "jtool2", "frida",
    ],
    "cloud": [
        "aws", "az", "gcloud", "s3scanner", "cloud_enum", "trufflehog",
        "gitleaks", "kubectl", "nmap",
    ],
    "rede-infra": [
        "nmap", "masscan", "rustscan", "netcat", "nc", "smbclient",
        "enum4linux", "smbmap", "rpcclient",
    ],
    "ad-active-directory": [
        "crackmapexec", "nxc", "bloodhound-python", "ldapsearch",
        "evil-winrm", "responder", "impacket-GetUserSPNs",
        "impacket-GetNPUsers", "impacket-secretsdump", "impacket-psexec",
        "impacket-wmiexec",
    ],
    "senha-credencial": [
        "hydra", "john", "hashcat", "medusa", "hashid",
    ],
    "reversing-binario-pwn": [
        "ghidra", "radare2", "r2", "gdb", "objdump", "strings", "file",
        "checksec", "ropper", "ROPgadget", "one_gadget", "pwn",
    ],
    "forense": [
        "binwalk", "foremost", "steghide", "zsteg", "exiftool",
        "volatility", "volatility3", "tshark", "wireshark",
    ],
    "wireless": [
        "aircrack-ng", "reaver", "wifite",
    ],
}


def main():
    available = {}
    missing = {}
    for category, tools in CATALOG.items():
        available[category] = []
        missing[category] = []
        for tool in tools:
            path = shutil.which(tool)
            if path:
                available[category].append((tool, path))
            else:
                missing[category].append(tool)

    out = os.path.join(STATE_DIR, "tools.md")
    lines = [
        "# Inventário de ferramentas (gerado por scripts/bb_tools.py)\n",
        "Rode `python3 scripts/bb_tools.py` de novo a qualquer momento para "
        "atualizar (ex. depois de instalar algo novo com apt/pipx/go install).\n",
        "Esta lista é só um catálogo comum de ferramentas do Kali — não é "
        "exaustiva. Se precisar de algo que não está aqui, rode `which "
        "<ferramenta>` você mesmo; se existir, use-a normalmente e, se achar "
        "relevante, registre no fim deste arquivo em \"Outras ferramentas "
        "encontradas manualmente\".\n",
    ]
    for category in CATALOG:
        lines.append(f"## {category}")
        if available[category]:
            lines.append("Disponíveis:")
            for tool, path in available[category]:
                lines.append(f"- `{tool}` → `{path}`")
        if missing[category]:
            lines.append("Não encontradas no PATH:")
            for tool in missing[category]:
                lines.append(f"- {tool}")
        lines.append("")

    lines.append("## Outras ferramentas encontradas manualmente")
    lines.append("(preenchido pelos agentes conforme necessário, via append)")
    lines.append("")

    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")

    total_available = sum(len(v) for v in available.values())
    total_tools = sum(len(v) for v in CATALOG.values())
    print(f"Ferramentas detectadas: {total_available}/{total_tools}. "
          f"Detalhe salvo em STATE/tools.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
