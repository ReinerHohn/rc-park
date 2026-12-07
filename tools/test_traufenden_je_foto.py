#!/usr/bin/env python3
"""test_traufenden_je_foto.py - TOR125 (07.12.2026): Traufenden des Vordachs JE FOTO messen, Verdeckung benennen, Fotos uneinig -> nicht bauen.

Befund (Bestenlisten-Tor, Kennung bestenliste@x3.5y19.2z18.2): Nord-Vordach rechtes Ende in main1207c/kurz1207e 1,4 m kuerzer als in main1206d
(u1 4,83 -> 3,105; unsymmetrisch False -> True; As_r 1,725 -> 0,125). Ursache (gemessen je Foto, tools/testdaten/traufenden_f00_zwei_fotowahlen.npz):
traufenden() nahm je 0,05-m-Abschnitt den MEDIAN der Traufkante ueber alle Fotos und liess das Ende dort, wo dieser Median von der Mitte aus zum ersten Mal
unter die halbe Kantenhoehe faellt. Rechts verdeckt das Nachbarhaus die Traufkante in 5-6 von 12 Fotos (je Foto an anderer Stelle, Parallaxe: Ende je Foto
-2,1 .. -0,6 m), der Median lag dort 1,2 m lang knapp an der Schwelle (1206d: 0,26 gegen 0,249 = Glueck; 1207e: 0,24 gegen 0,262 -> Ende 1,4 m zu frueh).
Ein Foto mehr/weniger (Fotowahl) kippt das Ende. KLASSE: jede Bauteilende-Messung, die verdeckte Fotos mitzaehlt und kein Einzelfoto-Ende kennt.
Fix: Ende je Foto (zusammenhaengende Kante von der Mitte aus), ein Ende gilt als VERDECKT, wenn >= MIN_FOTOS andere Fotos die Kante um mehr als ein
Messfenster weiter sehen (positiver Beleg schlaegt fehlende Kante); Ende = Median der unverdeckten; Streuung > Messfenster -> uneinig -> kein Ende (None + Grund).
Unsymmetrisch nur, wenn die Fotos, die BEIDE Enden sehen, paarweise einig sind (Differenz je Foto hebt Lage-/Massstabsfehler des Fotos auf).
Synthetisch + Aufzeichnung (netzfrei, < 5 s). rc 0 = gruen."""
import os, sys, re, inspect
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import vordach_profil as V

F = []
def pruef(ok, was):
    print(("ok   " if ok else "FEHLER ") + was)
    if not ok: F.append(was)


class Aufnahme:
    """Foto-Ersatz: traufe(p) liefert die Traufkanten-Hoehe am Abschnittsmittel u = (u0 + u1) / 2 aus einer Zeile (aufgezeichnet oder synthetisch)."""
    def __init__(s, name, us, zeile): s.name, s.us, s.z = name, np.asarray(us, float), np.asarray(zeile, float)
    def traufe(s, p, n=7, ausserhalb=0.0, **kw):
        u = 0.5 * (p["u0"] + p["u1"]); i = int(np.argmin(np.abs(s.us - u))); v = s.z[i]
        return ausserhalb if not np.isfinite(v) else float(v)


hyp = lambda q: dict(u0=-4.0, u1=4.0, w_a=0.0, w_t=1.0, z_t=16.7, z_a=20.2, c=0.0, As=1.0)


def te(FO, Kb): return V.traufenden(FO, hyp, {}, Kb)


# ---------- 1) AUFZEICHNUNG: echte Traufkanten-Matrix zweier Fotowahlen (main1206d / kurz1207e, Nord-Vordach f00) ----------
D = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "testdaten", "traufenden_f00_zwei_fotowahlen.npz"))
E = {}
for k in ("main1206d", "kurz1207e"):
    us, M, nm, kb = D[k + "_us"], D[k + "_M"], D[k + "_namen"], D[k + "_kb"]
    E[k] = te([Aufnahme(str(n), us, r) for n, r in zip(nm, M)], dict(u0=float(kb[0]), u1=float(kb[1])))
    r = E[k]; print(f"  {k}: links {r['links']} rechts {r['rechts']} s {r['s']} unsymmetrisch {r.get('unsymmetrisch')} | {r.get('grund_rechts', '')}")
pruef(E["kurz1207e"]["rechts"] is not None and E["kurz1207e"]["rechts"] > -0.3,
      f"kurz1207e: rechtes Traufende nicht mehr 1,4 m im Kasten (war -1,375 durch verdeckte Fotos), jetzt {E['kurz1207e']['rechts']}")
pruef(E["kurz1207e"].get("unsymmetrisch") is False, "kurz1207e: Vordach symmetrisch (Fotos, die beide Enden sehen, sind paarweise einig)")
pruef(E["main1206d"].get("unsymmetrisch") is False, "main1206d: symmetrisch (Gegenprobe: guter Stand bleibt symmetrisch)")
s6, s7 = E["main1206d"]["s"], E["kurz1207e"]["s"]
pruef(s6 is not None and s7 is not None and abs(s6 - s7) <= 0.1, f"STABIL gegen die Fotowahl: seitlicher Ueberstand 1206d {s6} vs 1207e {s7} (<= 0,1 m; vorher 0,35 vs 0,0)")
pruef(all(E[k]["s"] is not None and E[k]["s"] <= 0.45 for k in E), f"Ueberstand nicht breiter als Bestand 1206d (0,35) + 0,1: {[E[k]['s'] for k in E]} (erster Fix mittelte die Seiten -> 0,50/0,525, linkes Ende im Sandsteinpfeiler, Bestenliste x4.8y12.0z16.3)")
for k in E:
    vd = [j for j in E[k].get("je_foto", []) if j.get("verdeckt_rechts")]
    pruef(len(vd) >= 3 and all("weiter" in j["verdeckt_rechts"] for j in vd), f"{k}: verdeckte Fotos rechts benannt mit Grund ({len(vd)}: {', '.join(j['foto'][-12:] for j in vd)})")

# ---------- 2) SYNTHETISCH: viele Varianten in EINEM Test ----------
rng = np.random.default_rng(7)
us = np.round(np.arange(-5.0, 5.0 + 1e-6, 0.05), 3); Kb = dict(u0=-3.8, u1=3.8)


def satz(n, links, rechts, verdeckt=(), seite="rechts", rauschen=0.04, enden_streu=0.08, verd_von=None):
    """n Fotos; Kante von Kb.u0 - links bis Kb.u1 + rechts (je Foto Ende +- enden_streu), Hoehe je Foto 0,4..0,9; verdeckt = Fotos, deren Kante auf 'seite'
    ab verd_von[i] (je Foto andere Stelle, Parallaxe) bis zum Suchrand fehlt (Nachbarhaus davor)."""
    FO = []
    for i in range(n):
        h = rng.uniform(0.4, 0.9); a = Kb["u0"] - links + rng.normal(0, enden_streu); b = Kb["u1"] + rechts + rng.normal(0, enden_streu)
        z = np.where((us >= a) & (us <= b), h, 0.0) + rng.normal(0, rauschen, len(us))
        if i in verdeckt:
            v = verd_von[i]
            z[(us >= v) if seite == "rechts" else (us <= v)] = rng.normal(-0.1, 0.05, ((us >= v) if seite == "rechts" else (us <= v)).sum())
        FO.append(Aufnahme(f"s{i:02d}", us, z))
    return FO


faelle = []
# a) rechts verdeckt in 6 von 12 Fotos (Ende je Foto 1,0..2,2 m im Kasten) - wahres Ende 0,4/0,4
faelle.append(("rechts verdeckt 6/12", satz(12, 0.4, 0.4, verdeckt=range(6), verd_von={i: Kb["u1"] - 1.0 - 0.24 * i for i in range(6)}), 0.4, 0.4, False))
# b) links verdeckt 5 von 11, wahres Ende 0,3/0,3
faelle.append(("links verdeckt 5/11", satz(11, 0.3, 0.3, verdeckt=range(5), seite="links", verd_von={i: Kb["u0"] + 0.8 + 0.3 * i for i in range(5)}), 0.3, 0.3, False))
# c) Gegenprobe ohne Verdeckung: Ergebnis wie bisher (0,35/0,35)
faelle.append(("ohne Verdeckung", satz(10, 0.35, 0.35), 0.35, 0.35, False))
# d) WAHR unsymmetrisch (alle Fotos einig): rechts endet 0,3 m im Kasten, links 0,45 daneben -> muss unsymmetrisch bleiben
faelle.append(("wahr unsymmetrisch", satz(10, 0.45, -0.3), 0.45, -0.3, True))
# e) wahr unsymmetrisch UND rechts verdeckt in 4 von 10 (Verdeckung weiter innen)
faelle.append(("unsymmetrisch + verdeckt", satz(10, 0.45, -0.3, verdeckt=range(4), verd_von={i: Kb["u1"] - 1.5 - 0.3 * i for i in range(4)}), 0.45, -0.3, True))
for nm, FO, el, er, asym in faelle:
    r = te(FO, Kb)
    ok = (r["links"] is not None and r["rechts"] is not None and abs(r["links"] - el) <= 0.15 and abs(r["rechts"] - er) <= 0.15 and r.get("unsymmetrisch") is asym)
    pruef(ok, f"synthetisch '{nm}': links {r['links']} (soll {el}) rechts {r['rechts']} (soll {er}) unsymmetrisch {r.get('unsymmetrisch')} (soll {asym})")

# f) UNEINIG: unverdeckte Enden streuen ueber 1,5 m (kein Verdeckungsmuster) -> rechts None mit Grund, nicht gebaut
FO = []
for i, e in enumerate((-1.0, -0.5, 0.0, 0.5, 1.0)):
    z = np.where((us >= Kb["u0"] - 0.3) & (us <= Kb["u1"] + e), 0.6, 0.0); FO.append(Aufnahme(f"u{i}", us, z))
r = te(FO, Kb)
pruef(r["rechts"] is None and "uneinig" in r.get("grund_rechts", "") and r.get("unsymmetrisch") is False,
      f"Fotos uneinig rechts -> kein Ende (None), Grund sichtbar: '{r.get('grund_rechts')}'")
pruef(r["links"] is not None and abs(r["links"] - 0.3) <= 0.1, f"... links (einig) bleibt gemessen: {r['links']}")
# g) NICHTS GEFUNDEN: keine Traufkante -> None + Grund (nie still)
r = te([Aufnahme(f"n{i}", us, rng.normal(0, 0.03, len(us))) for i in range(6)], Kb)
pruef(r["links"] is None and r["rechts"] is None and r.get("grund_links") and r.get("grund_rechts"), f"keine Kante -> None mit Grund: '{r.get('grund_rechts')}'")
# h) zu wenige Fotos sehen das Ende (2 unverdeckt) -> None + Grund
r = te(satz(5, 0.4, 0.4, verdeckt=range(3), verd_von={i: Kb["u1"] - 1.0 - 0.3 * i for i in range(3)}), Kb)
pruef(r["rechts"] is None and "Fotos" in r.get("grund_rechts", ""), f"nur 2 Fotos sehen das rechte Ende unverdeckt (Verdeckung nicht belegbar) -> None: '{r.get('grund_rechts')}'")

# ---------- 3) QUELLTEXT: keine Einzelfall-Literale (Fotonamen, Objekt, feste Ende-Werte) ----------
pruef(hasattr(V, "traufenden_konsens"), "vordach_profil.traufenden_konsens vorhanden (Ende je Foto -> Konsens)")
src = inspect.getsource(V.traufenden) + (inspect.getsource(V.traufenden_konsens) if hasattr(V, "traufenden_konsens") else "")
code = "\n".join(l.split("#")[0] for l in src.splitlines())
pruef(not re.search(r"schwab|IMG_|commons|od_\d|f00|1206|1207|4\.48|4\.83|3\.105", code, re.I), "traufenden/traufenden_konsens ohne Einzelfall-Literale")

print("ALLES GRUEN" if not F else f"{len(F)} ROT"); sys.exit(1 if F else 0)
