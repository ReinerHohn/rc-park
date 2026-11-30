#!/usr/bin/env python3
"""befund_status.py - BEFUND-STATUSDATEI: jeder maschinelle Befund braucht binnen 24 h eine Entscheidung (30.11.2026, Selbstverbesserung).
WARUM: Nutzer 30.11. "Wenn der blinde Pruefer das findet, dann musst du doch auf den hoeren." Befund 15 (Tonnengewoelbe) blieb als "klein"
liegen, 19 Blindbefunde verteilten sich auf 5 Zweige ohne Gesamtliste. Jetzt steht jeder Befund (Blindpruefer, Abweichungsfinder, Tor)
EINMAL in tools/befunde_status.json; offen/in_arbeit laenger als FRIST_H = ROT im Schnelltest.
Entscheidung heisst: gebaut (mit Mess-Beleg vorher->nachher) oder widerlegt (mit Foto-Beleg). "in_arbeit" ist KEINE Entscheidung.
Nutzerhinweise gehoeren NICHT hierher (nur verdeckte Abnahme, Memory feedback-beobachtung-nur-als-abnahme).
Verwandt: tools/entscheidungen.py (Register fuer Grundsatzentscheidungen), tools/abweichungsfinder.py (Quelle), tools/bauweise_bilanz.py,
  .claude/hooks/agenten_waechter.py (Agentenauftrag nennt Quelle + Befund-ID).
  python3 -I tools/befund_status.py liste [--alle]
  python3 -I tools/befund_status.py neu --quelle blindpruefer --objekt schwabentor-1122 --text "..." [--id B19]
  python3 -I tools/befund_status.py setzen <id> --status gebaut|widerlegt|in_arbeit|offen --beleg "<pfad/zahl/commit>"
  python3 -I tools/befund_status.py --pruefen      rc 0 ok, 1 = Befund(e) ueber Frist ohne Entscheidung, 2 = Datei fehlerhaft
"""
import os, sys, json, argparse, datetime as dt

DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "befunde_status.json")
FRIST_H = 24
STATUS = ("offen", "in_arbeit", "gebaut", "widerlegt")
ENTSCHIEDEN = ("gebaut", "widerlegt")
QUELLEN = ("blindpruefer", "abweichungsfinder", "tor", "bauweise_bilanz", "kette", "test")


def _pfad():
    return os.environ.get("RCPARK_BEFUNDE") or DATEI


def laden(pfad=None):
    p = pfad or _pfad()
    if not os.path.exists(p):
        return {"frist_h": FRIST_H, "befunde": []}
    return json.load(open(p, encoding="utf-8"))


def speichern(d, pfad=None):
    p = pfad or _pfad()
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(p + ".tmp", p)


def jetzt():
    return dt.datetime.now().astimezone().isoformat(timespec="minutes")


def fehler_der_datei(d):
    f = []
    ids = set()
    for b in d.get("befunde", []):
        i = b.get("id")
        if not i or i in ids:
            f.append(f"ID fehlt/doppelt: {i}")
        ids.add(i)
        if b.get("status") not in STATUS:
            f.append(f"{i}: Status {b.get('status')!r} unbekannt")
        if b.get("quelle") not in QUELLEN:
            f.append(f"{i}: Quelle {b.get('quelle')!r} nicht maschinell ({'/'.join(QUELLEN)})")
        if b.get("status") in ENTSCHIEDEN and not (b.get("beleg") or "").strip():
            f.append(f"{i}: Status {b['status']} ohne Beleg")
        try:
            dt.datetime.fromisoformat(b.get("erstellt", ""))
        except Exception:
            f.append(f"{i}: erstellt {b.get('erstellt')!r} kein ISO-Datum")
    return f


def ueberfaellig(d, zeit=None):
    zeit = zeit or dt.datetime.now().astimezone()
    frist = dt.timedelta(hours=d.get("frist_h", FRIST_H))
    aus = []
    for b in d.get("befunde", []):
        if b.get("status") in ENTSCHIEDEN:
            continue
        try:
            t = dt.datetime.fromisoformat(b["erstellt"])
        except Exception:
            continue
        if t.tzinfo is None:
            t = t.astimezone()
        if zeit - t > frist:
            aus.append((b, (zeit - t).total_seconds() / 3600))
    return aus


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("befehl", nargs="?", default="liste", choices=("liste", "neu", "setzen"))
    ap.add_argument("id", nargs="?")
    ap.add_argument("--pruefen", action="store_true")
    ap.add_argument("--alle", action="store_true")
    ap.add_argument("--quelle"); ap.add_argument("--objekt"); ap.add_argument("--text")
    ap.add_argument("--status"); ap.add_argument("--beleg", default="")
    ap.add_argument("--id", dest="id_opt", help="ID fuer 'neu' (sonst automatisch)")
    a = ap.parse_args(argv)
    a.id = a.id or a.id_opt
    d = laden()
    if a.pruefen:
        f = fehler_der_datei(d)
        if f:
            print("BEFUNDE DATEI FEHLERHAFT:\n  " + "\n  ".join(f)); return 2
        u = ueberfaellig(d)
        n_off = sum(b["status"] not in ENTSCHIEDEN for b in d["befunde"])
        if u:
            print(f"BEFUNDE ROT: {len(u)} ueber {d.get('frist_h', FRIST_H)} h ohne Entscheidung (gebaut+Beleg oder widerlegt+Foto):")
            for b, h in u:
                print(f"  {b['id']} [{b['status']}, {h:.0f} h, {b['quelle']}] {b['text'][:110]}")
            return 1
        print(f"BEFUNDE OK: {len(d['befunde'])} Befunde, {n_off} offen/in_arbeit innerhalb der Frist")
        return 0
    if a.befehl == "neu":
        if a.quelle not in QUELLEN or not a.text:
            print(f"--quelle ({'/'.join(QUELLEN)}) und --text noetig; Nutzerhinweise gehoeren in die verdeckte Abnahme"); return 2
        i = a.id or f"{a.quelle[:3].upper()}{len(d['befunde']) + 1}"
        d["befunde"].append({"id": i, "quelle": a.quelle, "objekt": a.objekt or "", "text": a.text,
                             "erstellt": jetzt(), "status": "offen", "beleg": "", "verlauf": []})
        speichern(d); print("neu", i); return 0
    if a.befehl == "setzen":
        b = next((x for x in d["befunde"] if x["id"] == a.id), None)
        if b is None or a.status not in STATUS:
            print("ID unbekannt oder --status falsch"); return 2
        if a.status in ENTSCHIEDEN and not a.beleg.strip():
            print(f"{a.status} nur mit --beleg (Messung vorher->nachher bzw. Foto)"); return 2
        b.setdefault("verlauf", []).append(f"{jetzt()} {b['status']}->{a.status} {a.beleg}".strip())
        b["status"], b["beleg"] = a.status, a.beleg or b.get("beleg", "")
        speichern(d); print(a.id, "->", a.status); return 0
    for b in d["befunde"]:
        if a.alle or b["status"] not in ENTSCHIEDEN:
            print(f"{b['id']:6} {b['status']:9} {b['quelle']:17} {b['text'][:90]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
