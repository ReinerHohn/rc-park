#!/usr/bin/env python3
"""test_finder_geschwister_luecke.py - Finder nennt ein FEHLENDES Ringbauteil (Gesims/Band) beim Namen (19.12.2026, Gesimsband Uhrgeschoss Schwabentor).

Anlass: Kurzkette kurz_20261219_092236 - Gesims f00/f01/f03 bei z 26,8-28,1 gebaut, an f02 keines (linien_bauteile: Kante z 27,59 aus 4 Fotos, Ausladung
unbestimmt). Der Finder sah die Stelle (fehlt_kante Ost z 26,57-27,59, 20 Fotos, #39), beschriftete sie aber 'eckquader_z256-301' (naechstes VORHANDENES
Teil) - die Arbeitsliste schickte so niemanden zum Gesims. Attrappe: quadratischer Turm 11 x 11 m, Gesims auf drei Waenden, Befund an der vierten.
Nullkontrollen: eigene Wand traegt das Band / andere Hoehe / nur eine Nachbarwand / zuviel_kante / nur kurze Stuecke (Verdachung) -> kein Vermerk.
CPU, ohne Daten, < 1 s."""
import os, sys, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF

F = []
def pruefe(c, t):
    print(("OK     " if c else "FEHLER ") + t)
    if not c: F.append(t)

H = 5.5
def wand(o, d, n, baender):
    return dict(o=o, d=d, n=n, zone=[-H, H, 0.0, 37.0], bauteile=[dict(typ=t, u0=u0, u1=u1, z0=z0, z1=z1) for t, u0, u1, z0, z1 in baender])
G = [("gesims", -5.4, 5.4, 26.85, 28.06)]
FASS = {"f00": wand([H, 0], [0, 1], [1, 0], G), "f01": wand([-H, 0], [0, -1], [-1, 0], G),
        "f02": wand([0, -H], [1, 0], [0, -1], []), "f03": wand([0, H], [-1, 0], [0, 1], G)}
def befund(art="fehlt_kante", z0=26.57, z1=27.59, y=-H - 0.1, vermerk=None):
    b = dict(id=39, art=art, mitte=[0.0, y, 0.5 * (z0 + z1)], kasten=[[-2.7, y - 0.2, z0], [1.9, y + 0.2, z1]], bauteil="eckquader_z256-301")
    if vermerk: b["bauteil_vermerk"] = vermerk
    return b

# 1) Fall Schwabentor: Gesims an f00/f01/f03, Befund an f02 -> Vermerk mit Wand und Geschwistern
b = befund(vermerk="alter Vermerk"); n = AF.geschwister_luecke([b], FASS)
gl = b.get("geschwister_luecke") or {}
pruefe(n == 1 and gl.get("wand") == "f02", f"fehlendes Gesims an f02 erkannt (n {n}, wand {gl.get('wand')})")
pruefe(gl.get("geschwister") == ["f00", "f01", "f03"] and gl.get("typ") == "gesims", f"Geschwister f00/f01/f03, typ gesims ({gl.get('geschwister')}, {gl.get('typ')})")
pruefe(b.get("bauteil_vermerk", "").startswith("GESCHWISTER-LUECKE") and "alter Vermerk" in b["bauteil_vermerk"], "Vermerk vorangestellt, alter Vermerk bleibt")
pruefe(b.get("bauteil") == "eckquader_z256-301", "Beschriftung (Element-ID) bleibt unveraendert - nur Zusatz")
pruefe("KET104" in gl.get("text", ""), "Text nennt die Belegpflicht (Ausladung nur aus eigenen Fotos)")

# 2) Nullkontrolle: eigene Wand traegt das Band
F2 = copy.deepcopy(FASS); F2["f02"]["bauteile"] = [dict(typ="gesims", u0=-5.4, u1=5.4, z0=26.9, z1=27.9)]
b = befund(); pruefe(AF.geschwister_luecke([b], F2) == 0 and "geschwister_luecke" not in b, "Null: Band an der eigenen Wand -> kein Vermerk")
# 3) andere Hoehe
b = befund(z0=15.0, z1=16.0); pruefe(AF.geschwister_luecke([b], FASS) == 0, "Null: Befund z 15-16 (kein Geschwisterband dort) -> kein Vermerk")
# 4) nur eine Nachbarwand
F4 = copy.deepcopy(FASS); F4["f01"]["bauteile"] = []; F4["f03"]["bauteile"] = []
b = befund(); pruefe(AF.geschwister_luecke([b], F4) == 0, "Null: nur EINE Nachbarwand mit Band -> kein Vermerk (Einzelbauteil moeglich)")
# 5) falsche Art
b = befund(art="zuviel_kante"); pruefe(AF.geschwister_luecke([b], FASS) == 0, "Null: zuviel_kante -> kein Vermerk")
# 6) nur kurze Stuecke (Verdachung/Sturz) bei den Nachbarn
F6 = copy.deepcopy(FASS)
for k in ("f00", "f01", "f03"): F6[k]["bauteile"] = [dict(typ="gesims", u0=0.0, u1=1.5, z0=26.85, z1=28.06)]
b = befund(); pruefe(AF.geschwister_luecke([b], F6) == 0, "Null: Nachbarn nur mit kurzen Stuecken (< halbe Wand) -> kein Vermerk")
# 7) Befund weit vor der Wand (anderer Koerper) -> keine Wand, kein Vermerk
b = befund(y=-H - 4.0); pruefe(AF.geschwister_luecke([b], FASS) == 0, "Null: Befund 4 m vor der Wand (anderer Koerper) -> kein Vermerk")
# 8) keine Fassaden -> 0, kein Absturz
pruefe(AF.geschwister_luecke([befund()], None) == 0, "ohne linien_auto: 0, kein Absturz")

print(f"{'ROT' if F else 'GRUEN'}: {len(F)} Fehler")
sys.exit(1 if F else 0)
