#!/usr/bin/env python3
"""Обновляет data/anc-ordine-art11*.csv/json по официальной странице ANC
https://cetatenie.just.ro/ordine-articolul-1-1/ (публичный список приказов по ст. 11).

Берёт только дату, номер приказа и ссылку на PDF. Сами PDF не скачивает.
Запрос идёт с честным именем бота; robots.txt сайта такие запросы разрешает.
Если сайт не отвечает — ничего не меняет и выходит без ошибки (предупреждение в логе).
Если формат страницы изменился — ничего не меняет и завершается с ошибкой.
Запуск с уже скачанной страницей: python3 scripts/update_anc.py --from-file ordine11.html
"""
import csv, datetime, html, json, os, re, sys, urllib.request

URL = "https://cetatenie.just.ro/ordine-articolul-1-1/"
UA = "grazhdanstvo-rumynii-data-bot/1.0 (+https://github.com/denis-sokhor/grazhdanstvo-rumynii)"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
LAST_N = 30


def fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def parse(page):
    rows = []
    for li in re.findall(r"<li>(.*?)</li>", page, re.S):
        if "Data de" not in li:
            continue
        d = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", li)
        if not d:
            continue
        try:
            date = datetime.date(int(d.group(3)), int(d.group(2)), int(d.group(1)))
        except ValueError:  # опечатка в дате на сайте ANC — пропускаем строку
            continue
        links = re.findall(r'<a [^>]*href="([^"]+\.pdf)"[^>]*>(.*?)</a>', li, re.S)
        for href, txt in links:
            num = re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]+>", "", txt)))
            if not num:
                continue
            rows.append({"data": date.isoformat(), "nomer_prikaza": num, "statya": "11", "pdf": href})
    # без дублей, новые сверху
    seen, out = set(), []
    for r in sorted(rows, key=lambda r: r["data"], reverse=True):
        k = (r["data"], r["nomer_prikaza"], r["pdf"])
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main():
    # --from-file ПУТЬ: взять уже скачанную страницу (например, с Mac, где бот досье
    # каждый день сохраняет её в DosarBot/radar/data/ordine11.html)
    if len(sys.argv) > 2 and sys.argv[1] == "--from-file":
        page = open(sys.argv[2], encoding="utf-8", errors="replace").read()
    else:
        try:
            page = fetch()
        except OSError as e:  # сайт ANC не отвечает (часто не пускает серверы)
            print(f"::warning::Сайт ANC не ответил ({e}). Данные не менялись; "
                  "их обновляет запуск с компьютера (--from-file).")
            return
    rows = parse(page)
    if len(rows) < 100:
        sys.exit(f"Похоже, страница ANC изменилась: найдено только {len(rows)} приказов. Данные не трогаю.")
    os.makedirs(DATA, exist_ok=True)
    fields = ["data", "nomer_prikaza", "statya", "pdf"]
    write_csv(os.path.join(DATA, "anc-ordine-art11.csv"), rows, fields)
    write_csv(os.path.join(DATA, "anc-ordine-art11-poslednie.csv"), rows[:LAST_N], fields)
    by_year = {}
    for r in rows:
        by_year[r["data"][:4]] = by_year.get(r["data"][:4], 0) + 1
    years = [{"god": y, "prikazov_st11": n} for y, n in sorted(by_year.items(), reverse=True)]
    write_csv(os.path.join(DATA, "anc-ordine-art11-po-godam.csv"), years, ["god", "prikazov_st11"])
    with open(os.path.join(DATA, "anc-ordine-art11.json"), "w", encoding="utf-8") as f:
        json.dump({"istochnik": URL, "vsego": len(rows), "po_godam": years,
                   "poslednie": rows[:LAST_N]}, f, ensure_ascii=False, indent=1)
        f.write("\n")

    # дата «обновлено» и короткая таблица в README
    today = datetime.date.today().strftime("%d.%m.%Y")
    readme = os.path.join(ROOT, "README.md")
    txt = open(readme, encoding="utf-8").read()
    txt = re.sub(r"<!--updated-->.*?<!--/updated-->", f"<!--updated-->{today}<!--/updated-->", txt, flags=re.S)
    table = ["| Дата | Номер приказа (ст. 11) |", "|---|---|"]
    table += [f"| {datetime.date.fromisoformat(r['data']).strftime('%d.%m.%Y')} | [{r['nomer_prikaza']}]({r['pdf']}) |" for r in rows[:5]]
    txt = re.sub(r"<!--anc-->.*?<!--/anc-->", "<!--anc-->\n" + "\n".join(table) + "\n<!--/anc-->", txt, flags=re.S)
    open(readme, "w", encoding="utf-8").write(txt)
    print(f"OK: {len(rows)} приказов, последний {rows[0]['data']} {rows[0]['nomer_prikaza']}")


if __name__ == "__main__":
    main()
