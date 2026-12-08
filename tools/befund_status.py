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
  python3 -I tools/befund_status.py setzen <id> [<id> ...] --status gebaut|widerlegt|in_arbeit|offen --beleg "<pfad/zahl/commit>"
  python3 -I tools/befund_status.py setzen TOR63 TOR71 TOR72 --status geduldet --bis 2026-12-06 --zitat '04.12.2026 14:05 "Dulden, Lauf A starten"'
  ... setzen TOR71 --status geduldet ... --kennung vorbau_f00      (Kennung(en) ergaenzen, damit merge_sperre den roten Tor-Eintrag als entschieden sieht)
  python3 -I tools/befund_status.py --pruefen      rc 0 ok, 1 = Befund(e) ueber Frist ohne Entscheidung, 2 = Datei fehlerhaft
GEDULDET (04.12.2026, Plan .claude/auftraege/rote_meldungen_plan.md U8/M5 - Fehlanreiz: jeder offene Tor-Befund sperrte den naechsten Langlauf, Eintragen wurde
bestraft): Nutzerentscheidung "Lauf trotzdem, Befund bleibt" als Status mit Pflichtfeldern 'bis' (JJJJ-MM-TT, gilt einschliesslich dieses Tages) und 'zitat'
(woertliches Nutzerzitat mit Datum, >= ZITAT_MIN Zeichen); mehrere IDs in einem Aufruf (alle oder keine). Gueltig geduldet zaehlt als entschieden (--pruefen,
tools/kurzkette.py sperre, tools/merge_sperre.sh); nach 'bis' = abgelaufen = ueberfaellig und sperrt wieder. Kein Ersatz fuer gebaut/widerlegt.
Eine Entscheidungslogik fuer alle Leser: zustand(b) / sperrt_langlauf(b) / deckt_merge(b); merge_sperre.sh nutzt 'merge_urteil' (Befund-Feld 'kennungen').
ORT (08.12.2026): optionales Feld ort = {xyz [x,y,z] | kiste {min,max}, seite, quelle finder_fleck|foto_triangulation, beweis{...}} -> Recall des
Abweichungsfinders je Lauf (tools/finder_recall.py; setzen nur dort per 'ort_setzen' mit Beweis). Schema prueft ort_fehler() in --pruefen.
  python3 -I tools/befund_status.py merge_urteil <tor.json> [--felder rueckschritt,rot]  -> Zeilen ZEIT/ALT/OFFEN/GEDECKT (fuer merge_sperre.sh); rc 2 unlesbar
"""
import os, re, sys, json, argparse, datetime as dt

DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "befunde_status.json")
FRIST_H = 24
STATUS = ("offen", "in_arbeit", "gebaut", "widerlegt", "geduldet")
ENTSCHIEDEN = ("gebaut", "widerlegt")
# 'rot' = Rot-Sammler tools/rot_inventar.py (M1, Befund traegt optional kennungen[]); 'tor' und 'rot' sperren den Langlauf (tools/kurzkette.py)
QUELLEN = ("blindpruefer", "abweichungsfinder", "tor", "bauweise_bilanz", "kette", "test", "rot", "werkzeug")   # werkzeug: Betrieb (tools/haenger_waechter.py, 07.12.)
SPERR_QUELLEN = ("tor", "rot")
ORT_QUELLEN = ("finder_fleck", "foto_triangulation")   # Feld 'ort' (08.12., tools/finder_recall.py): nur belegte Herkunft, kein Ort aus dem Gedaechtnis
ZITAT_MIN = 10                    # Zeichen; Klasse A (Definitionsgroesse: ein Zitat ist mehr als ein Wort wie "ok")
DATUM_RE = re.compile(r"\d{1,2}\.\d{1,2}\.(\d{2,4})?|\d{4}-\d{2}-\d{2}")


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


def zitat_fehler(zitat):
    """-> None oder Grund, warum das Zitat nicht als Nutzerentscheidung taugt (zu kurz / ohne Datum)."""
    z = (zitat or "").strip()
    if len(z) < ZITAT_MIN: return f"Zitat zu kurz ({len(z)} < {ZITAT_MIN} Zeichen) - woertliches Nutzerzitat mit Datum noetig"
    if not DATUM_RE.search(z): return "Zitat ohne Datum (TT.MM.JJJJ oder JJJJ-MM-TT) - woertliches Nutzerzitat mit Datum noetig"
    return None


def bis_datum(b):
    try: return dt.date.fromisoformat(str(b.get("bis") or ""))
    except ValueError: return None


def _zeit(zeit):
    return zeit or dt.datetime.now().astimezone()


def zustand(b, zeit=None, frist_h=FRIST_H):
    """EINE Entscheidungslogik (Befundliste, Kurzketten-Sperre, Merge-Sperre) -> 'entschieden' (gebaut/widerlegt), 'geduldet' (gueltig bis einschl. 'bis'),
    'geduldet_abgelaufen', 'geduldet_ungueltig' (bis/zitat fehlt), 'frist' (offen/in_arbeit innerhalb frist_h ab 'erstellt'), 'ueberfaellig'."""
    st = b.get("status"); zeit = _zeit(zeit)
    if st in ENTSCHIEDEN: return "entschieden"
    if st == "geduldet":
        bd = bis_datum(b)
        if bd is None or zitat_fehler(b.get("zitat")): return "geduldet_ungueltig"
        return "geduldet" if zeit.date() <= bd else "geduldet_abgelaufen"
    try:
        t = dt.datetime.fromisoformat(b["erstellt"])
    except Exception:
        return "frist"          # kaputtes Datum meldet fehler_der_datei (rc 2), hier kein Doppelurteil
    if t.tzinfo is None: t = t.astimezone()
    return "frist" if zeit - t <= dt.timedelta(hours=frist_h) else "ueberfaellig"


def sperrt_langlauf(b, zeit=None):
    """-> None oder Grund-Zeile. Langlauf-Sperre (tools/kurzkette.py): Quelle tor/rot, nicht gebaut/widerlegt, nicht gueltig geduldet (in_arbeit sperrt)."""
    if b.get("quelle") not in SPERR_QUELLEN: return None
    z = zustand(b, zeit)
    if z in ("entschieden", "geduldet"): return None
    if z == "geduldet_abgelaufen": return f"GEDULDET ABGELAUFEN (bis {b.get('bis')}, Nutzer: {b.get('zitat')}) - sperrt wieder, neu entscheiden"
    if z == "geduldet_ungueltig": return "GEDULDET OHNE GUELTIGES bis/zitat - sperrt"
    return b.get("status") or "?"


def deckt_merge(b, zeit=None, frist_h=FRIST_H):
    """Merge-Sperre (tools/merge_sperre.sh): ein roter Tor-Eintrag gilt als entschieden, wenn sein Befund gueltig geduldet ist oder in_arbeit innerhalb der Frist.
    gebaut/widerlegt deckt NICHT (Tor ist noch rot -> Tor reparieren, kein Stummschalten ueber die Befundliste, Plan M4)."""
    z = zustand(b, zeit, frist_h)
    return z == "geduldet" or (z == "frist" and b.get("status") == "in_arbeit")


def eintrag_kennung(e):
    """Kennung eines roten Tor-Eintrags: dict -> Feld 'kennung' (Rot-Sammler M1); Text -> fuehrende Zonen-ID in Kleinbuchstaben ('traufe: ...',
    'ohne_zone@x-1.9y16.4z3.7: ...', 'fenster_tuer_f04 F1 ...'); Sammelzeilen in Grossbuchstaben (BAUTEIL, EINGANG, TEILBAU) haben keine -> nie gedeckt."""
    if isinstance(e, dict): return e.get("kennung")
    m = re.match(r"([a-z][\w@.\-]*)", str(e))
    return m.group(1) if m else None


def rot_deckung(eintraege, d, zeit=None):
    """-> [(eintrag_text, befund_id oder None)]: Abdeckung NUR ueber gleiche Kennung (Befund-Feld 'kennungen'), kein Textabgleich (Gegenprobe 04.12.)."""
    fh = d.get("frist_h", FRIST_H); aus = []
    for e in eintraege or []:
        k = eintrag_kennung(e)
        b = next((x for x in d.get("befunde", []) if k and k in (x.get("kennungen") or []) and deckt_merge(x, zeit, fh)), None) if k else None
        aus.append((e.get("text", json.dumps(e, ensure_ascii=False)) if isinstance(e, dict) else str(e), b and b.get("id")))
    return aus


def _vek3(v):
    return isinstance(v, (list, tuple)) and len(v) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)


def ort_fehler(o):
    """Feld 'ort' (08.12.2026, Finder-Recall tools/finder_recall.py) -> [Fehlertexte]. Schema: genau eines von xyz [x,y,z] oder kiste {min, max};
    seite optional; quelle NUR aus ORT_QUELLEN (Ort aus Daten, nie aus dem Gedaechtnis); beweis Pflicht: finder_fleck -> abweichungen + fleck_id,
    foto_triangulation -> fotos (>= 2). Befunde ohne ort bleiben gueltig (Recall zaehlt sie als 'ort fehlt')."""
    if not isinstance(o, dict): return ["ort muss ein Objekt sein"]
    f = []
    if ("xyz" in o) == ("kiste" in o): f.append("ort braucht genau eines von xyz oder kiste")
    if "xyz" in o and not _vek3(o["xyz"]): f.append("ort.xyz muss [x, y, z] sein")
    if "kiste" in o:
        k = o["kiste"]
        if not (isinstance(k, dict) and _vek3(k.get("min")) and _vek3(k.get("max"))): f.append("ort.kiste braucht min [x,y,z] und max [x,y,z]")
        elif any(a > b for a, b in zip(k["min"], k["max"])): f.append("ort.kiste min > max")
    if o.get("quelle") not in ORT_QUELLEN: f.append(f"ort.quelle {o.get('quelle')!r} nicht erlaubt ({'/'.join(ORT_QUELLEN)}: Ort nur aus Daten)")
    bw = o.get("beweis")
    if not isinstance(bw, dict) or not bw: f.append("ort ohne beweis")
    elif o.get("quelle") == "finder_fleck" and not (bw.get("abweichungen") and bw.get("fleck_id") is not None):
        f.append("ort.beweis (finder_fleck) braucht abweichungen + fleck_id")
    elif o.get("quelle") == "foto_triangulation" and not (isinstance(bw.get("fotos"), list) and len(bw["fotos"]) >= 2):
        f.append("ort.beweis (foto_triangulation) braucht fotos (>= 2)")
    return f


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
        if b.get("status") == "geduldet":
            if bis_datum(b) is None: f.append(f"{i}: geduldet ohne gueltiges 'bis' (JJJJ-MM-TT): {b.get('bis')!r}")
            zf = zitat_fehler(b.get("zitat"))
            if zf: f.append(f"{i}: geduldet - {zf}")
        if "ort" in b:
            f += [f"{i}: {x}" for x in ort_fehler(b["ort"])]
        if "kennungen" in b and not isinstance(b["kennungen"], list):
            f.append(f"{i}: kennungen muss eine Liste sein")
        try:
            dt.datetime.fromisoformat(b.get("erstellt", ""))
        except Exception:
            f.append(f"{i}: erstellt {b.get('erstellt')!r} kein ISO-Datum")
    return f


def ueberfaellig(d, zeit=None):
    """-> [(befund, Alter h)]: offen/in_arbeit ueber der Frist UND geduldet nach 'bis' (abgelaufen = ueberfaellig, unabhaengig vom Alter)."""
    zeit = _zeit(zeit); fh = d.get("frist_h", FRIST_H)
    aus = []
    for b in d.get("befunde", []):
        if zustand(b, zeit, fh) not in ("ueberfaellig", "geduldet_abgelaufen"):
            continue
        try:
            t = dt.datetime.fromisoformat(b["erstellt"])
            if t.tzinfo is None: t = t.astimezone()
            h = (zeit - t).total_seconds() / 3600
        except Exception:
            h = float("nan")
        aus.append((b, h))
    return aus


def merge_urteil(datei, felder, d=None, zeit=None):
    """Ein Tor-Bericht fuer tools/merge_sperre.sh -> dict(zeit, alt, offen[], gedeckt[]). Rote Eintraege = erstes nicht-leere Feld aus felder;
    alt = keines der Felder vorhanden (Bericht vor Einfuehrung). TEILBAU-Bericht = immer offen (nie gruen). code_hinweis haengt an 'offen'."""
    T = json.load(open(datei, encoding="utf-8"))
    d = laden() if d is None else d
    roh = next((T[f] for f in felder if T.get(f)), [])
    deck = rot_deckung(list(roh), d, zeit)
    offen = [t for t, i in deck if not i]
    gedeckt = []
    for t, i in deck:
        if i:
            b = next(x for x in d["befunde"] if x.get("id") == i)
            gedeckt.append(f"{t} [gedeckt: {i} " + (f"geduldet bis {b.get('bis')}, Nutzer: {b.get('zitat')}]" if b.get("status") == "geduldet"
                                                    else f"in_arbeit seit {b.get('erstellt')}, Frist {d.get('frist_h', FRIST_H)} h]"))
    if T.get("teilbau"): offen.insert(0, "TEILBAU-Ergebnis (kein voller Lauf, zaehlt nie als gruen)")
    if offen and T.get("code_hinweis"): offen[-1] += " || CODESTAND: " + T["code_hinweis"]
    return dict(zeit=T.get("zeit", "?"), alt=all(T.get(f) is None for f in felder), offen=offen, gedeckt=gedeckt)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("befehl", nargs="?", default="liste", choices=("liste", "neu", "setzen", "merge_urteil"))
    ap.add_argument("ids", nargs="*", help="eine oder mehrere IDs (setzen); Tor-Bericht (merge_urteil)")
    ap.add_argument("--pruefen", action="store_true")
    ap.add_argument("--alle", action="store_true")
    ap.add_argument("--quelle"); ap.add_argument("--objekt"); ap.add_argument("--text")
    ap.add_argument("--status"); ap.add_argument("--beleg", default="")
    ap.add_argument("--bis", help="geduldet: letzter Tag JJJJ-MM-TT (einschliesslich)")
    ap.add_argument("--zitat", help="geduldet: woertliches Nutzerzitat mit Datum")
    ap.add_argument("--kennung", action="append", default=[], help="neu/setzen: Kennung(en) der roten Tor-Eintraege, die dieser Befund deckt (mehrfach)")
    ap.add_argument("--felder", default="rot", help="merge_urteil: Felder des Tor-Berichts, erstes nicht-leeres zaehlt (Komma)")
    ap.add_argument("--id", dest="id_opt", help="ID fuer 'neu' (sonst automatisch)")
    a = ap.parse_args(argv)
    if a.id_opt: a.ids = a.ids or [a.id_opt]
    d = laden()
    if a.pruefen:
        f = fehler_der_datei(d)
        if f:
            print("BEFUNDE DATEI FEHLERHAFT:\n  " + "\n  ".join(f)); return 2
        u = ueberfaellig(d)
        zs = [zustand(b, None, d.get("frist_h", FRIST_H)) for b in d["befunde"]]
        n_off, n_gd = zs.count("frist"), zs.count("geduldet")
        if u:
            print(f"BEFUNDE ROT: {len(u)} ohne Entscheidung (ueber {d.get('frist_h', FRIST_H)} h, oder Duldung abgelaufen) - gebaut+Beleg, widerlegt+Foto, geduldet+bis+Zitat:")
            for b, h in u:
                x = f"geduldet bis {b.get('bis')} ABGELAUFEN" if b.get("status") == "geduldet" else f"{b['status']}, {h:.0f} h"
                print(f"  {b['id']} [{x}, {b['quelle']}] {b['text'][:110]}")
            return 1
        print(f"BEFUNDE OK: {len(d['befunde'])} Befunde, {n_off} offen/in_arbeit innerhalb der Frist, {n_gd} geduldet (bis-Datum gueltig)")
        return 0
    if a.befehl == "merge_urteil":
        if len(a.ids) != 1: print("merge_urteil <tor.json> [--felder rot]"); return 3
        try: U = merge_urteil(a.ids[0], [x for x in a.felder.split(",") if x], d)
        except (OSError, ValueError, AttributeError, TypeError) as ex: print(f"merge_urteil: {a.ids[0]} unlesbar: {ex}"); return 2
        print("ZEIT " + str(U["zeit"])); print("ALT " + ("1" if U["alt"] else "0"))
        print("OFFEN " + "; ".join(U["offen"])); print("GEDECKT " + "; ".join(U["gedeckt"])); return 0
    if a.befehl == "neu":
        if a.quelle not in QUELLEN or not a.text:
            print(f"--quelle ({'/'.join(QUELLEN)}) und --text noetig; Nutzerhinweise gehoeren in die verdeckte Abnahme"); return 2
        i = (a.ids or [None])[0] or f"{a.quelle[:3].upper()}{len(d['befunde']) + 1}"
        d["befunde"].append({"id": i, "quelle": a.quelle, "objekt": a.objekt or "", "text": a.text,
                             "erstellt": jetzt(), "status": "offen", "beleg": "", "verlauf": []})
        if a.kennung: d["befunde"][-1]["kennungen"] = list(dict.fromkeys(a.kennung))
        speichern(d); print("neu", i); return 0
    if a.befehl == "setzen":
        bs = [next((x for x in d["befunde"] if x["id"] == i), None) for i in a.ids]
        if not a.ids or None in bs or a.status not in STATUS:
            print(f"ID unbekannt ({', '.join(i for i, b in zip(a.ids, bs) if b is None) or 'keine ID'}) oder --status falsch ({'/'.join(STATUS)}) - nichts gesetzt"); return 2
        if a.status in ENTSCHIEDEN and not a.beleg.strip():
            print(f"{a.status} nur mit --beleg (Messung vorher->nachher bzw. Foto)"); return 2
        if a.status == "geduldet":
            try: bd = dt.date.fromisoformat(a.bis or "")
            except ValueError: print(f"geduldet nur mit --bis JJJJ-MM-TT (letzter gueltiger Tag), nicht {a.bis!r} - nichts gesetzt"); return 2
            if bd < dt.date.today(): print(f"geduldet --bis {bd} liegt in der Vergangenheit - nichts gesetzt"); return 2
            zf = zitat_fehler(a.zitat)
            if zf: print(f"geduldet nur mit --zitat: {zf} - nichts gesetzt"); return 2
        for b in bs:
            zus = f"bis {a.bis} Nutzer: {a.zitat.strip()}" if a.status == "geduldet" else a.beleg
            b.setdefault("verlauf", []).append(f"{jetzt()} {b['status']}->{a.status} {zus}".strip())
            b["status"], b["beleg"] = a.status, a.beleg or b.get("beleg", "")
            if a.status == "geduldet": b["bis"], b["zitat"] = a.bis, a.zitat.strip()
            if a.kennung: b["kennungen"] = list(dict.fromkeys((b.get("kennungen") or []) + a.kennung))
        speichern(d); print(", ".join(a.ids), "->", a.status + (f" bis {a.bis}" if a.status == "geduldet" else "")); return 0
    for b in d["befunde"]:
        if a.alle or b["status"] not in ENTSCHIEDEN:
            x = f" (bis {b.get('bis')})" if b["status"] == "geduldet" else ""
            print(f"{b['id']:6} {b['status']:9} {b['quelle']:17} {b['text'][:90]}{x}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
