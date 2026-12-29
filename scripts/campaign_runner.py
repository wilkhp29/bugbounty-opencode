#!/usr/bin/env python3
"""
Dany Campaign Runner - Orquestrador Autônomo
Executa o fluxo completo: Recon -> Validação -> Cadeia -> Memória
"""
import sys
import os
import subprocess
from datetime import datetime

def run_command(cmd):
    print(f"\n🚀 Executando: {' '.join(cmd)}")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Erro: {e.stderr}")
        return False

def main():
    if len(sys.argv) < 2:
        print("Uso: python3 campaign_runner.py [ALVO]")
        return

    target = sys.argv[1]
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    
    print(f"🎯 Iniciando Campanha Dany para: {target}")
    
    # 1. Recon Passivo (se necessário)
    print("\n--- FASE 1: RECON ---")
    run_command(["python3", f"{project_root}/scripts/passive_recon.py", target])
    
    # 2. Validação (Harness)
    print("\n--- FASE 2: VALIDAÇÃO ---")
    # Nota: O harness precisa de um alvo com endpoints conhecidos para ser útil aqui
    # run_command(["python3", f"{project_root}/labs/validation/test_harness.py", target])
    
    # 3. Busca de Cadeias (Simulação baseada em achados)
    print("\n--- FASE 3: ANÁLISE DE CADEIAS ---")
    run_command(["python3", f"{project_root}/offensive/validators/chain_validator.py"])
    
    # 4. Sincronização de Memória
    print("\n--- FASE 4: MEMÓRIA ---")
    run_command(["python3", f"{project_root}/scripts/sync_memory.py"])
    
    print("\n✅ Campanha finalizada. Verifique STATE/ e o caderno local.")

if __name__ == '__main__':
    main()
