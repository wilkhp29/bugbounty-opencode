"""Local study tracker. Only sync opens the public index, in a fresh browser profile."""
import argparse
from datetime import date, timedelta
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import os
import re

INDEX = "https://portswigger.net/web-security/all-labs"
LEVELS = ("APPRENTICE", "PRACTITIONER", "EXPERT")


def catalog():
    from bs4 import BeautifulSoup
    with tempfile.TemporaryDirectory() as folder:
        raw = subprocess.check_output([
            "chromium", "--headless", "--user-data-dir=" + folder, "--disable-gpu",
            "--virtual-time-budget=15000", "--dump-dom", INDEX,
        ], stderr=subprocess.DEVNULL, timeout=60)
    soup = BeautifulSoup(raw, "html.parser")
    labs = {}
    section = None
    for node in soup.select("#all-labs h2, #all-labs .widgetcontainer-lab-link"):
        if node.name == "h2":
            section = node.get_text(" ", strip=True)
            continue
        key = node.get("id", "")
        link = node.select_one("a[href]")
        badge = node.select_one(".flex-columns span")
        if not section or not re.fullmatch("[a-f0-9]{64}", key) or not link or not badge:
            raise ValueError("Catálogo incompleto")
        level = badge.get_text(strip=True).upper()
        if level not in LEVELS or not link["href"].startswith("/web-security/"):
            raise ValueError("Formato de catálogo inesperado")
        labs[key] = (key, section, level, link.get_text(" ", strip=True))
    if not labs or soup.select_one("#all-labs [widget-lab-id]"):
        raise ValueError("Catálogo não carregado por completo")
    return list(labs.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["sync","status","next","list","attempt","done","review","again","undo"])
    parser.add_argument("id", nargs="?", type=int)
    parser.add_argument("--topic", default="")
    parser.add_argument("--level", type=str.upper, choices=LEVELS)
    args = parser.parse_args()
    os.umask(0o077)
    folder = Path.home()/".local/share/dany"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(folder/"academy.sqlite3")
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS labs(
            id INTEGER PRIMARY KEY, uid TEXT UNIQUE NOT NULL, topic TEXT, level TEXT, title TEXT);
        CREATE TABLE IF NOT EXISTS history(
            seq INTEGER PRIMARY KEY, lab INTEGER, action TEXT, day TEXT);
        CREATE INDEX IF NOT EXISTS by_lab ON history(lab,seq);
    """)
    if args.action == "sync":
        labs = catalog()
        if len(labs) < db.execute("SELECT count(*) FROM labs").fetchone()[0]:
            raise ValueError("Índice menor que o catálogo local. Mantida a versão anterior.")
        with db:
            db.executemany("""INSERT INTO labs(uid,topic,level,title) VALUES(?,?,?,?)
                ON CONFLICT(uid) DO UPDATE SET topic=excluded.topic,
                level=excluded.level,title=excluded.title""", labs)
        print(f"{len(labs)} laboratórios únicos importados de {INDEX}")
        return
    today = date.today()
    records = {}
    for row in db.execute("SELECT * FROM labs ORDER BY id"):
        records[row["id"]] = dict(row, attempts=0, done=False, streak=0, due=None)
    if not records:
        raise ValueError("Execute sync primeiro.")
    for event in db.execute("SELECT * FROM history ORDER BY seq"):
        item = records[event["lab"]]
        action = event["action"]
        when = date.fromisoformat(event["day"])
        if action in ("attempt", "done"):
            item["attempts"] += 1
        if action == "done":
            item["done"] = True
        if action == "review":
            item["streak"] = min(3, item["streak"] + 1)
        else:
            item["streak"] = 0
        item["due"] = when + timedelta(days=(1,3,7,14)[item["streak"]])
    if args.action in ("attempt","done","again","review","undo"):
        if args.id not in records:
            parser.error("Informe o número local exibido em list.")
        item = records[args.id]
        if args.action != "undo" and (args.action in ("review","again")) != item["done"]:
            parser.error("Use attempt/done antes de concluir e review/again depois.")
        with db:
            if args.action == "undo":
                removed = db.execute("DELETE FROM history WHERE seq=(SELECT max(seq) FROM history WHERE lab=?)",(args.id,))
                if not removed.rowcount:
                    raise ValueError("Nada para desfazer")
            else:
                db.execute("INSERT INTO history(lab,action,day) VALUES(?,?,?)",
                           (args.id,args.action,today.isoformat()))
        print(f"Registro local atualizado: {args.id} · {args.action}")
        return
    items = [v for v in records.values() if args.topic.casefold() in v["topic"].casefold()
             and (not args.level or v["level"] == args.level)]
    if not items:
        print("Nenhum item para esse filtro.")
        return
    if args.action == "status":
        for topic in dict.fromkeys(i["topic"] for i in items):
            group = [i for i in items if i["topic"]==topic]
            print(f"{sum(i['done'] for i in group):3}/{len(group):<3} {topic}")
        print(f"Conclusões informadas: {sum(i['done'] for i in items)}/{len(items)} · "
              f"Tentativas: {sum(i['attempts'] for i in items)} · "
              f"Revisões devidas: {sum(i['done'] and i['due']<=today for i in items)}")
        return
    if args.action == "next":
        items = [i for i in items if not i["due"] or i["due"] <= today]
        items.sort(key=lambda i: (i["due"] or date.max, -i["attempts"], LEVELS.index(i["level"])))
        items = items[:1]
        if not items:
            print("Nenhuma atividade pendente para hoje.")
    for item in items:
        print(f"{item['id']:03} · {item['level']} · {item['topic']} · {item['title']} · "
              f"{'concluído' if item['done'] else 'pendente'} · tentativas {item['attempts']} · "
              f"revisão {item['due'] or '-'}")
    if args.action == "next" and items:
        print("Revisão: explique a causa, a evidência que sustenta a conclusão e uma medida preventiva.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, sqlite3.Error, OSError, subprocess.SubprocessError, ImportError) as exc:
        raise SystemExit(f"Academy: {exc}") from None
