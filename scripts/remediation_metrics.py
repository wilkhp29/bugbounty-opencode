"""Indicadores agregados de decisões humanas no caderno local."""
from collections import Counter
from datetime import date
import json
import re

OUTCOMES = ("aceito", "falso_positivo", "duplicado", "inconclusivo", "pendente")
PREFIX = "correcao/"
EXAMPLE = dict(decisao="aceito", abertura="2026-01-02", correcao="2026-01-05",
               verificacao="2026-01-06", revisao="REV-01", evidencia="DOC-01",
               referencia_correcao="DOC-02", comprovante="DOC-03")


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Campo repetido")
    return result


def parse(body):
    try:
        row = json.loads(body, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise ValueError("JSON de correção inválido") from None
    if not isinstance(row, dict) or set(row) != set(EXAMPLE) or row["decisao"] not in OUTCOMES:
        raise ValueError("Confira os campos e a decisão no modelo de correção")
    for key in ("revisao", "evidencia", "referencia_correcao", "comprovante"):
        ref = row[key]
        if ref is not None and (not isinstance(ref, str) or not re.fullmatch("[A-Z]{2,8}-[0-9]{1,12}", ref)):
            raise ValueError("Use referências opacas como DOC-01")
    if row["decisao"] != "pendente" and not row["revisao"]:
        raise ValueError("Decisão sem referência de revisão")
    if row["decisao"] == "aceito" and not row["evidencia"]:
        raise ValueError("Aceite sem referência de evidência")
    for key in ("abertura", "correcao", "verificacao"):
        value = row[key]
        if value is not None:
            try:
                day = date.fromisoformat(value)
            except (ValueError, TypeError):
                raise ValueError("Data inválida") from None
            if day.isoformat() != value or day > date.today():
                raise ValueError("Use uma data realizada em AAAA-MM-DD")
            row[key] = day
    start, fixed, verified = (row[k] for k in ("abertura", "correcao", "verificacao"))
    if not start or (fixed and (fixed < start or row["decisao"] != "aceito")):
        raise ValueError("Abertura ou correção incompatível com a decisão")
    if verified and (not fixed or verified < fixed):
        raise ValueError("Verificação exige correção anterior ou no mesmo dia")
    if bool(fixed) != bool(row["referencia_correcao"]) or bool(verified) != bool(row["comprovante"]):
        raise ValueError("Cada data de correção e verificação exige a respectiva referência")
    return row


def percent(n, total):
    return round(n * 100 / total, 2) if total else None


def summarize(bodies):
    counts = Counter()
    durations = []
    verified = 0
    for body in bodies:
        row = parse(body)
        counts[row["decisao"]] += 1
        if row["correcao"]:
            durations.append((row["correcao"] - row["abertura"]).days)
        verified += int(row["verificacao"] is not None)
    total = sum(counts.values())
    fixed = len(durations)
    return dict(total=total, decisoes={k: dict(n=counts[k], percentual=percent(counts[k], total))
                                      for k in OUTCOMES},
                aguardando_correcao=counts["aceito"]-fixed, corrigidos=fixed,
                media_dias_ate_correcao=round(sum(durations)/fixed, 2) if fixed else None,
                aguardando_verificacao=fixed-verified, verificados=verified,
                percentual_verificado=percent(verified, fixed))
