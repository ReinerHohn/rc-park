#!/usr/bin/env python3
"""test_synth_pruefsatz.py - Kurztest fuer tests/synth_pruefsatz.py (synthetischer Pruefsatz 'gleiche Arten', 03.12.2026). Ohne GPU-Pflicht, < 30 s.
  1. Szene: jeder Stand weicht von der Referenz GENAU in den geplanten Bauteilgruppen ab (Geometrie-Pruefsumme je Zone); jeder Befund zeigt auf eine
     geaenderte Gruppe seines Stands; Verteilung der Arten = echter Pruefsatz (ECHT_ART gegen tools/testdaten/befund_pruefsatz.json).
  2. Bauart: Referenz-Traufkasten geschlossen (bauart_invarianten ok), Stand A offen (Verstoss 'Kasten offen').
  3. Urteilsweg: welt_urteil ruft test_befund_pruefsatz.neu_urteil/erkannt_neu (kein eigener Zaehler) - kuenstliche Messung: Stand mit F1-Rueckgang in
     der Tuerzone -> 'tuer_b' erkannt, unveraenderte Referenz -> 0 Falschmeldungen; ROTE PROBE ohne Rueckgang -> nicht erkannt.
  4. Messweg (klein, CPU erlaubt): Kostenkarte + Zonenmessung an einem kleinen Foto liefert praez/recall/blick und Phantom fuer fehlende Zonen.
Aufruf: tools/py tools/test_synth_pruefsatz.py   (rc 0 = alles gruen)"""
import os, sys, json, hashlib, tempfile, copy
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(T)
sys.path[:0] = [T, os.path.join(R0, "tests")]
import synth_pruefsatz as SP

F = []
def pruef(ok, t):
    print(("OK   " if ok else "FEHLER ") + t)
    if not ok: F.append(t)


def zh(M, z):
    h = hashlib.sha1()
    for i in SP.zone_ids(M, z): h.update(np.round(M[i]["P"], 6).tobytes())
    return h.hexdigest()


# 1. Szene
R = SP.modell("ref"); ZR = SP.zonen(R)
SOLL = {"A": {"laterne", "spitze", "ortsteine_l", "ortsteine_r", "traufkasten", "tuermchen_dach", "uhr"}, "B": {"dach", "laterne", "spitze", "tuer", "vorbau"}, "C": {"tuer", "uhr"}}
for st in SP.STAENDE:
    M = SP.modell(st); ZM = SP.zonen(M)
    ch = {z.split("~")[0] for z in set(ZR) | set(ZM) if z not in ZR or z not in ZM or zh(R, z) != zh(M, z)}
    pruef(ch == SOLL[st], f"Stand {st} weicht genau in {sorted(SOLL[st])} ab (ist {sorted(ch)})")
    for bid, s, zz, ri, art in SP.BEFUNDE:
        if s == st: pruef(bool(set(zz) & ch), f"Befund {bid} ({art}) zeigt auf eine geaenderte Gruppe von Stand {st}: {zz}")
P = json.load(open(os.path.join(T, "testdaten", "befund_pruefsatz.json")))
mess = {b["id"] for b in P["befunde"] if b.get("messung") and not b.get("strittig")}
pruef(set(SP.ECHT_ART) == mess, f"ECHT_ART = messbare, nicht strittige echte Befunde ({len(mess)})")
from collections import Counter
pruef(Counter(SP.ECHT_ART.values()) == Counter(b[4] for b in SP.BEFUNDE), f"Verteilung der Arten synthetisch = echt: {dict(Counter(SP.ECHT_ART.values()))}")
pruef(len(ZR) >= 60 and sum("~" in z for z in ZR) >= 40, f"Referenz hat Gruppen + Einzelteil-Zonen ({len(ZR)}, davon {sum('~' in z for z in ZR)} Einzelteile)")

# 2. Bauart
import bauart_invarianten as BI
with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as td:
    SP.bauart_stl(R, os.path.join(td, "r")); SP.bauart_stl(SP.modell("A"), os.path.join(td, "a"))
    r, a = BI.pruefen(os.path.join(td, "r", "traufkasten.stl"), "traufkasten"), BI.pruefen(os.path.join(td, "a", "traufkasten.stl"), "traufkasten")
pruef(r["ok"] and not a["ok"] and any("offen" in v for v in a["verstoss"]), f"Bauart Traufkasten: Referenz ok {r['ok']}, Stand A {a['verstoss'][:1]}")

# 3. Urteilsweg mit kuenstlicher Messung (6 Fotos, 3 Richtungen)
import test_befund_pruefsatz as TP
aufrufe = Counter(); _nu, _er = TP.neu_urteil, TP.erkannt_neu
TP.neu_urteil = lambda *a, **k: (aufrufe.update(["neu_urteil"]), _nu(*a, **k))[1]
TP.erkannt_neu = lambda *a, **k: (aufrufe.update(["erkannt_neu"]), _er(*a, **k))[1]


def eintrag(i, f1):
    w = np.radians([-40, -40, 0, 0, 40, 40][i]); return dict(praez=f1, recall=f1, mk_px=900, fk_px=800, sicht_px=5000, blick=[float(np.sin(w)), -float(np.cos(w)), 0.1])


def messung(d, mn, f1_tuer):
    teile = {z: {f"f{i:02d}": eintrag(i, (f1_tuer if z.startswith("tuer") else 0.8) + 0.01 * (i % 3)) for i in range(6)} for z in ZR}
    json.dump(dict(teile=teile), open(os.path.join(d, f"mess_w0_{mn}.json"), "w"))


for tuer_b, soll in ((0.3, True), (0.8, False)):
    SP._GELADEN.clear()
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as d:
        messung(d, "ref", 0.8); messung(d, "A", 0.8); messung(d, "C", 0.8); messung(d, "B", tuer_b)
        u = SP.welt_urteil(d, 0)
    pruef(u["befunde"]["tuer_b"]["erkannt"] is soll and not u["falsch"],
          f"{'Tuer-F1 0,8 -> 0,3' if soll else 'ROTE PROBE Tuer unveraendert'}: tuer_b erkannt {u['befunde']['tuer_b']['erkannt']} (Soll {soll}), Falschmeldungen {len(u['falsch'])}")
pruef(aufrufe["neu_urteil"] > 0 and aufrufe["erkannt_neu"] > 0, f"Urteil ueber test_befund_pruefsatz ({dict(aufrufe)})")
TP.neu_urteil, TP.erkannt_neu = _nu, _er

# 4. Messweg klein (kleine Kamera, ein Foto, zwei Zonen + Phantom)
import synth_szene as S
SP.KAM = dict(f=750.0, W=600, H=800)
k = SP.kameras()[0]; W = SP.wahrheit(0); g = S.foto_entzerrt(W, k, seed=0, pose_grad=SP.POSE_GRAD, s=1, hinter=SP.HIMMEL)
A = SP.modell("A"); KR = SP.kostenkarte(g, R, k); KA = SP.kostenkarte(g, A, k, dmed_fix=KR["dmed"])
pruef(KA["dmed"] == KR["dmed"] and KR["mkp"].sum() > 1000 and KR["fkp"].sum() > 1000, f"Kostenkarte: Modellkanten {int(KR['mkp'].sum())}, Fotokanten {int(KR['fkp'].sum())}, sigma_fest dmed {KR['dmed']:.1f} m")
for z in ("laterne", "dach"):
    U = [p for M in (R, A) for p in (M[j] for j in SP.zone_ids(M, z))]; b = SP._kasten(U, k); kc, _ = SP._ausschnitt(k, b); dpu = S._render(U, kc, 1, False)[0]
    e = SP.zone_messen(g, k, KR, [R[j] for j in SP.zone_ids(R, z)], b, dpu)
    pruef(e is not None and 0 <= e["praez"] <= 1 and len(e["blick"]) == 3 and e["mk_px"] > 0, f"Zone {z} gemessen: {None if e is None else {q: e[q] for q in ('praez', 'recall', 'mk_px', 'fk_px')}}")
z = "ortsteine_r~s8"; U = [R[j] for j in SP.zone_ids(R, z)]; b = SP._kasten(U, k)
if b:
    kc, _ = SP._ausschnitt(k, b); dpu = S._render(U, kc, 1, False)[0]; e = SP.zone_messen(g, k, KA, U, b, dpu, phantom=True)
    pruef(e is None or e.get("phantom") is True, f"Phantom (Zone fehlt in Stand A) im Bereich der Referenz gemessen: {None if e is None else e.get('phantom')}")
print("ERGEBNIS:", "OK" if not F else f"FEHLER {len(F)}"); sys.exit(1 if F else 0)
