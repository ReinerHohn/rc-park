#!/usr/bin/env python3
"""Raehm-Anschluss an das geschweifte Vordach (13.12.2026, Planschritt A, Lauf stein1212 Fleck 1 Nord-Galerie).
Befund am STL d290ea7f (Strahl senkrecht zur Nordwand, y 13/16): Raehm z 16,0..16,3, dann OFFEN bis z 16,5 (Wand x 3,3 sichtbar), Vordach erst ab z 16,7.
Foto 113130/113148: das Vordach sitzt direkt auf dem Raehm, kein Schlitz. Ursache: Raehm-Oberkante = Sweep-Traufe V_["z_traufe"] (16,34), das Walm-Vordach
aus den Foto-Silhouetten (VP_, z_t 16,69) hat seine flache Unterseite bei z_t - dk - zwei Fotomasse derselben Kante, der Raehm schwebte darunter.
Regel (wie schon fuer die ebene Platte, 24.11.): der Raehm traegt das Dach - Oberkante bis an die Dachunterseite. Ohne Vordach bleibt alles wie bisher."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bauteile as B

fehler = []
def pruef(name, ok):
    print(("ok   " if ok else "ROT  ") + name)
    if not ok: fehler.append(name)

if not hasattr(B, "raehm_oberkante"):
    print("ROT  bauteile.raehm_oberkante fehlt"); sys.exit(1)
dk = B.vordach_dachhaut()
# 1) Lauf stein1212: Sweep-Traufe 16,34 unter der Silhouetten-Traufe 16,69 -> Raehm bis an die Dachunterseite 16,69 - dk
zt, quelle = B.raehm_oberkante(z_d=16.0, V_={"z_traufe": 16.34, "z_anschluss": 20.25}, VP_={"z_t": 16.69}, wf=1.3, wi=-0.1)
pruef("Raehm reicht bis an die Vordach-Unterseite (%.2f, erwartet %.2f)" % (zt, 16.69 - dk), abs(zt - (16.69 - dk)) < 1e-6)
pruef("Quelle nennt den Anschluss", "Anschluss" in quelle)
# 2) Dachunterseite tiefer als die Sweep-Traufe: Raehm nicht kuerzen unter z_d + Mindesthoehe, Sweep-Traufe bleibt (Vordach liegt dann auf)
zt2, _ = B.raehm_oberkante(z_d=16.0, V_={"z_traufe": 16.34, "z_anschluss": 20.25}, VP_={"z_t": 16.30}, wf=1.3, wi=-0.1)
pruef("Unterseite unter der Sweep-Traufe -> Sweep-Traufe bleibt (%.2f)" % zt2, abs(zt2 - 16.34) < 1e-6)
# 3) ohne Vordach: bisheriges Verhalten z_d + 0,3
zt3, _ = B.raehm_oberkante(z_d=16.0, V_=None, VP_=None, wf=1.3, wi=-0.1)
pruef("ohne Vordach z_d + 0,3 (%.2f)" % zt3, abs(zt3 - 16.3) < 1e-6)
# 4) ebene Platte (V_ ohne VP_): bisherige Formel unveraendert
zt4, _ = B.raehm_oberkante(z_d=16.0, V_={"z_traufe": 16.34, "z_anschluss": 20.25}, VP_=None, wf=1.3, wi=-0.1)
wt_ = 1.3 + 0.25; alt4 = 16.34 + (20.25 - 0.15 - 16.34) * (wt_ - 1.3) / max(wt_ - (-0.1), 0.1) + 0.05
pruef("ebene Platte wie bisher (%.3f = %.3f)" % (zt4, alt4), abs(zt4 - alt4) < 1e-9)
# 5) Dachhaut aus der Signatur von vordach_walm (eine Quelle, kein zweiter Festwert)
import inspect
pruef("Dachhaut = vordach_walm dk", dk == inspect.signature(B.vordach_walm).parameters["dk"].default)
print("FEHLER %d" % len(fehler)); sys.exit(1 if fehler else 0)
