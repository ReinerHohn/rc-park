#!/usr/bin/env python3
"""test_netz_relief_fotobeleg.py - TOR78 Klasse A (09.12.2026, quellen_waechter Lauf kurz_20261209_142513: 7x 'Relief Fassade wXX (Fassaden-Kette)' mit
Gestalt-Quelle 'Netz der dichten Wolke (Hoehenbild 5 cm)' = Verstoss gegen die OBERSTE REGEL 'Gestalt nur aus Fotokanten').
URSACHE (Klasse): auf jeder Wand mit Quader-Tor True/None ging das Netz-Hoehenbild ungeprueft in die Basisplatte - Fotokanten-Beleg und Quaderraster liefen nur bei
quader False (fassaden_kette.wand_vorbereiten). FIX: auf jeder Wand Quaderraster aus dem Wandbild + putz_wandbild.relief_kanten_beleg(nur_belegt=True): ausserhalb der
Steine bleibt nur Fotokanten-Belegtes, der Rest liegt auf einem Niveau; der Beleg traegt dann gestalt_quelle (putz_wandbild, Fotos der Kanten).
Prueft:
  (1) ECHTE EINGABEN: drei Ausschnitte der Basisplatte (w00 West, w05 Sued, w07 Sued; main-Stand 07.12. = Codestand des Laufs 142513) + ihre triangulierten
      Fotokanten (tools/testdaten/tor78_netzrelief_ausschnitte.npz). ROT-Probe: der alte Weg (nur_belegt=False, wie bisher nur bei quader False) laesst
      Netz-Abweichungen ohne Fotobeleg stehen (> 0,5 m2 je Ausschnitt); neu: 0 m2 Abweichung ausserhalb 'gestalt_belegt', und in mindestens 2 Ausschnitten
      bleiben belegte Koerper mit ihrer Tiefe stehen (kein Plattmachen von allem; w00 z 14-19 hat keinen belegten Koerper).
  (2) Gegenprobe: ohne Fotokanten -> unveraendert ('keine Fotokanten der Wandebene'), kein Urteil, kein Beleg.
  (3) Laufzeit (Mock): wand_vorbereiten ruft fuer eine Wand mit quader True Quaderraster ('netz') + kantenbeleg(nur_belegt=True); netz_relief_beleg traegt die
      gestalt_quelle und der Quellen-Waechter wertet den Eintrag gruen; ohne Fotomessung (Kanten fehlen) bleibt er ROT; NETZ_RELIEF_FREI=1 = alter Weg (rot).
  (4) Klasse B: _quader_gq -> gueltige gestalt_quelle 'quader_raster' bei >= 3 Einzelfotos, {} bei 2 (ehrlich rot).
  (5) Quelltext: netz_relief_beleg/relief_kanten_beleg ohne Wand-/Foto-Literale.
Verwandt: tests/test_kruemel_kantenbeleg.py (relief_kanten_beleg synthetisch), tools/test_relief_auf_koerper.py, tools/quellen_waechter.py, tests/test_relief_kantenglatt.py.
Vorlaeufer: keiner (bisher pruefte kein Test die gestalt_quelle der Netz-Basisplatte).
< 20 s, CPU. Aufruf: python3 -I tools/test_netz_relief_fotobeleg.py   rc 0 = gruen, 1 = rot."""
import os, sys, json, re, inspect, tempfile
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
fehler = []; oks = []
def pruef(b, t):
    (oks if b else fehler).append(t); print(("    ok  " if b else "    FEHLER ") + t, flush=True)

import putz_wandbild as PW
import fassaden_kette as FK
import gestalt_quelle as GQ
import quellen_waechter as QW

FIX = os.path.join(HIER, "testdaten", "tor78_netzrelief_ausschnitte.npz")
import pfade
TMP = pfade.temp_ordner("test_tor78_")                      # Datenplatte, beim Prozessende entfernt (Schnelltest: keine Temp-Reste)

def abweichung_ohne_beleg(Zp, eps=0.01):
    """m2 der Wandzellen, deren Hoehe um > eps vom haeufigsten Niveau abweicht und die NICHT in 'gestalt_belegt' liegen (= Netz-Gestalt ohne Fotobeleg)."""
    rel = np.asarray(Zp["rel"], float); px = float(Zp["px"]); m = np.isfinite(rel) & (rel != 0)
    if "wand" in Zp: m &= np.asarray(Zp["wand"], bool)
    L = FK.wandniveau(rel, m, px); c = float(np.median(rel[m]))
    bel = np.asarray(Zp["gestalt_belegt"], bool) if "gestalt_belegt" in Zp else np.zeros_like(m)
    ab = m & (np.abs(rel - c) > eps) & ~bel
    return float(ab.sum()) * px * px

# (1) echte Eingaben
if not os.path.exists(FIX): pruef(False, f"Testdaten fehlen: {FIX}")
else:
    D = np.load(FIX); waende = [str(x) for x in D["waende"]]; BELEGT = []
    pruef(len(waende) >= 3, f"mehrere Waende im Test (Varianten): {waende}")
    for w in waende:
        Z = dict(rel=D[f"rel_{w}"], px=D[f"px_{w}"], u0=D[f"u0_{w}"], z0=D[f"z0_{w}"], a=D[f"a_{w}"], t=D[f"t_{w}"], n=D[f"n_{w}"], wand=D[f"wand_{w}"])
        K = D[f"kanten_{w}"]; fi = os.path.join(TMP, f"{w}.npz"); np.savez_compressed(fi, **Z)
        fa = os.path.join(TMP, f"{w}_alt.npz"); fn = os.path.join(TMP, f"{w}_neu.npz")
        PW.relief_kanten_beleg(fi, fa, K, druck_min=0.0008 * 87)
        alt = abweichung_ohne_beleg(dict(np.load(fa)))
        pruef(alt > 0.5, f"{w} ROT-Probe alter Weg: {alt:.2f} m2 Netz-Abweichung > 1 cm ohne Fotobeleg (erwartet > 0,5)")
        try: inf = PW.relief_kanten_beleg(fi, fn, K, druck_min=0.0008 * 87, nur_belegt=True)
        except TypeError as e: pruef(False, f"{w} nur_belegt fehlt in relief_kanten_beleg ({e})"); continue
        Zn = dict(np.load(fn)); neu = abweichung_ohne_beleg(Zn)
        pruef(neu < 0.01, f"{w} neu: {neu:.3f} m2 Abweichung ohne Fotobeleg (erwartet 0)")
        bel = np.asarray(Zn.get("gestalt_belegt", np.zeros(1, bool)), bool)
        hub = float(np.ptp(np.asarray(Zn["rel"])[bel])) if bel.any() else 0.0
        print(f"    info {w}: belegte Koerper {inf.get('belegt_m2')} m2, Hub {hub:.3f} m, Rest auf einem Niveau {(inf.get('koerper') or {}).get('rest_m2')} m2", flush=True)
        if inf.get("belegt_m2", 0) > 0 and hub >= 0.05: BELEGT.append(w)
    pruef(len(BELEGT) >= 2, f"neu: fotokantenbelegte Koerper bleiben mit ihrer Tiefe stehen (Hub >= 0,05 m) in {BELEGT} - nicht alles platt")

# (1b) Rueckprojektions-Tor auf echten Ausschnitten: der reine Fotobeleg (ohne Quaderraster) verliert dort Fotokanten-Recall -> muss abgelehnt werden;
#      identischer Kandidat -> angenommen; ganz verdeckte Platte (felder ueber alles) -> angenommen ohne Messung
if os.path.exists(FIX) and "netz_tor" in dir(FK):
    abgelehnt = []
    for w in waende:
        K = D[f"kanten_{w}"]; fi = os.path.join(TMP, f"{w}.npz"); fn = os.path.join(TMP, f"{w}_neu.npz")
        if not os.path.exists(fn): continue
        ok_, me_ = FK.netz_tor(fi, fn, None, [], kanten=K)
        print(f"    info netz_tor {w}: {ok_} {me_}", flush=True)
        if not ok_: abgelehnt.append(w)
        ok2, _ = FK.netz_tor(fi, fi, None, [], kanten=K)
        pruef(ok2, f"{w} netz_tor: identischer Kandidat angenommen (nie schlechter = gleich gut)")
        ok3, me3 = FK.netz_tor(fi, fn, None, [(-1e3, 1e3, -1e3, 1e3)], kanten=K)
        pruef(ok3 and me3.get("sichtbar_m2", 1) < 1, f"{w} netz_tor: ganz verdeckte Basisplatte angenommen ({me3.get('grund')})")
    pruef(len(abgelehnt) >= 1, f"netz_tor lehnt Kandidaten mit Recall-Verlust ab: {abgelehnt}")
else: pruef(False, "netz_tor fehlt (fassaden_kette.netz_tor)")

# (2) Gegenprobe ohne Kanten
Zg = dict(rel=np.full((40, 40), 0.1, np.float32), px=0.05, u0=0.0, z0=0.0, a=np.zeros(3), t=np.array([1.0, 0, 0]), n=np.array([0, 1.0, 0]))
Zg["rel"][10:20, 10:20] += 0.1; fg = os.path.join(TMP, "gegen.npz"); np.savez_compressed(fg, **Zg)
r = PW.relief_kanten_beleg(fg, os.path.join(TMP, "gegen_o.npz"), None, nur_belegt=True) if "nur_belegt" in inspect.signature(PW.relief_kanten_beleg).parameters else {}
pruef(r.get("unveraendert") and "keine Fotokanten" in str(r.get("grund")), f"Gegenprobe ohne Fotokanten: unveraendert mit Grund ({r.get('grund')})")

# (3) Laufzeit mit Mock: Verdrahtung wand_vorbereiten -> netz_relief_beleg -> Quellen-Waechter
def lauf(quader, kanten_da, env=None, tor=True):
    od = tempfile.mkdtemp(prefix="tor78_obj_", dir=TMP); os.makedirs(os.path.join(od, "relief")); os.makedirs(os.path.join(od, "audit"))
    oj = os.path.join(od, "objekt.json"); json.dump({"stl_massstab": 87}, open(oj, "w"))
    w = dict(name="wx", quader=quader); json.dump({"waende": [w]}, open(os.path.join(od, "audit", "fassaden_kette.json"), "w"))
    np.savez_compressed(os.path.join(od, "relief", "wx_voll.npz"), rel=np.full((20, 20), 0.1, np.float32), px=0.05, u0=0.0, z0=0.0, a=np.zeros(3), t=np.array([1.0, 0, 0]), n=np.array([0, 1.0, 0]))
    aufrufe = []
    alt_q, alt_k, alt_g, alt_t = FK.quadern, FK.kantenbeleg, FK.kantenglatt, FK.netz_tor
    fotos = [f"foto{i}" for i in range(5)]
    def q_(f, o, Z, art, ecken=(False, False), zone=None): aufrufe.append(("quadern", art)); return f, None
    def k_(f, o, art="Relief", nur_belegt=False):
        aufrufe.append(("kantenbeleg", art, nur_belegt))
        if not kanten_da: return f, None
        return f, dict(seite="wand", element=f"{art} test", quelle="putz_wandbild.relief_kanten_beleg", **FK._gq_feld("putz_wandbild", fotos, urteil="relief_kanten_beleg"))
    FK.quadern, FK.kantenbeleg, FK.kantenglatt = q_, k_, (lambda f, o, art="Relief": (f, None))
    FK.netz_tor = lambda fa, fn, o, felder, **k: (aufrufe.append(("netz_tor",)) or (tor, dict(grund="Mock")))
    alt_env = {k: os.environ.get(k) for k in (env or {})}
    os.environ.update(env or {})
    try:
        vb = FK.wand_vorbereiten(w, oj); b = FK.netz_relief_beleg(w, vb)
    finally:
        FK.quadern, FK.kantenbeleg, FK.kantenglatt, FK.netz_tor = alt_q, alt_k, alt_g, alt_t
        for k, v in alt_env.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v
    json.dump([b], open(os.path.join(od, "elemente.json"), "w"))
    return aufrufe, b, QW.pruefen(od)

for q in (True, None):
    try:
        auf, b, E = lauf(q, True)
        pruef(("kantenbeleg", "Netzrelief", True) in auf and any(a[0] == "quadern" for a in auf), f"quader {q}: wand_vorbereiten ruft Quaderraster + kantenbeleg(nur_belegt) ({auf})")
        pruef(not E["rot"] and GQ.gueltig(b.get("gestalt_quelle"))[0], f"quader {q}: Relief-Beleg mit gueltiger gestalt_quelle, Quellen-Waechter gruen (rot {len(E['rot'])})")
        pruef("Netz der dichten Wolke (Hoehenbild 5 cm) nur Tiefenwert" in b.get("quelle", ""), "Beleg nennt die Wolke nur als Tiefenwert (Rolle Hoehe)")
    except Exception as e: pruef(False, f"quader {q}: Laufzeit-Test abgestuerzt {type(e).__name__}: {e}")
try:
    auf, b, E = lauf(True, False)
    pruef(len(E["rot"]) == 1 and "gestalt_quelle" not in b, "ohne Fotokanten-Urteil bleibt der Relief-Beleg ROT (kein stilles Gruen)")
    auf, b, E = lauf(True, True, tor=False)
    pruef(len(E["rot"]) == 1 and "gestalt_quelle" not in b and ("netz_tor",) in auf, "Rueckprojektions-Tor lehnt ab -> alter Weg, Relief-Beleg bleibt ROT (nie schlechter)")
    auf, b, E = lauf(True, True, env={"NETZ_RELIEF_FREI": "1"})
    pruef(len(E["rot"]) == 1 and not any(a[0] == "kantenbeleg" for a in auf), "NETZ_RELIEF_FREI=1 = alter Weg: kein Kantenbeleg auf quader True, Beleg rot")
except Exception as e: pruef(False, f"Gegenprobe Laufzeit abgestuerzt {type(e).__name__}: {e}")

# (4) Klasse B: Quaderraster-gestalt_quelle
try:
    ffn = os.path.join(TMP, "fein"); os.makedirs(os.path.join(ffn, "ortho_f09_einzeln"))
    json.dump({"fassaden": [{"id": "f09", "o": [0.0, 0.0], "n": [0.0, 1.0]}]}, open(os.path.join(ffn, "fassaden.json"), "w"))
    oj = os.path.join(TMP, "objB.json"); json.dump({"fassade_fein": ffn}, open(oj, "w"))
    Zb = dict(rel=np.zeros((10, 10), np.float32), px=0.1, u0=0.0, z0=0.0, a=np.zeros(3), t=np.array([1.0, 0, 0]), n=np.array([0, 1.0, 0]))
    for i in range(2): open(os.path.join(ffn, "ortho_f09_einzeln", f"bild{i}.png"), "w").close()
    g2 = FK._quader_gq(Zb, oj, dict(fotos=2, fassade="f09"))
    for i in range(2, 5): open(os.path.join(ffn, "ortho_f09_einzeln", f"bild{i}.png"), "w").close()
    g5 = FK._quader_gq(Zb, oj, dict(fotos=5, fassade="f09"))
    pruef(g2 == {} and GQ.gueltig(g5.get("gestalt_quelle"))[0], f"Quaderraster: 2 Fotos -> keine gestalt_quelle, 5 Fotos -> gueltig ({(g5.get('gestalt_quelle') or {}).get('id')})")
    pruef(FK._quader_gq(Zb, oj, dict(fotos=9, fassade="f09")) == {}, "Quaderraster: mehr Fotos im Raster als Einzelbilder der Fassade -> kein Beleg (passt nicht)")
except Exception as e: pruef(False, f"Klasse B abgestuerzt {type(e).__name__}: {e}")

# (5) Quelltext ohne Einzelfall-Literale
for fn_ in [f_ for f_ in (getattr(FK, "netz_relief_beleg", None), PW.relief_kanten_beleg) if f_ is not None]:
    src = "\n".join(l.split("#")[0] for l in inspect.getsource(fn_).split("\n")[1:] if not l.strip().startswith(("\"", "'")))
    lit = re.findall(r"['\"](w0\d|f0\d|eigen__\w+|IMG_\d+|schwabentor[\w-]*)['\"]", src)
    pruef(not lit, f"{fn_.__name__}: keine Wand-/Foto-Literale ({lit})")

print(f"test_netz_relief_fotobeleg: {len(oks)} ok, {len(fehler)} rot", flush=True)
sys.exit(1 if fehler else 0)
