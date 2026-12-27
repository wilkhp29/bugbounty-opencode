import json, http.client, time
from pathlib import Path
cases=[
("Uma oficina abre às 8h. Pintura dura 40min. Secagem começa após pintura e dura 25min. A moldura feita em paralelo desde 8h leva 80min. Montagem exige moldura e secagem e dura 15min. Término mais cedo HH:MM?", "09:35"),
("Para 3 caixas preciso de 2 rolos. Cada lote de 4 rolos exige 3 fichas. Só compro lotes inteiros. Quantas fichas para 21 caixas?", "12"),
("Se chove, a praça fecha. Se fecha, não há feira. Houve feira. Choveu? sim ou nao", "nao"),
("Um número inteiro positivo menor que 40 deixa resto 2 por 5 e resto 3 por 7. Qual?", "17"),
("Cada aluno escolheu uma só cor. Rui escolheu verde e Rui escolheu azul na mesma escolha. Dados consistentes? sim ou nao","nao"),
("Uma única caixa tem massa de 2kg e de 2000g na mesma medição. Dados consistentes? sim ou nao","sim"),
("Se o trem atrasar, Bia chega tarde. Bia chegou tarde. O trem atrasou? sim, nao ou incerto","incerto"),
("Três livros A B C ocupam uma fila. A vem antes de C. Quem está no meio? A, B, C ou incerto","incerto"),
("Somente uma de três causas independentes A B C ocorreu. A acende luz e toca sino. B só acende luz. C só toca sino. Luz acesa, sino sem leitura. Liste todas as causas possíveis em ordem alfabética sem espaço.","AB"),
("Quatro mesas estão em fila. L está imediatamente à esquerda de M. N está na ponta direita. O não está na ponta esquerda. Dê a ordem da esquerda à direita sem espaços.","LMON")]
model='nexo-free-hacking'
from math import ceil
import random
import re
from collections import Counter
from datetime import datetime, timezone

novas = [
("Um bolo começa às 07:48. Mistura leva 17 min, depois forno por 38 min. Fim HH:MM?", "08:43"),
("Duas tarefas começam às 11:50 e levam 28 e 42 minutos em paralelo. Após ambas, revisão de 19 min. Fim HH:MM?", "12:51"),
("Cada pasta comporta 7 folhas. Quantas pastas no mínimo para 113 folhas?", str(ceil(113/7))),
("Um ingresso custa 80, sobe 25% e cai 20%. Preço final?", str(80*125*80//10000)),
("Há 6 filas de 9 lugares e 7 lugares quebrados. Quantos utilizáveis?", str(6*9-7)),
("Oito peças por pacote, cinco pacotes por caixa. Caixas inteiras mínimas para 121 peças?", str(ceil(121/(8*5)))),
("Quantos múltiplos positivos de 6 são menores que 49?", "8"),
("Qual o menor inteiro positivo que deixa resto 1 por 4 e 2 por 5?", str(next(i for i in range(1,21) if i%4==1 and i%5==2))),
("Um elevador parte do andar 3, sobe 8, desce 6 e sobe 2. Andar final?", "7"),
("Metade de uma turma saiu. Depois saíram 4 e sobraram 11. Quantos havia inicialmente?", "30"),
("Se Lia canta, Rui dança. Se Rui dança, Ana sorri. Ana não sorriu. Lia cantou? sim, nao ou incerto","nao"),
("Se chove, encho o tanque. Não choveu. Enchi o tanque? sim, nao ou incerto","incerto"),
("Todos os quadrados do quadro são azuis. Há um quadrado. Existe azul no quadro? sim, nao ou incerto","sim"),
("Cada ficha tem uma única cor. A ficha 7 é azul e não é azul. Consistente? sim ou nao","nao"),
("Uma fita tem 1,25 m e 125 cm. Consistente? sim ou nao","sim"),
("Um único filme dura 1h45 e 115 minutos. Consistente? sim ou nao","nao"),
("Quem corre usa tênis. Ivo usa tênis. Ivo corre? sim, nao ou incerto","incerto"),
("Só há frutas maçãs ou peras na cesta. Peguei uma fruta da cesta que não era pera. Era maçã? sim ou nao","sim"),
("A é mais alto que B e C é mais alto que B. A supera C? sim, nao ou incerto","incerto"),
("Nenhum peixe do lago é vermelho. Há um peixe vermelho no lago. Consistente? sim ou nao","nao"),
("Fila ABCD. C é primeiro, B é último e A precede D. Ordem sem espaços?", "CADB"),
("Fila PQRS. Q vem logo depois de S. P é primeiro e R é segundo. Ordem sem espaços?", "PRSQ"),
("Fila WXYZ. X é último. Z fica entre W e Y, W antes de Y. Ordem sem espaços?", "WZYX"),
("Fila ABC. A antes de B. Liste todos os possíveis primeiros, em ordem alfabética sem espaços.", "AC"),
("Fila ABCD. A primeiro, D último. Quais podem ser segundos? Letras em ordem alfabética sem espaços.", "BC"),
("Uma caixa entre A B C D tem ouro. A e C estão vazias. Todas as possibilidades em ordem alfabética sem espaços.", "BD"),
("Apenas uma lâmpada entre A B C está ligada. B está apagada. Sensor de C indisponível. Liste as possíveis ligadas em ordem alfabética sem espaços.", "AC"),
("Fila ABCDE. E último, B primeiro, C logo após A e D segundo. Ordem sem espaços?", "BDACE"),
("Fila LMN. L não é primeiro, M não é último. Quem ocupa o meio? L, M, N ou incerto", "incerto"),
("Um cartão é A, B ou C. A vale 3, B vale 6, C vale 9. Valor par. Qual letra?", "B")]
items = cases + novas
roles = ["Decomponha cada problema em etapas e confira o resultado final.",
         "Resolva independentemente, verificando cada condição e unidade.",
         "Procure contraexemplos e enumere alternativas antes de decidir."]
def call(i):
    order=list(range(len(items)))
    random.Random(73+i).shuffle(order)
    questions=[items[j][0] for j in order]
    text=roles[i]+" Para filas use cada letra uma vez. Dado ausente não significa negativo. Diferencie tarefas paralelas de sequenciais. Retorne só JSON com chave respostas contendo 40 strings na ordem, sem justificativas ou unidades, horários HH:MM. "+json.dumps(questions,ensure_ascii=False)
    payload=dict(model=model,temperature=0,max_tokens=2400,response_format={'type':'json_object'},messages=[dict(role='user',content=text)])
    conn=http.client.HTTPConnection('127.0.0.1',20128,timeout=150)
    start=time.monotonic()
    try:
        conn.request('POST','/v1/chat/completions',json.dumps(payload),{'Content-Type':'application/json'})
        r=conn.getresponse()
        if r.status!=200: raise ValueError(f'HTTP {r.status}')
        data=json.load(r)
        values=json.loads(data['choices'][0]['message']['content'])['respostas']
        if not isinstance(values,list) or len(values)!=40 or any(not isinstance(x,str) or len(x)>80 for x in values):
            raise ValueError("formato")
        return dict(informado=data.get('model'),segundos=round(time.monotonic()-start,2),
                    respostas=[values[order.index(j)] for j in range(40)])
    finally:
        conn.close()

if __name__=='__main__':
    dest=Path(__file__).parent/datetime.now(timezone.utc).strftime("logica-%Y%m%dT%H%M%SZ")
    dest.mkdir()
    print(dest,flush=True)
    for i in range(3):
        try:
            result=call(i)
        except (OSError,ValueError,KeyError,IndexError,TypeError,http.client.HTTPException) as exc:
            result=dict(falha=type(exc).__name__)
        (dest/f"{i}.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
        print(i,result,flush=True)
