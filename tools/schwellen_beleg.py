#!/usr/bin/env python3
"""schwellen_beleg.py - SCHWELLEN-TOR: jede NEUE feste Zahl im Modulkopf von tools/*.py braucht Klasse und Beleg (25.11.2026, Nutzer HART: "Beweise, dass alles
automatisch." "Nichts manuell." "Alle Masse aus Fotos."). Synonyme: feste Schwelle, Konstante, Magic Number, Hardcoding, Toleranz, Grenzwert, ANNAHME, Herleitung.
Verwandt: tools/tauschtest.py (Gegenprobe je Messstufe: Schwelle tauschen), CLAUDE.md 'Kein Hardcoding - alles erkennen' / 'Parametrisch-gueltig, nie degeneriert'.

ANLASS: der Diff der Agentenzweige vom 25.11. hatte keine Fotonamen/Objektwerte in der Logik, aber 27 NEUE feste Schwellen im Modulkopf (boden_dgm1 TOL_M 0,3,
dachflaeche SEG_GEWINN_M 0,03, ebenen_masse VORN_SCHWELLE 0,4 ...), die nicht aus den Fotos folgen und still bestimmen, ob ein Bauteil gebaut wird.
KLASSEN (Register tools/schwellen_register.json, Feld 'eintraege'):
  A  physikalische/Definitionsgroesse ohne Datenabhaengigkeit (Druckmindestmass 0,8 mm, 3-Sigma-Faktor, Rechenraster, Rueckgabecode)
  B  Schwelle/Toleranz, die aus den Daten folgen SOLLTE (Fotoaufloesung, Kamerarauschen, Streuung der Fotohaelften, Nullkontrolle) - ohne Herleitung = Warnung
  C  Schwelle mit Wirkung auf die Gestalt (Bauteil wird gebaut / nicht gebaut, Segmentzahl, Front/Nicht-Front)
  'herleitung': "tools/<datei>.py:<funktion>" = die Stufe leitet den Wert aus den Daten her; die Konstante ist nur noch Fallback (ANNAHME im Stufenbericht,
  Block 'schwellen_herleitung' im Ausgabe-JSON der Stufe, s. herleitung_eintrag()). 'geduldet': Bestand vom 25.11. ohne Herleitung (genannt, nicht rot).
TOR: gescannt werden NUR Modulkopf-Zuweisungen GROSS_NAME = <Dezimalzahl> (auch Tupel mit Dezimalzahl, mehrere auf einer Zeile) in tools/*.py ausser test_*.
  Alt = steht mit gleichem Wert in 'altbestand' (Stand main vor den Zweigen vom 25.11.). Neu oder Wert geaendert ->
    ohne Registereintrag                          = ROT 'unklassifiziert' (eine neue Zahl ohne Beleg kommt nicht still in die Kette)
    Klasse C ohne Herleitung und nicht geduldet   = ROT
    Herleitung genannt, Funktion fehlt in der Datei = ROT
    Wert weicht vom Registerwert ab               = ROT (Schwelle geaendert ohne neuen Beleg - 'Sollwerte nie lockern ohne neue Quelle')
    Klasse B ohne Herleitung                       = Warnung
  Laufbericht: alle Bloecke 'schwellen_herleitung' in <objekt>/audit/*.json (seit --seit) -> 'hergeleitet' bzw. 'annahme' (Fallback benutzt).
Aufruf: schwellen_beleg.py [<objekt.json>] [--register R] [--wurzel W] [--aus audit/schwellen_beleg.json] [--seit EPOCH]
        schwellen_beleg.py --altbestand-bauen <git-ref>   (Altbestand neu aus dem Stand <ref> - nur bewusst, mit Commit-Begruendung)
Zeile: 'feste Schwellen: A n, B n (davon hergeleitet m), C n (davon hergeleitet m)'. rc 0 = kein Rot, 5 = SCHWELLEN ROT, 1 = Absturz.
Test: tools/test_schwellen_beleg.py. Python: python3 -I (nur Standardbibliothek).
"""
import ast, os, sys, json, glob, time, argparse, subprocess

HIER = os.path.dirname(os.path.abspath(__file__))
RC_ROT = 5
REGISTER = os.path.join(HIER, "schwellen_register.json")


def _dez(v):
    """Wert eines Ausdrucks, wenn er eine Dezimalzahl ist (auch -x, Tupel/Liste mit mindestens einer Dezimalzahl) - sonst None."""
    if isinstance(v, ast.Constant) and isinstance(v.value, float): return v.value
    if isinstance(v, ast.UnaryOp) and isinstance(v.op, (ast.USub, ast.UAdd)):
        x = _dez(v.operand); return None if x is None else (-x if isinstance(v.op, ast.USub) else x)
    if isinstance(v, (ast.Tuple, ast.List)) and v.elts:
        xs = []
        for e in v.elts:
            if isinstance(e, ast.Constant) and isinstance(e.value, int) and not isinstance(e.value, bool): xs.append(float(e.value))
            else:
                x = _dez(e)
                if x is None: return None
                xs.append(x)
        return xs if any(_dez(e) is not None for e in v.elts) else None
    return None


def konstanten(src):
    """Modulkopf-Konstanten GROSS_NAME = Dezimalwert -> {name: (zeile, wert)}. Tupel-Zuweisung A, B = 0.1, 0.2 zaehlt je Name."""
    import warnings
    try:
        with warnings.catch_warnings(): warnings.simplefilter("ignore"); t = ast.parse(src)
    except SyntaxError: return {}
    out = {}
    for n in t.body:
        if not isinstance(n, (ast.Assign, ast.AnnAssign)): continue
        ziele = n.targets if isinstance(n, ast.Assign) else [n.target]; v = n.value
        if v is None: continue
        for tg in ziele:
            if isinstance(tg, ast.Name) and tg.id.isupper():
                w = _dez(v)
                if w is not None: out[tg.id] = (n.lineno, w)
            elif isinstance(tg, ast.Tuple) and isinstance(v, ast.Tuple) and len(tg.elts) == len(v.elts):
                for a, b in zip(tg.elts, v.elts):
                    w = _dez(b)
                    if isinstance(a, ast.Name) and a.id.isupper() and w is not None: out[a.id] = (n.lineno, w)
    return out


def funktionen(src):
    import warnings
    try:
        with warnings.catch_warnings(): warnings.simplefilter("ignore"); return {n.name for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    except SyntaxError: return set()


def werkzeuge(wurzel):
    return sorted(p for p in glob.glob(os.path.join(wurzel, "tools", "*.py")) if not os.path.basename(p).startswith("test_"))


def scannen(wurzel):
    """-> {"tools/x.py:NAME": dict(datei, name, zeile, wert)} fuer den Arbeitsstand unter wurzel."""
    out = {}
    for p in werkzeuge(wurzel):
        rel = os.path.relpath(p, wurzel)
        try: src = open(p, encoding="utf-8", errors="replace").read()
        except OSError: continue
        for k, (z, w) in konstanten(src).items(): out[f"{rel}:{k}"] = dict(datei=rel, name=k, zeile=z, wert=w)
    return out


def _gleich(a, b):
    if isinstance(a, list) or isinstance(b, list):
        return isinstance(a, list) and isinstance(b, list) and len(a) == len(b) and all(_gleich(x, y) for x, y in zip(a, b))
    try: return abs(float(a) - float(b)) <= 1e-12 * max(1.0, abs(float(a)))
    except (TypeError, ValueError): return a == b


def altbestand_bauen(wurzel, ref):
    """Altbestand = alle Modulkopf-Dezimalkonstanten in tools/*.py (ohne test_*) im git-Stand ref -> {schluessel: wert}."""
    ls = subprocess.run(["git", "-C", wurzel, "ls-tree", "--name-only", ref, "tools/"], capture_output=True, text=True, check=True).stdout.split()
    out = {}
    for rel in ls:
        if not rel.endswith(".py") or os.path.basename(rel).startswith("test_"): continue
        src = subprocess.run(["git", "-C", wurzel, "show", f"{ref}:{rel}"], capture_output=True, text=True).stdout
        for k, (_, w) in konstanten(src).items(): out[f"{rel}:{k}"] = w
    return out


def herleitung_eintrag(name, wert, quelle, fallback, annahme_grund=None, **mehr):
    """Block-Eintrag fuer 'schwellen_herleitung' im Stufenbericht: wert = benutzter Wert, quelle = woraus er folgt; annahme True = Fallback auf die feste Zahl
    (dann steht 'ANNAHME: ...' im Bericht und in der Kettenzusammenfassung)."""
    annahme = annahme_grund is not None
    e = dict(name=name, wert=None if wert is None else (round(float(wert), 5) if not isinstance(wert, (list, tuple)) else [round(float(x), 5) for x in wert]),
             fallback=fallback, annahme=annahme, quelle=(f"ANNAHME: feste Zahl {fallback} ({annahme_grund})" if annahme else quelle))
    e.update(mehr); return e


def herleitungen_sammeln(audit, seit=None):
    """Alle Bloecke 'schwellen_herleitung' (beliebig tief, Liste oder dict von Eintraegen) in audit/*.json seit 'seit' -> Liste (datei, eintrag)."""
    out = []
    def such(x, d, tiefe=0):
        if tiefe > 6: return
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "schwellen_herleitung":
                    for e in (v.values() if isinstance(v, dict) else v if isinstance(v, list) else []):
                        if isinstance(e, dict) and "name" in e: out.append((d, e))
                else: such(v, d, tiefe + 1)
        elif isinstance(x, list):
            for v in x[:2000]: such(v, d, tiefe + 1)
    for p in sorted(glob.glob(os.path.join(audit, "*.json"))):
        if seit is not None and os.path.getmtime(p) < seit - 1: continue
        if os.path.getsize(p) > 50e6: continue
        try: such(json.load(open(p)), os.path.basename(p))
        except Exception: continue
    return out


def pruefen(wurzel, R):
    """-> Ergebnis dict(neu [...], rot [...], warnung [...], zaehler {A, B, B_hergeleitet, C, C_hergeleitet}, zeile)."""
    alt = R.get("altbestand") or {}; E = R.get("eintraege") or {}; ist = scannen(wurzel); neu = []; rot = []; warn = []
    src_cache = {}
    def fn_da(herl):
        if not herl or ":" not in herl: return False
        d, f = herl.rsplit(":", 1); p = os.path.join(wurzel, d)
        if p not in src_cache:
            try: src_cache[p] = funktionen(open(p, encoding="utf-8", errors="replace").read())
            except OSError: src_cache[p] = set()
        return f in src_cache[p]
    for k, K in sorted(ist.items()):
        if k in alt and _gleich(alt[k], K["wert"]): continue
        e = E.get(k); z = dict(K, schluessel=k, altwert=alt.get(k))
        if e is None:
            z.update(klasse=None, status="rot"); rot.append(f"{k} = {K['wert']} (Zeile {K['zeile']}): NEUE feste Schwelle ohne Registereintrag (Klasse A/B/C + Beleg in tools/schwellen_register.json)"
                                                         + (f" - Wert geaendert, vorher {alt[k]}" if k in alt else "")); neu.append(z); continue
        kl = e.get("klasse"); z.update(klasse=kl, beleg=e.get("beleg"), herleitung=e.get("herleitung"), geduldet=e.get("geduldet"), wirkung=e.get("wirkung"), status="ok")
        if kl not in ("A", "B", "C"): z["status"] = "rot"; rot.append(f"{k}: Klasse '{kl}' ungueltig (A/B/C)")
        elif "wert" in e and not _gleich(e["wert"], K["wert"]):
            z["status"] = "rot"; rot.append(f"{k} = {K['wert']} (Zeile {K['zeile']}): Wert weicht vom Register ab ({e['wert']}) - Schwelle geaendert ohne neuen Beleg")
        elif e.get("herleitung") and not fn_da(e["herleitung"]):
            z["status"] = "rot"; rot.append(f"{k}: Herleitung {e['herleitung']} nicht gefunden (Funktion fehlt in der Datei)")
        elif kl == "C" and not e.get("herleitung") and not e.get("geduldet"):
            z["status"] = "rot"; rot.append(f"{k} = {K['wert']} (Zeile {K['zeile']}): Klasse C (Wirkung auf die Gestalt) ohne Herleitung aus den Fotos/Daten")
        elif kl == "B" and not e.get("herleitung"):
            z["status"] = "warnung"; warn.append(f"{k} = {K['wert']}: Klasse B ohne Herleitung ({e.get('beleg', '')[:90]})")
        elif kl == "C" and not e.get("herleitung"):
            z["status"] = "geduldet"; warn.append(f"{k} = {K['wert']}: Klasse C ohne Herleitung, geduldet ({e.get('geduldet')})")
        neu.append(z)
    weitere = [dict(w, status=("geduldet" if w.get("klasse") == "C" and not w.get("herleitung") else "ok")) for w in (R.get("weitere") or [])]
    for w in weitere:
        if w.get("herleitung") and not fn_da(w["herleitung"]): rot.append(f"{w.get('ort')}: Herleitung {w['herleitung']} nicht gefunden")
    zl = {"A": 0, "B": 0, "B_hergeleitet": 0, "C": 0, "C_hergeleitet": 0}
    for z in neu + weitere:
        kl = z.get("klasse")
        if kl in zl:
            zl[kl] += 1
            if kl in ("B", "C") and z.get("herleitung"): zl[kl + "_hergeleitet"] += 1
    zeile = (f"feste Schwellen: A {zl['A']}, B {zl['B']} (davon hergeleitet {zl['B_hergeleitet']}), C {zl['C']} (davon hergeleitet {zl['C_hergeleitet']})"
             f" - {len(neu)} neue Modulkonstanten + {len(weitere)} Funktionsschwellen im Register" + (f"; ROT {len(rot)}" if rot else ""))
    return dict(neu=neu, weitere=weitere, rot=rot, warnung=warn, zaehler=zl, zeile=zeile, register=R.get("_pfad"), altbestand_ref=R.get("altbestand_ref"))


def lade_register(p):
    R = json.load(open(p)); R["_pfad"] = p; return R


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt", nargs="?"); ap.add_argument("--register", default=REGISTER); ap.add_argument("--wurzel", default=os.path.dirname(HIER))
    ap.add_argument("--aus"); ap.add_argument("--seit", type=float); ap.add_argument("--altbestand-bauen", dest="altbestand_bauen")
    a = ap.parse_args(argv)
    if a.altbestand_bauen:
        R = lade_register(a.register) if os.path.exists(a.register) else {}
        R.pop("_pfad", None); R["altbestand"] = altbestand_bauen(a.wurzel, a.altbestand_bauen); R["altbestand_ref"] = a.altbestand_bauen
        json.dump(R, open(a.register, "w"), indent=1, ensure_ascii=False, sort_keys=False); print(f"Altbestand {len(R['altbestand'])} Konstanten aus {a.altbestand_bauen} -> {a.register}"); return 0
    E = pruefen(a.wurzel, lade_register(a.register)); E["werkzeug"] = "tools/schwellen_beleg.py"; E["zeit"] = time.strftime("%Y-%m-%d %H:%M:%S")
    aus = a.aus
    if a.objekt:
        od = os.path.dirname(os.path.abspath(a.objekt)); au = os.path.join(od, "audit")
        L = herleitungen_sammeln(au, a.seit)
        E["lauf"] = dict(hergeleitet=[dict(datei=d, **e) for d, e in L if not e.get("annahme")], annahme=[dict(datei=d, **e) for d, e in L if e.get("annahme")])
        E["zeile"] += f"; in diesem Lauf hergeleitet {len(E['lauf']['hergeleitet'])}, ANNAHME-Fallback {len(E['lauf']['annahme'])}"
        aus = aus or os.path.join(au, "schwellen_beleg.json")
    if aus:
        os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True); json.dump(E, open(aus, "w"), indent=1, ensure_ascii=False, default=str)
    print(E["zeile"])
    for r in E["rot"]: print("SCHWELLEN ROT: " + r)
    for w in E["warnung"][:40]: print("  Warnung: " + w)
    for e in (E.get("lauf") or {}).get("annahme", [])[:20]: print(f"  {e['datei']}: {e['name']} {e['quelle']}")
    return RC_ROT if E["rot"] else 0


if __name__ == "__main__":
    try: sys.exit(main())
    except SystemExit: raise
    except Exception as e:
        import traceback; traceback.print_exc(); sys.exit(1)
