#!/usr/bin/env python3
"""test_galerie_eine_strebe.py - fester Test (11.12.2026, Abweichungsliste V3 Rang 4 "Nord-Galerie-Konsolen", Planschritt P-J).
Befund (Rueckprojektion kurz_20261210_230349 auf Foto IMG_20261123_153341 / 113514): unter jeder Konsole der Nordgalerie stehen ZWEI Streben -
bauteile.vorbauten_aus_json baut eine Strebe im Konsolen-Zweig (ebenen_masse konsolen.lage, Fuss streben.z_fuss 8,97 aus den triangulierten Kanten)
UND eine im Baustein Wand.galerie (galerie_punkte, Fuss aus dem Sweep 9,34). Die Orte liegen 0,08-0,14 m auseinander, die Fuesse 0,37 m -> doppelte
Umrisse, dicke Strebe. Am Foto: je Konsole EINE Strebe (Wandfuss an der Mauerkante -> Kopf unter dem Kragbalken an der Front).
Weg (Schalter GALERIE_STREBE_EINE, Standard aus = bisheriger Bau, weil der Finder gepaart keinen Gewinn misst, Doku galerie_konsolen_1211.md):
  'kanten' = Strebe aus dem Konsolen-Zweig bleibt, Wand.galerie baut nur die Balkenkoepfe (nur_koepfe=True);
  'fotos'  = Konsolen-Zweig ohne Strebe, Wand.galerie-Strebe mit dem Fuss aus den Kanten, wenn galerie_punkte keinen einigen Fuss hat.
Geprueft am Baustein (ohne Kettendaten):
  1. Standard (nur_koepfe nicht gesetzt) baut wie bisher (Volumen gleich dem Aufruf ohne den neuen Parameter).
  2. nur_koepfe=True: unterhalb der Balkenkoepfe kein Holz mehr (keine Strebe), die Koepfe bleiben.
  3. ROTE PROBE: mit Streben liegt Holz unter den Koepfen (sonst misst Test 2 nichts).
  4. vorbauten_aus_json enthaelt beide Schalterzweige (Quelltext), Standard ohne Schalter unveraendert.
< 2 s, CPU."""
import os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import bauteile as B
from manifold3d import Manifold as M

F = []
def pruef(ok, t):
    print(("  ok     " if ok else "  FEHLER ") + t)
    if not ok: F.append(t)

W = B.Wand((0.0, 0.0), (10.0, 0.0), (0.0, -5.0))
KN = dict(h=0.21, b=0.56)
ARGS = dict(pfosten=[0.3, 4.0, 7.7], streben=[0.6, 2.2, 3.8, 5.4, 7.0], z_fuss=8.97, b=0.26, tafeln=False, knaggen=True, w_wand=-0.05, bruestung=False,
            b_strebe=0.26, knagge_dicke=0.07, konsolen=KN)
z_boden = 10.65

def unter(g, z):
    """Volumen des Koerpers unterhalb der Hoehe z (Wandrahmen: z ist Weltachse z)."""
    box = M.cube((40.0, 40.0, z + 20.0)).translate((-20.0, -20.0, -20.0))
    return (g ^ box).volume()

alt = W.galerie(0.0, 8.3, z_boden, 11.97, 15.9, 1.3, **ARGS)
std = W.galerie(0.0, 8.3, z_boden, 11.97, 15.9, 1.3, nur_koepfe=False, **ARGS)
eins = W.galerie(0.0, 8.3, z_boden, 11.97, 15.9, 1.3, nur_koepfe=True, **ARGS)
z_kopf_unten = z_boden - KN["h"] - 0.005
pruef(abs(alt.volume() - std.volume()) < 1e-9, "Standard baut wie bisher (Volumen %.4f = %.4f)" % (alt.volume(), std.volume()))
pruef(unter(alt, z_kopf_unten) > 0.2, "ROTE PROBE: mit Streben liegt Holz unter den Balkenkoepfen (%.3f m3)" % unter(alt, z_kopf_unten))
pruef(unter(eins, z_kopf_unten) < 1e-6, "nur_koepfe: kein Holz unter den Balkenkoepfen (%.6f m3)" % unter(eins, z_kopf_unten))
koepfe = unter(eins, z_boden) - unter(eins, z_kopf_unten)
pruef(koepfe > 5 * 0.9 * KN["h"] * KN["b"] * 1.0, "nur_koepfe: 5 Balkenkoepfe bleiben (%.3f m3 im Kopfband)" % koepfe)
src = open(os.path.join(H, "bauteile.py"), encoding="utf-8").read()
pruef('GALERIE_STREBE_EINE' in src and 'nur_koepfe=nur_koepfe_' in src and '== "fotos"' in src and '== "kanten"' in src,
      "vorbauten_aus_json: Schalter GALERIE_STREBE_EINE mit beiden Zweigen 'kanten'/'fotos'")
print("FEHLER: %d" % len(F) if F else "ALLES OK")
sys.exit(1 if F else 0)
