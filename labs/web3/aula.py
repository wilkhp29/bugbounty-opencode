"""Treino de previsão de resultados em Solidity."""
import argparse
import datetime
import json
import random
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOG = ROOT / "historico.jsonl"
TEMAS = ["saldo de origem", "saldo de destino", "cotas inteiras", "LTV em pontos-base"]
DICAS = ["Subtraia o valor enviado.", "Some o valor recebido.",
         "Multiplique pela oferta antes de dividir pelos ativos. Descarte a fração.",
         "Multiplique a dívida por 10000 antes da divisão inteira pela garantia."]

def caso(seed):
    r = random.Random(seed)
    a, b, d, s, t, g = [r.randint(20, 200) for _ in range(6)]
    v, n = r.randint(1, a), r.randint(1, g)
    pergunta = (f"transferir({a},{b},{v}), cotas({d},{s},{t}), ltvBps({n},{g})")
    return pergunta, [a-v, b+v, d*s//t, n*10000//g]

def consultar(pergunta, dicas):
    prompt = ("Exercício teórico local. Não use ferramentas nem leia arquivos. "
              "Retorne somente um array JSON de quatro inteiros sem texto, na ordem "
              + ", ".join(TEMAS) + ". Calcule " + pergunta + ".\n" + dicas + "\n"
              + (ROOT / "src/Aula.sol").read_text())
    p = subprocess.run(["opencode","run","--standalone","--agent","Dany",prompt],
                       capture_output=True, text=True, timeout=150, check=True)
    saida = re.sub(r'\x1b\[[0-9;]*m', '', p.stdout)
    arrays = re.findall(r'\[\s*\d+(?:\s*,\s*\d+){3}\s*\]', saida)
    if len(arrays) != 1:
        raise SystemExit("Resposta fora do formato esperado. Rodada sem nota.")
    return json.loads(arrays[0])

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--rodadas", type=int, default=1, choices=range(1,11))
    parser.add_argument("--local", action="store_true", help="somente exercícios, sem consultar IA")
    args = parser.parse_args()
    inicio = args.seed if args.seed is not None else random.randrange(10**8)
    if not args.local:
        subprocess.run(["forge","test","--offline"], cwd=ROOT, check=True)
    erros = []
    if LOG.exists():
        erros = json.loads(LOG.read_text().splitlines()[-1])["erros"]
    for seed in range(inicio, inicio+args.rodadas):
        pergunta, esperado = caso(seed)
        print(seed, pergunta, flush=True)
        if args.local:
            print("Gabarito", esperado)
            continue
        dicas = "Revisão da rodada anterior: " + " ".join(DICAS[i] for i in erros) if erros else ""
        try:
            resposta = consultar(pergunta, dicas)
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
            raise SystemExit(f"Falha do OpenCode ({type(exc).__name__}). Rodada sem nota.")
        erros = [i for i in range(4) if esperado[i] != resposta[i]]
        registro = dict(data=datetime.datetime.now().astimezone().isoformat(), seed=seed,
                        problema=pergunta, dicas=dicas, resposta=resposta, esperado=esperado,
                        erros=erros, nota=100-25*len(erros))
        with LOG.open("a") as f:
            print(json.dumps(registro, ensure_ascii=False), file=f)
        print("Dany", resposta, "Gabarito", esperado, "Nota", registro["nota"], flush=True)
        for i in erros:
            print(TEMAS[i], DICAS[i])

if __name__ == "__main__":
    main()
