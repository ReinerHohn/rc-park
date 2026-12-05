#!/usr/bin/env python3
"""test_putz_gemischt.py - synthetisch, < 5 s (30.11.2026, Blindpruefung wand1 Befund 14: 'Kritzel' im Putz der Westwand ueber dem Quadersockel).

Ursache: fassaden_kette glaettete den Putz nur auf reinen Putzwaenden (quader False); auf gemischten Waenden (Quaderzone unten, Putz oben) blieb das
Netz-Rauschen im Putz als Relief stehen (Wasserflecken/Netzkruemel -> Gestalt aus der Wolke).
Proben: (a) gemischte Wand: Putzteil glatt (Streuung < 5 mm), Steinteil behaelt seine Buckel; ROT (b) alter Stand (OHNE_PUTZ_GEMISCHT=1) laesst den Putz rau;
(c) Wand ohne Putzmaske bleibt unberuehrt.
"""
import os, sys, tempfile, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from pfade import temp_ordner
import fassaden_kette as FK
from putz_wandbild import relief_putz_glatt
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


def main():
    rng = np.random.default_rng(3); px = 0.05; h, b = 200, 100
    rel = 0.1 + rng.normal(0, 0.03, (h, b)).astype(np.float32)          # Putz: Netzrauschen 3 cm
    stein = np.zeros((h, b), bool); stein[120:, :] = True                 # untere 40 % = Quaderzone (Bildzeile 0 = oben)
    for i in range(120, h, 8):
        for j in range(0, b, 10): rel[i + 1:i + 7, j + 1:j + 9] = 0.15     # Buckel 5 cm
    putz = ~stein; Z = dict(rel=rel, px=np.array(px), u0=np.array(0.0), z0=np.array(0.0), wand=np.ones_like(stein), oeffnung=np.zeros_like(stein),
                            putz=putz, n=np.array([0.0, 1.0]))
    d = temp_ordner(); fi = os.path.join(d, "w_voll.npz"); fo = os.path.join(d, "w_glatt.npz"); np.savez(fi, **Z)
    w = dict(quader=True)
    pruef(FK.putz_glatt_anwenden(w, Z), "(a) gemischte Wand (quader True + Putzmaske) wird geglaettet")
    M_ = FK.putz_maske_glatt(np.ones_like(stein), Z, w)
    pruef(not M_[stein].any(), "(a) Steinzone ist nie Putz (Wandbild-Putzmaske & relief_roh-Putz)")
    info = relief_putz_glatt(fi, fo, M_)
    R = np.load(fo)["rel"]
    sp = float(np.std(R[10:110, 5:95])); bu = float(np.median(R[121:127, 1:9]) - np.median(R[127:128, 1:9]))
    pruef(sp < 0.005, f"(a) Putz glatt: Streuung {sp * 100:.2f} cm (vorher 3 cm)")
    pruef(bu > 0.03, f"(a) Steinbuckel bleiben: {bu * 100:.1f} cm")
    os.environ["OHNE_PUTZ_GEMISCHT"] = "1"
    pruef(not FK.putz_glatt_anwenden(w, Z), "ROT (b) alter Stand: gemischte Wand nicht geglaettet (Putz bleibt rau)")
    del os.environ["OHNE_PUTZ_GEMISCHT"]
    Z2 = dict(Z); Z2.pop("putz")
    pruef(not FK.putz_glatt_anwenden(w, Z2), "(c) Quaderwand ohne Putzmaske bleibt unberuehrt")
    # (d) 05.12.2026 Fleck auto12050603#1 (Sued z 31,4, S 4,29): Kachel w07 mit UNENTSCHIEDENEM Quader-Tor (quader None) und Putzmaske (28 %) bekam keinen
    # Putzschritt -> Relief ueber flaeche_relief auf den FUGENGRUND (p10) gesetzt, ganze Kachel 9 cm vor der Nachbarkachel w06 (Putzniveau auf der Koerperflaeche):
    # senkrechte Stufe z 21-37 an der Naht, im Foto durchgehender Putz. Unentschieden + Putzmaske = gemischte Wand wie quader True.
    wn = dict(quader=None)
    pruef(FK.putz_glatt_anwenden(wn, Z), "(d) unentschiedene Wand (quader None) mit Putzmaske wird wie eine gemischte geglaettet")
    Mn = FK.putz_maske_glatt(np.ones_like(stein), Z, wn)
    pruef(not Mn[stein].any(), "(d) unentschiedene Wand: Steinzone (relief_roh-Putzmaske) ist nie Putz")
    pruef(not FK.putz_glatt_anwenden(wn, Z2), "(d) unentschiedene Wand ohne Putzmaske bleibt unberuehrt (kein Putzbeleg)")
    print(f"test_putz_gemischt: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
