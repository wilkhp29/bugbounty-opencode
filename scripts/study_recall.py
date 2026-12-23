"""Fixed educational retrieval audit; no prompt generation or model grading."""
from pathlib import Path
import json
import subprocess
import re

QUESTIONS = {
    "arquitetura": {
        "arc-falha": "Como manter parte do aplicativo útil quando um serviço auxiliar fica indisponível?",
        "arc-fila": "Como absorver picos de pedidos sem saturar os consumidores?",
        "arc-circuito": "Quando interromper temporariamente as chamadas para uma dependência com falhas?",
        "arc-escala": "Como atender mais usuários adicionando réplicas em vez de aumentar uma máquina?",
        "arc-estado": "Por que evitar dados de sessão na memória de uma única instância?",
        "arc-acoplamento": "Como permitir que módulos sejam atualizados independentemente sem quebrar consumidores?",
    },
    "redes": {
        "net-dns": "Como um nome de domínio vira um endereço de rede?",
        "net-cache": "Por que uma mudança de IP demora a aparecer para alguns clientes DNS?",
        "net-tls": "Que propriedades de segurança o HTTPS oferece durante o transporte?",
        "net-http": "Qual a diferença entre o pedido HTTP e a resposta do servidor?",
        "net-idem": "O que significa dizer que uma operação HTTP é idempotente?",
        "net-status": "Como distinguir uma resposta 401 de uma 403?",
    },
    "engenharia": {
        "sql": "Como separar os valores digitados do código de uma consulta SQL?",
        "logs": "Quais dados privados devem ficar fora dos registros da aplicação?",
        "eng-input": "Como uma reserva pode ter datas bem formatadas e ainda assim ser inválida?",
        "eng-deps": "Como descobrir quais bibliotecas indiretas compõem a versão distribuída?",
        "eng-build": "Como conferir a origem e a integridade do pacote publicado?",
        "eng-ssdf": "Como incorporar requisitos de segurança ao ciclo de desenvolvimento?",
    },
    "identidade": {
        "acesso": "Autenticação e autorização são a mesma coisa?",
        "senhas": "Como armazenar senhas com salt e hash apropriado?",
        "sessao": "O que fazer com a sessão no servidor quando a pessoa sai?",
        "id-minimo": "Como restringir cada conta às permissões estritamente necessárias?",
        "id-default": "Sem uma regra explícita de autorização o acesso deve ser permitido?",
        "id-reaut": "Em que momento pedir confirmação de identidade novamente?",
    },
    "ameacas": {
        "tm-escopo": "Quais componentes entram na modelagem de ameaças e quais ficam de fora?",
        "tm-ativo": "Como escolher quais ativos precisam de proteção?",
        "tm-fluxo": "O que representar em um diagrama de fluxo de dados?",
        "tm-fronteira": "O que muda quando a informação cruza um limite de confiança?",
        "tm-risco": "Como ordenar riscos por impacto e probabilidade?",
        "tm-revisao": "Quando revisar o modelo de ameaças e verificar se os controles funcionam?",
    },
    "causa": {
        "rc-linha": "Como reconstruir a sequência temporal de um incidente?",
        "rc-hipotese": "Como distinguir uma explicação plausível de uma causa comprovada?",
        "rc-impacto": "Como medir o impacto de uma indisponibilidade para os usuários?",
        "rc-fatores": "Qual a diferença entre o gatilho e os fatores contribuintes de um incidente?",
        "rc-acao": "Como acompanhar as ações corretivas após um incidente?",
        "rc-cultura": "Como conduzir uma retrospectiva sem culpar indivíduos?",
    }
}


SCENARIOS = {
    "arquitetura": {
        "arc-fila": "Inscrições chegam mais rápido que o envio dos certificados. Como desacoplar o processamento?",
        "arc-circuito": "Um fornecedor fora do ar consome todas as conexões. Qual padrão permite reabrir aos poucos?",
    },
    "redes": {
        "net-cache": "O site mudou de servidor e parte dos visitantes ainda recebe o endereço antigo. Por quê?",
        "net-idem": "Se o cliente repetir um PUT depois de perder a resposta, o efeito pretendido muda?",
    },
    "engenharia": {
        "eng-input": "O formulário aceita o fim da hospedagem antes do início, embora o calendário esteja correto. Qual regra faltou?",
        "eng-deps": "Qual documento lista os componentes transitivos de uma entrega do software?",
    },
    "identidade": {
        "id-minimo": "Uma funcionária mudou de setor e manteve os direitos do cargo anterior. Que princípio foi esquecido?",
        "sessao": "Ao sair do aplicativo, basta apagar os dados no navegador?",
    },
    "ameacas": {
        "tm-fronteira": "O dado sai da autoridade de uma empresa e passa à de uma parceira. Onde reavaliar a confiança?",
        "tm-fluxo": "Que desenho mostra por onde passam as informações e onde são guardadas?",
    },
    "causa": {
        "rc-acao": "Como impedir que melhorias decididas na retrospectiva fiquem sem acompanhamento?",
        "rc-hipotese": "Dois eventos ocorreram juntos. Como saber se um causou o outro?",
    },
}


FINAL = {
    "arquitetura": {
        "arc-estado": "Se um nó reiniciar, como evitar que a pessoa perca a sessão mantida pela aplicação?",
        "arc-entrega": "Uma tarefa de pagamento foi entregue duas vezes. Como impedir a cobrança em dobro?",
    },
    "redes": {
        "net-tipo": "Recebi uma página HTML em vez do JSON esperado apesar do código 200. O que devo conferir?",
        "net-safe": "Quero obter apenas cabeçalhos sem receber o corpo de uma página. Que método tem essa semântica?",
    },
    "engenharia": {
        "eng-regressao": "Como evitar que um defeito já corrigido volte em uma nova versão?",
        "eng-log": "Como relacionar os eventos de uma mesma requisição sem copiar o nome do cliente?",
    },
    "identidade": {
        "id-mfa": "Duas senhas diferentes contam como dois fatores independentes?",
        "id-tempo": "Um usuário ativo o dia inteiro deveria manter a sessão para sempre?",
    },
    "ameacas": {
        "tm-resposta": "Quem deve aprovar uma decisão de aceitar um risco que ainda existe?",
        "tm-objetivo": "Quais são as quatro perguntas centrais de uma discussão sobre ameaças?",
    },
    "causa": {
        "rc-deteccao": "Por que a equipe percebeu a interrupção bem depois do primeiro sintoma?",
        "rc-mitigacao": "O serviço voltou após desfazer a última atualização. Isso demonstra que a causa foi corrigida definitivamente?",
    },
}


def audit(questions):
    root = Path(__file__).resolve().parents[1]
    report = {}
    for area, cases in questions.items():
        ranks = {}
        for expected, question in cases.items():
            output = subprocess.check_output(
                [str(root/"scripts/dany-rag.sh"), "study", "recall", question],
                cwd=root, text=True, timeout=65)
            ids = re.findall(r"^\[([a-z0-9-]+)\]", json.loads(output)["context"], re.M)
            ranks[expected] = ids.index(expected)+1 if expected in ids else 0
        report[area] = ranks
        print(json.dumps({area:ranks}), flush=True)
    return report


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--scenarios", action="store_true")
    group.add_argument("--final", action="store_true")
    args = parser.parse_args()
    scores = audit(FINAL if args.final else SCENARIOS if args.scenarios else QUESTIONS)
    ranks = [rank for group in scores.values() for rank in group.values()]
    print(json.dumps({"samples":len(ranks), "top1":ranks.count(1),
                      "top3":sum(0 < r <= 3 for r in ranks)}))
