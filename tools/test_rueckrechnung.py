#!/usr/bin/env python3
"""test_rueckrechnung.py - rote Proben fuer tools/rueckrechnung.py (Rueckrechnung baut Mass, 03.12.2026). Synthetisch, CPU, < 2 s, im Schnelltest.

Messmodell (wie kante_signiert.messen je Foto und Richtung): d = s_fr x (p - wahr) + Lageversatz_f(Richtung) + Rauschen; Probe p + delta.
  A falscher Start (zu klein / zu gross) -> 'konvergiert', Endwert innerhalb 1 cm der Wahrheit, Weg protokolliert
  B richtiger Start -> 'bestaetigt', Wert unveraendert (Gegenprobe: keine Wanderung)
  C keine Empfindlichkeit (s = 0, kontrastlos) -> 'kein Urteil', Start bleibt
  D unscharfe Messung (grosses Rauschen, |k| < 2 SE) -> 'kein Urteil' statt 'bestaetigt' (SE_MAX_M)
  E falsches Vorzeichen der Wirkung (Messung zieht weg) -> 'nicht konvergiert', Start bleibt (KET52-Lehre: nie ohne Konvergenz aendern)
  F Grenze (Mass muss positiv bleiben) -> 'abgebrochen: am Rand', Start bleibt
  G Lagefehler je Foto (Verschiebung links +t / rechts -t, wirkt wie Parallaxe) mit einseitiger Empfindlichkeit: ohne Nullniveau verzerrt,
    mit Nullniveau (Referenzteil) richtig - paare_mit_null
  H Sprung gekappt auf SPRUNG_MAX x delta (Vertrauensbereich der Linearisierung)
  I Nullniveau aendert die Empfindlichkeit nicht (beide Glieder gleich verschoben)
"""
import os, sys
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np
import rueckrechnung as RR

F = 0


def pruef(ok, text):
    global F
    print(("  ok   " if ok else "  ROT  ") + text)
    if not ok: F += 1


R = ("oben", "unten", "links", "rechts")


def welt(wahr, s_je, rausch=0.0, lage=None, seed=0, mpx=0.005):
    """-> mess(p, delta) fuer RR.schleife und die rohen Paare. s_je {foto: {richtung: s}}, lage {foto: t} (Bildverschiebung in m: links -t, rechts +t)."""
    rng = np.random.default_rng(seed); eps = {(f, r): rng.normal(0, rausch) for f in s_je for r in R}

    def e(p, f):
        t = (lage or {}).get(f, 0.0)
        return dict(m_je_px=mpx, je_richtung={r: dict(d_m=round(s_je[f][r] * (p - wahr) + {"links": -t, "rechts": t}.get(r, 0.0) + eps[(f, r)], 6)) for r in R if r in s_je[f]})

    def paare(p, d): return {f: (e(p, f), e(p + d, f)) for f in s_je}

    def ref(p): return {f: RR.null_aus_messung(dict(je_richtung={r: dict(d_m={"links": -(lage or {}).get(f, 0.0), "rechts": (lage or {}).get(f, 0.0)}.get(r, 0.0)) for r in R})) for f in s_je}
    return paare, ref


S5 = {f"f{i}": {r: 1.0 for r in R} for i in range(5)}
paare, _ = welt(0.10, S5)
mess = lambda p, d: RR.wirkprobe(paare(p, d), d)

print("A falscher Start")
for p0 in (0.04, 0.16):
    r = RR.schleife(mess, p0, 0.03)
    pruef(r["status"] == "konvergiert" and abs(r["p_end"] - 0.10) < 0.01 and r["geaendert"], f"Start {p0}: {r['status']} -> {r['p_end']} (wahr 0,10), Weg {[w['p'] for w in r['weg']]}")

print("B richtiger Start")
r = RR.schleife(mess, 0.10, 0.03)
pruef(r["status"] == "bestaetigt" and r["p_end"] == 0.10 and not r["geaendert"], f"Start 0,10: {r['status']} -> {r['p_end']}")

print("C keine Empfindlichkeit")
paare0, _ = welt(0.10, {f: {r: 0.0 for r in R} for f in S5})
r = RR.schleife(lambda p, d: RR.wirkprobe(paare0(p, d), d), 0.04, 0.03)
pruef(r["status"] == "kein Urteil" and r["p_end"] == 0.04 and not r["geaendert"], f"s = 0: {r['status']} -> {r['p_end']} ({r['grund'][:60]})")

print("D unscharfe Messung")
pu, _ = welt(0.10, {f: {r: 0.3 for r in R} for f in S5}, rausch=0.03, seed=3)
r = RR.schleife(lambda p, d: RR.wirkprobe(pu(p, d), d), 0.10, 0.03)
pruef(r["status"] in ("kein Urteil", "nicht konvergiert") and r["p_end"] == 0.10, f"Rauschen 3 cm, s 0,3: {r['status']} -> {r['p_end']} SE {r['weg'][-1]['se_m']}")

print("E falsches Vorzeichen (Messung zieht weg)")
r = RR.schleife(lambda p, d: dict(urteil="messbar", korrektur_m=round(0.5 * (p - 0.10) - 0.01, 4), se_m=0.002, n=10), 0.08, 0.03)
pruef(r["status"] == "nicht konvergiert" and r["p_end"] == 0.08 and not r["geaendert"], f"divergent: {r['status']} -> {r['p_end']} Weg {[w['p'] for w in r['weg']]}")

print("F Grenze")
r = RR.schleife(lambda p, d: dict(urteil="messbar", korrektur_m=-0.2, se_m=0.002, n=10), 0.05, 0.03, unten=0.05)
pruef(r["status"] == "abgebrochen: am Rand" and r["p_end"] == 0.05, f"Korrektur ueber die Untergrenze: {r['status']}")

print("G Lagefehler je Foto (einseitige Empfindlichkeit, wie Ausladung in Schraegsicht)")
s_ein = {f"f{i}": {"links": 0.4 + 0.1 * i, "oben": 0.0, "unten": 0.0, "rechts": 0.0} for i in range(6)}
lage = {f"f{i}": 0.02 * (1 if i % 2 else -1) * (1 + i) / 3 for i in range(6)}
pl, ref = welt(0.10, s_ein, lage=lage)
ohne = RR.wirkprobe(pl(0.04, 0.05), 0.05); mit = RR.wirkprobe(pl(0.04, 0.05), 0.05, null=ref(0.04))
pruef(ohne["korrektur_m"] is not None and abs(ohne["korrektur_m"] - 0.06) > 0.005, f"ohne Nullniveau verzerrt: {ohne['korrektur_m']} (wahr 0,06)")
pruef(mit["korrektur_m"] is not None and abs(mit["korrektur_m"] - 0.06) < 0.002, f"mit Nullniveau richtig: {mit['korrektur_m']} (wahr 0,06)")
r = RR.schleife(lambda p, d: RR.wirkprobe(pl(p, d), d, null=ref(p)), 0.04, 0.05)
pruef(r["status"] == "konvergiert" and abs(r["p_end"] - 0.10) < 0.005, f"Schleife mit Nullniveau: {r['status']} -> {r['p_end']}")

print("H Sprung gekappt")
r = RR.schleife(mess, -0.40, 0.03)
w0 = r["weg"][0]
pruef(w0.get("gekappt") and abs(w0["schritt_m"] - RR.SPRUNG_MAX * 0.03) < 1e-6, f"erster Schritt {w0.get('schritt_m')} = {RR.SPRUNG_MAX} x delta (gekappt), Status {r['status']}")

print("I Nullniveau laesst die Empfindlichkeit")
a, b = pl(0.04, 0.05)["f1"]; a2, b2 = RR.paare_mit_null({"f1": (a, b)}, {"f1": {"links": 0.3}})["f1"]
pruef(abs((b2["je_richtung"]["links"]["d_m"] - a2["je_richtung"]["links"]["d_m"]) - (b["je_richtung"]["links"]["d_m"] - a["je_richtung"]["links"]["d_m"])) < 1e-9,
      "Differenz Probe - Basis unveraendert")

print("FEHLER:", F)
sys.exit(1 if F else 0)
