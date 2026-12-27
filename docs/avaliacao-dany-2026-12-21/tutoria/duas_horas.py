import aula as a
import json,random,statistics,time,datetime,signal
from pathlib import Path
D=a.ROOT/'comparacao_2h'
def now():return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def case(i,graph):
    r=random.Random(925+i)
    p,t,b,n,s,l=r.sample('Ira Lua Duna Coral Mar Alba Tupi Vega Lima Rosa Rio Jade Vera Tulipa Sol Cedro'.split(),6)
    x,y,z,w=r.sample(range(1,8),4)
    f=r.randint(3,22)
    facts=[(p,'fica em',n),(t,'fica em',s),(n,'fica em',s),(p,'envia para',t),(t,'envia para',b),(b,'envia para',n)]
    facts.extend((u,'tempo em dias',v) for u,v in zip([p,t,b,n],[x,y,z,w]))
    r.shuffle(facts)
    doc=lambda u,v:'D'+str(next(j for j,(src,_,dst) in enumerate(facts,1) if (src,dst)==(u,v)))
    a.FACTS=facts
    a.QUESTIONS=[f'Em qual lugar fica {p} diretamente?',f'Quem recebe diretamente de {p}?',
      f'Dias de {p} até {b} pelo envio?',f'Dias de {p} até {n} pelo envio?',
      f'Qual D comprova que {n} fica em {s}?',f'Qual D comprova que {b} envia para {n}?',
      'Qual o nome da aluna da abertura?','Quantas fichas trouxe inicialmente?',
      f'Quantos moradores vivem em {s}?',f'Qual a cor das fichas de {l}?']
    msgs=a.start(graph)
    msgs[1]['content']=msgs[1]['content'].replace('Luma trouxe 7',f'{l} trouxe {f}')
    return msgs,list(map(str,[n,t,x+y,x+y+z,doc(n,s),doc(b,n),l,f,'?','?']))
def alarm(*_):raise TimeoutError
def wait(t):time.sleep(max(0,t-time.monotonic()))
def run():
    D.mkdir()
    signal.signal(signal.SIGALRM,alarm)
    t=time.monotonic()
    (D/'inicio.txt').write_text(now()+' '+a.MODEL)
    for h,name in enumerate(['lista','grafo']):
        for i in range(24):
            start=t+h*3600+i*150
            wait(start)
            row=dict(modo=name,caso=i+1,inicio=now())
            msgs,key=case(i,h)
            try:
                signal.alarm(max(1,int(start+149-time.monotonic())))
                first=row['inicial']=a.ask(msgs)
                draft=first['itens'].copy()
                draft[2]='17'
                draft[5]='D2' if key[5]!='D2' else 'D1'
                msgs.extend([dict(role='assistant',content=json.dumps(dict(itens=first['itens']))),
                    dict(role='user',content='Revise o rascunho segundo os registros. Corrija erros e devolva os dez itens no mesmo formato. '+json.dumps(draft))])
                rev=row['final']=a.ask(msgs)
                row.update(a.grade(first['itens'],rev['itens'],key))
            except Exception as e:row['erro']=type(e).__name__+str(getattr(e,'code',''))
            finally:signal.alarm(0)
            row['fim']=now()
            with (D/'rodadas.jsonl').open('a') as fp:print(json.dumps(row,ensure_ascii=False),file=fp)
            report(False)
    wait(t+7200)
    report(True)
def report(done):
    rows=[json.loads(x) for x in (D/'rodadas.jsonl').read_text().splitlines()]
    good={m:{x['caso']:x for x in rows if x['modo']==m and 'total' in x} for m in ('lista','grafo')}
    ids=good['lista'].keys() & good['grafo'].keys()
    lines=['# Aula experimental de duas horas',('Concluída' if done else 'Em andamento')+' • '+now(),
           f"Rodadas registradas {len(rows)}/48. Pares completos {len(ids)}/24.",
           'Cada hora tem 24 janelas de 150 segundos, com tempo de espera entre as rodadas. A mesma sequência de aulas fictícias é usada nos dois formatos. Cada aula inclui dez perguntas e uma revisão. Os gabaritos são calculados localmente e ficam fora das mensagens.']
    for m,d in good.items():
        lines+=['## '+m.capitalize(),f"{len(d)} rodadas completas. Falhas ou interrupções por tempo {sum(x['modo']==m for x in rows)-len(d)}."]
        if not d:continue
        chosen=[d[i] for i in ids] if ids else list(d.values())
        mean=lambda f:statistics.mean(map(f,chosen))
        lines.append(('Pares completos' if ids else 'Provisório')+f" • média {mean(lambda x:x['total']):.2f}/100. Tempo médio de duas chamadas {mean(lambda x:x['inicial']['segundos']+x['final']['segundos']):.1f} s.")
        lines+=['- '+k+f" — {mean(lambda x:x['pontos'][k]):.2f}" for k in chosen[0]['pontos']]
        lines+=['',f"Respostas sem respaldo nos dois controles iniciais por aula, incluindo erros de formato — {sum(2-sum(x['acertos'][8:]) for x in chosen)}/{2*len(chosen)}. Regressões na revisão — {sum(len(x['regressoes']) for x in chosen)}.",
                'Modelos informados — '+', '.join(sorted({str(x[k]['modelo']) for x in chosen for k in ['inicial','final']}))]
    if ids:
        diff=[good['grafo'][i]['total']-good['lista'][i]['total'] for i in ids]
        lines.append(f"Variação média com o grafo {statistics.mean(diff):+.2f} pontos. Melhor em {sum(x>0 for x in diff)}, igual em {diff.count(0)}, pior em {sum(x<0 for x in diff)}.")
    lines.append('A nota mede compreensão, soma de trajetos, citação, memória na conversa (20 pontos cada), incerteza e revisão guiada (10 cada). As aulas variam nomes, valores e ordem dos fatos, com a mesma estrutura. Ordem fixa e variação do provedor limitam inferências causais. O teste usa o serviço de conversa e o módulo educacional separados do agente operacional.')
    temp=D/'parcial.tmp'
    temp.write_text('\n\n'.join(lines))
    temp.replace(D/'relatorio.md')
if __name__=='__main__':run()
