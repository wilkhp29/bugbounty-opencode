#!/usr/bin/env python3
import subprocess
import sys

def passive_recon(domain):
    print(f"🔍 Iniciando Recon Passivo em: {domain}")
    
    # 1. Resolução DNS Básica
    try:
        dns_info = subprocess.check_output(["dig", "+short", domain]).decode().strip()
        print(f"📡 IPs encontrados: {dns_info}")
    except Exception as e:
        print(f"⚠️ Erro no DNS: {e}")

    # 2. Informações de Certificado SSL (SANs)
    try:
        ssl_info = subprocess.check_output(
            ["openssl", "s_client", "-connect", f"{domain}:443", "-servername", domain], 
            input=b"Q", timeout=5, stderr=subprocess.DEVNULL
        ).decode()
        
        if "subjectAltName" in ssl_info:
            san_line = [l for l in ssl_info.split('\n') if "subjectAltName" in l][0]
            print(f"🔒 Domínios no SSL: {san_line}")
    except Exception as e:
        print(f"⚠️ Erro no SSL: {e}")

    # 3. Whois (Registrant Info)
    try:
        whois_info = subprocess.check_output(["whois", domain], timeout=10).decode()
        useful_lines = [l for l in whois_info.split('\n') if any(k in l for k in ['Registrar', 'Org', 'Country', 'NetName'])]
        print("📄 Informações de Registro coletadas:")
        for line in useful_lines[:5]:
            print(f"   {line}")
    except Exception as e:
        print(f"⚠️ Erro no Whois: {e}")

if __name__ == '__main__':
    target = sys.argv[1] if len(sys.argv) > 1 else "example.com"
    passive_recon(target)
