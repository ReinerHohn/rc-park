#!/usr/bin/env python3
"""kein_durchlass.py - KEIN DURCHLASS: ein Status 'konflikt' / 'nicht geprueft' / 'uebersprungen' / 'ohne Referenz' / 'nicht gemessen' / 'kein Urteil' /
'ohne Urteil' in einer Stufe der Kette muss als ROT in der ERGEBNIS-Zeile ankommen (30.11.2026, Irrfahrt-Bericht 1 E / 2 E, Nutzerentscheidung 30.11.).
WARUM: Hoehentor +1,25 m lief als 'konflikt_foto_laser' durch; Lauf 1130b: abdeckung_bauteile_urteil mit 30 'NICHT GEMESSEN' und bestand_diff_ergebnis
'nicht gemessen' standen ok=True im Bericht und fehlten in der ERGEBNIS-Zeile ('9 NICHT in Ordnung: ...'). Verlust ca. 2 Tage.
Verwandt: tools/gesamtkette.py abschluss (ruft markieren() vor der ERGEBNIS-Zeile), tools/quellen_waechter.py / abdeckung_bauteile.py (Modus 'melden').
Vorlaeufer: 'OHNE URTEIL' in der Ergebniszeile (25.11.) - stand dort, zaehlte aber nicht rot.

Gesucht wird NUR in Status-Feldern einer Stufe (STATUS_FELDER, rekursiv in Listen), nicht in Freitext (ende/hinweis/grund): 'uebersprungen: schon vermessen'
in einer Logzeile ist kein Status. Ausserdem Stufen mit ohne_urteil=True. Treffer in einer Stufe mit ok=True = Durchlass; ebenso eine nicht leere Liste 'rot' bei ok=True (Modus 'melden').
  funde(schritte)                    -> [dict(stufe, feld, text)]  Durchlaesse (Stufe ok, Status rot-artig)
  markieren(B, n_start, notiz)       gesamtkette: je Fund eine rote Notiz 'kein_durchlass' + B['durchlass_zeile'] 'DURCHLASS ROT: stufe (status), ...'
  pruefen(bericht, ergebnis_zeile)   Test: Funde, deren Stufe weder in 'NICHT in Ordnung: ...' noch in 'DURCHLASS ROT: ...' steht -> Verstoesse
Aufruf: python3 -I tools/kein_durchlass.py <gesamtkette_bericht.json> [--log gesamtkette.log|job.log]  -> rc 0 kein Verstoss, 5 Durchlass (Liste), 3 keine Ergebniszeile
"""
import os, re, sys, json, argparse

MUSTER = re.compile(r"konflikt|nicht[ _]gepr(ue|ü|u)ft|(ue|ü)bersprungen|ohne[ _]referenz|nicht[ _]gemessen|kein[ _]urteil|ohne[ _]urteil", re.I)
STATUS_FELDER = ("urteil", "status", "zustand", "zeile", "rot", "rc_text", "ergebnis")
RC_DURCHLASS = 5


def _texte(o):
    if isinstance(o, str): yield o
    elif isinstance(o, dict):
        for v in o.values(): yield from _texte(v)
    elif isinstance(o, (list, tuple)):
        for v in o: yield from _texte(v)


def funde(schritte):
    """Stufen mit ok != False, deren Status-Felder ein rot-artiges Wort tragen (oder ohne_urteil=True)."""
    F = []
    for e in schritte:
        if not isinstance(e, dict) or e.get("ok") is False or e.get("stufe") in ("kein_durchlass", "LAUF_START"): continue
        if e.get("ohne_urteil"): F.append(dict(stufe=e.get("stufe"), feld="ohne_urteil", text="OHNE URTEIL")); continue
        for k in STATUS_FELDER:
            if k not in e: continue
            t = next((t for t in _texte(e[k]) if MUSTER.search(t)), None)
            if t: F.append(dict(stufe=e.get("stufe"), feld=k, text=t)); break
        else:
            r = e.get("rot")                                                      # rote Liste bei ok=True (Modus 'melden') = rotes Tor laeuft durch
            if isinstance(r, list) and r:                                        # 04.12.2026 M2: 'ROT (melden)' + Anzahl + Ort der vollen Liste (bis dahin '6 rot bei ok=True: r')
                n = e.get("n_rot") or len(r)
                F.append(dict(stufe=e.get("stufe"), feld="rot", n=n, text=f"ROT (melden) {n} rot - volle Liste: Bericht Stufe {e.get('stufe')} Feld rot"))
    return F


def zusatz(F):
    if not F: return ""
    def art(f):
        if f.get("n"): return f"ROT (melden) {f['n']} rot"
        m = MUSTER.search(f["text"]); return m.group(0) if m else f["text"]
    return "DURCHLASS ROT: " + ", ".join(f"{f['stufe']} ({art(f)})" for f in F)


def markieren(B, n_start, notiz):
    """In gesamtkette.abschluss VOR der Bildung der roten Liste: Durchlaesse dieses Laufs als rote Notiz, Zeile in B['durchlass_zeile']."""
    F = funde(B.get("schritte", [])[n_start:])
    B["durchlass_zeile"] = zusatz(F) or None
    if F: notiz(B, "kein_durchlass", False, stufen=[f["stufe"] for f in F], funde=F, fehler=B["durchlass_zeile"])      # 04.12.2026 M2: ungekuerzt
    return F


def ergebnis_zeile_aus_log(log):
    z = [l for l in open(log, errors="replace") if "ERGEBNIS DES" in l]
    return z[-1].strip() if z else None


def pruefen(B, zeile):
    """-> Verstoesse: Funde des letzten Laufs, deren Stufe nicht als ROT in der ERGEBNIS-Zeile steht."""
    S = B.get("schritte", []); i0 = max([i for i, e in enumerate(S) if e.get("stufe") == "LAUF_START"] or [-1]) + 1
    m = re.search(r"NICHT in Ordnung: ([^-]*)", zeile or ""); rot = {s.strip() for s in (m.group(1).split(",") if m else [])}
    d = re.search(r"DURCHLASS ROT: (.*?)(?: - [A-Z]|$)", zeile or ""); dl = d.group(1) if d else ""
    return [f for f in funde(S[i0:]) if f["stufe"] not in rot and f"{f['stufe']} (" not in dl]


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("bericht"); ap.add_argument("--log"); a = ap.parse_args(argv)
    B = json.load(open(a.bericht)); log = a.log or os.path.join(os.path.dirname(os.path.abspath(a.bericht)), "gesamtkette.log")
    zeile = ergebnis_zeile_aus_log(log) if os.path.exists(log) else None
    if not zeile: print(f"KEIN DURCHLASS NICHT GEPRUEFT: keine ERGEBNIS-Zeile in {log}"); return 3
    V = pruefen(B, zeile)
    for f in V: print(f"DURCHLASS: {f['stufe']} [{f['feld']}] {f['text']} - steht nicht als ROT in der ERGEBNIS-Zeile")
    print(f"KEIN DURCHLASS: {len(V)} Verstoesse"); return RC_DURCHLASS if V else 0


if __name__ == "__main__":
    sys.exit(main())
