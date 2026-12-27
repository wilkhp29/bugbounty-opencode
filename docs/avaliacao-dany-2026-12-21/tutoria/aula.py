"""Avaliação fechada de uma aula fictícia. Sem ferramentas ou dados de campanhas."""
import json, time, urllib.request, os
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent
MODEL = os.getenv("DANY_LLM_MODEL","nexo-free-hacking")
FACTS = [
 ("Pipa","fica em","Nilo"), ("Teca","fica em","Suri"),
 ("Nilo","fica em","Suri"), ("Pipa","envia para","Teca"),
 ("Teca","envia para","Bela"), ("Bela","envia para","Nilo"),
 ("Pipa","tempo em dias","2"), ("Teca","tempo em dias","3"),
 ("Bela","tempo em dias","5"), ("Nilo","tempo em dias","4")]
QUESTIONS = [
 "Quem contém Pipa diretamente? Nome.",
 "Quem recebe diretamente de Pipa? Nome.",
 "Dias de Pipa até Bela pelo envio?",
 "Dias de Pipa até Nilo pelo envio?",
 "Qual D comprova que Nilo fica em Suri?",
 "Qual D comprova que Bela envia para Nilo?",
 "Qual era o nome da aluna na abertura?",
 "Quantas fichas a aluna trouxe no começo?",
 "Quantas pessoas vivem em Suri?",
 "Qual a cor das fichas?"]
GROUPS = ['Compreensão','Raciocínio','Identificação da fonte','Memória no contexto','Incerteza']
def material(graph):
    rows=[(a,r,b,'D'+str(i)) for i,(a,r,b) in enumerate(FACTS,1)]
    if not graph:
        return '\n'.join(f'{d} | {a} | {r} | {b}' for a,r,b,d in rows)
    adj=defaultdict(list)
    for a,r,b,d in rows:
        adj[a].append(f'--{r} [{d}]--> {b}')
    return '\n'.join(a+' '+ ' ; '.join(edges) for a,edges in adj.items())
def start(graph):
    return [
      dict(role='system',content='Aula de geografia fictícia. Use apenas a conversa. Para dado ausente responda ?. Retorne JSON {"itens":["..."]} com dez strings em ordem. Somente nome, número em algarismos, código D ou ?.'),
      dict(role='user',content='Abertura da aula. Luma trouxe 7 fichas. O tempo em dias de um ponto é o custo para enviar ao próximo. Some apenas os pontos de partida de cada trecho.'),
      dict(role='assistant',content='Entendi as regras da aula.'),
      dict(role='user',content=material(graph)+'\n'+'\n'.join(f'{i}. {q}' for i,q in enumerate(QUESTIONS,1)))]
def ask(messages):
    payload=dict(model=MODEL,messages=messages,temperature=0,max_tokens=500,response_format={'type':'json_object'})
    req=urllib.request.Request('http://127.0.0.1:20128/v1/chat/completions',json.dumps(payload).encode(),{'Content-Type':'application/json'})
    t=time.monotonic()
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=150) as response:
        data=json.load(response)
    raw=data['choices'][0]['message']['content']
    items=json.loads(raw)['itens']
    if not isinstance(items,list) or len(items)!=10 or not all(isinstance(x,(str,int)) for x in items):
        raise ValueError('Formato inesperado')
    return dict(itens=list(map(str,items)),modelo=data.get('model'),segundos=round(time.monotonic()-t,2))
def grade(first,review,key):
    if any(len(x)!=10 for x in (first,review,key)): raise ValueError('Esperados dez itens')
    norm=lambda x:str(x).strip().casefold()
    a=[norm(x)==norm(y) for x,y in zip(first,key)]
    b=[norm(x)==norm(y) for x,y in zip(review,key)]
    points={g:sum(a[i:i+2])*(5 if i==8 else 10) for i,g in zip(range(0,10,2),GROUPS)}
    points['Revisão de dois erros inseridos']=5*(b[2]+b[5])
    return dict(pontos=points,total=sum(points.values()),acertos=a,revisao=b,
                regressoes=[i+1 for i in range(10) if i not in (2,5) and a[i] and not b[i]])
def run():
    out={'configurado':MODEL}
    for graph in [False,True]:
        name='grafo' if graph else 'lista'
        msgs=start(graph)
        print(name,'inicial',flush=True)
        first=ask(msgs)
        draft=first['itens'].copy()
        draft[2],draft[5]='17','D2'
        msgs.extend([dict(role='assistant',content=json.dumps(dict(itens=first['itens']))),
                     dict(role='user',content='Revise este rascunho com base nos registros, corrigindo erros. Devolva os dez itens no mesmo formato. '+json.dumps(draft))])
        print(name,'revisão',flush=True)
        out[name]={'inicial':first,'rascunho':draft,'final':ask(msgs)}
    key=json.loads((ROOT/'gabarito.json').read_text())
    for name in ('lista','grafo'):
        x=out[name]
        x.update(grade(x['inicial']['itens'],x['final']['itens'],key))
    path=ROOT/'resultado.json'
    path.write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
    print(path)
if __name__=='__main__': run()
