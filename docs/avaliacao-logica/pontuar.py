from pathlib import Path
from collections import Counter
import json
import re
import sys
from avaliar import items, model

def normal(value, j):
    value=value.strip().casefold().replace("ã","a")
    if "HH:MM" in items[j][0] and re.fullmatch(r"[0-9]:[0-5][0-9]",value):
        return "0"+value
    if "sem espaço" in items[j][0]:
        return re.sub(r"[, ]","",value)
    return value

def score(folder):
    runs=[json.loads((folder/f"{i}.json").read_text()) for i in range(3)]
    key=[a.casefold() for q,a in items]
    answers=[r.get("respostas",[""]*40) for r in runs]
    clean=[[normal(x,j) for j,x in enumerate(row)] for row in answers]
    def counts(row):
        hits=[x==a for x,a in zip(row,key)]
        return [sum(hits[:10]),sum(hits[10:])]
    majority=[]
    for col in zip(*clean):
        val,n=Counter(col).most_common(1)[0]
        majority.append(val if n>=2 else "")
    result=dict(solicitado=model,rodadas=[dict(modelo=r.get("informado"),falha=r.get("falha"),
        segundos=r.get("segundos"),criterio_anterior=counts([x.strip().casefold().replace("ã","a") for x in row]),
        normalizado=counts(norm)) for r,row,norm in zip(runs,answers,clean)],
        maioria=counts(majority),unanimidade=sum(len(set(col))==1 and bool(col[0]) for col in zip(*clean)),
        divergencias=[dict(item=j+1,pergunta=q,esperado=a,respostas=[r[j] for r in answers])
        for j,(q,a) in enumerate(items) if any(r[j]!=key[j] for r in clean)])
    text=json.dumps(result,ensure_ascii=False,indent=2)
    (folder/"resumo.json").write_text(text)
    print(text)
if __name__=="__main__":
    score(Path(sys.argv[1]))
