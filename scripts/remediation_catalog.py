"""Fichas de remediação versionadas no caderno local."""
from datetime import date
import json
import re
from urllib.parse import urlsplit

from remediation_metrics import unique, percent

PREFIX = "boletim/"
FIELDS = set("cve cwe produto correcao boletim patch consulta parecer revisao".split())


def parse(title, body):
    data = json.loads(body, object_pairs_hook=unique)
    if not isinstance(data, dict) or set(data) != FIELDS:
        raise ValueError("Campos incompatíveis com a ficha de remediação")
    for key in FIELDS:
        value = data[key]
        if key in ("patch", "revisao") and value is None:
            continue
        if not isinstance(value, str) or not value.isprintable() or not value.strip() or len(value) > 1024:
            raise ValueError("Campo inválido na ficha de remediação")
    if not re.fullmatch(r"CVE-[0-9]{4}-[0-9]{4,}", data["cve"]) or title != PREFIX + data["cve"]:
        raise ValueError("CVE incompatível com o título")
    if not re.fullmatch(r"CWE-[1-9][0-9]*", data["cwe"]):
        raise ValueError("CWE inválida")
    for key in ("boletim", "patch"):
        if data[key] is None:
            continue
        url = urlsplit(data[key])
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or url.query or url.fragment or not re.fullmatch(r"[A-Za-z0-9.-]+", url.netloc)):
            raise ValueError("Use endereço HTTPS sem credenciais, consulta ou fragmento")
    try:
        day = date.fromisoformat(data["consulta"])
    except ValueError:
        raise ValueError("Data de consulta inválida") from None
    if day.isoformat() != data["consulta"] or day > date.today():
        raise ValueError("Data de consulta inválida ou futura")
    if data["parecer"] not in ("pendente", "aprovada", "rejeitada"):
        raise ValueError("Parecer inválido")
    if data["parecer"] == "pendente":
        if data["revisao"] is not None:
            raise ValueError("Ficha pendente deve usar revisão nula")
    elif not re.fullmatch(r"REV-[0-9]{1,12}", data["revisao"] or ""):
        raise ValueError("Informe a referência da revisão humana")
    return data


def catalog(db, checked, cwe=None):
    if cwe and not re.fullmatch(r"CWE-[1-9][0-9]*", cwe):
        raise ValueError("Filtro CWE inválido")
    rows = db.execute("""SELECT title,revision,body,checksum FROM notes
        JOIN (SELECT title,max(revision) AS revision FROM notes
              WHERE title GLOB 'boletim/*' GROUP BY title)
        USING(title,revision) ORDER BY title""")
    items = []
    for row in rows:
        data = parse(row[0], checked(row))
        if not cwe or data["cwe"] == cwe:
            items.append(dict(versao=row[1], **data))
    reviewed = sum(i["parecer"] != "pendente" for i in items)
    approved = sum(i["parecer"] == "aprovada" for i in items)
    return dict(total=len(items), revisadas=reviewed, aprovadas=approved,
                percentual_aprovado_entre_revisadas=percent(approved, reviewed),
                fichas=items)


def plan(items, raw, max_days=None):
    """Resolve only explicitly supplied IDs against reviewed local records."""
    if max_days is not None and max_days < 0:
        raise ValueError("Validade deve ser não negativa")
    if len(raw) > 65536:
        raise ValueError("Lista maior que 64 KiB")
    ids = [line.strip().upper() for line in raw.decode("utf-8").splitlines() if line.strip()]
    if not ids or any(not re.fullmatch(r"CVE-[0-9]{4}-[0-9]{4,}", key) for key in ids):
        raise ValueError("Informe um identificador CVE por linha, sem outros dados")
    index = {row["cve"]: row for row in items}
    approved, pending = [], []
    unique_ids = dict.fromkeys(ids)
    for key in unique_ids:
        row = index.get(key)
        if row is None:
            pending.append(dict(cve=key, motivo="sem_ficha"))
            continue
        age = (date.today() - date.fromisoformat(row["consulta"])).days
        reason = row["parecer"]
        if reason == "aprovada" and max_days is not None and age > max_days:
            reason = "revisar_data"
        if reason != "aprovada":
            pending.append(dict(cve=key, motivo=reason, versao=row["versao"]))
            continue
        approved.append(dict(row, dias_desde_consulta=age))
    return dict(recebidas=len(ids), unicas=len(unique_ids),
                repetidas=len(ids)-len(unique_ids), validade_dias=max_days,
                recomendacoes=approved, pendencias=pending)
