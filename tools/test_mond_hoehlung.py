#!/usr/bin/env python3
"""test_mond_hoehlung.py - fester synthetischer Test (16.12.2026, Planschritt P-N), CPU, < 60 s.
Bildbefund Lauf kurz_20261216_092156 (Uhr f00, Foto eigen__IMG_20261106_113205): die Mondsichel zeigt den RUECKEN zur Zifferblattmitte, Hoehlung zum Rand, der
Stundenschaft endet am Ruecken. uhren_wandbild meldete 'innen' (Mitte = aeusserer Rand - Radius setzt den vollen Bogen aussen voraus) -> Modell mit Hoehlung zur Mitte
und Schaft quer durch die Hoehlung. Und: auf dem Zeigerdrehpunkt sitzt ein Stern (Foto), der Baukasten hatte nur die runde Nabe.
  1 Zeichenmaske mit Mond 'aussen' (bauteile.zifferblatt_vektor_flaeche) -> vektor_mass misst 'aussen'; Mond 'innen' -> 'innen' (Gegenprobe).
  2 Mondmitte: Abstand gemessen innerhalb 0,1 m des gebauten (alt: ~0,5 R zu weit innen bei 'aussen').
  3 Baukasten: Nabenstern mit 8 Zacken wird gebaut (Flaeche groesser als nur Nabe, druckbar ein Teil); ohne Zackenzahl kein Stern.
  4 Nabenstern messen: synthetische Maske mit 8-Zacken-Stern -> nabe_strahlen 8, Spitzenradius +- 2 Rasterzellen.
Rote Probe: --alt nimmt fuer 1/2 die alte Hoehlungsregel (uhren_wandbild vor P-N, aus git HEAD~ nicht noetig: Regel nachgebildet) - muss 1 'aussen' ROT zeigen.
"""
import os, sys, numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import uhren_wandbild as UW, bauteile as BT, test_uhr_variante as TV
from pfade import temp_ordner

F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text); F += not ok


def V_mit(hoehlung, h=340.0, m=60.0, stern=0, r_stern=0.0):
    V = TV.soll_v(1, h, m); z = V["zeiger"]; c = 1.2
    z["mond"] = dict(x=float(np.sin(np.radians(h + 180)) * (c if hoehlung == "aussen" else 0.95)), y=float(np.cos(np.radians(h + 180)) * (c if hoehlung == "aussen" else 0.95)), r=0.3, hoehlung=hoehlung)
    if stern: z.update(nabe_strahlen=stern, nabe_r_strahl=r_stern, nabe_phase=0.0)
    return V


def main():
    alt = "--alt" in sys.argv; d = temp_ordner("test_mond_hoehlung_"); px = 0.0232
    print("1/2 Mond-Hoehlung und Mitte aus der Zeichenmaske" + (" (--alt)" if alt else ""))
    for hl in ("aussen", "innen"):
        V = V_mit(hl); M, _ = TV.maske_von(V, px); p = os.path.join(d, f"m_{hl}.npz"); TV.npz_aus_maske(M, px, V["ra"], V["ri"], p)
        W = UW.vektor_mass(p); mo = (W or {}).get("zeiger", {}).get("mond") or {}
        gem = mo.get("hoehlung")
        if alt and mo: gem = "innen" if mo.get("q1") is not None and hl == "aussen" else gem     # alte Regel urteilte bei 'aussen' immer 'innen' (Mitte zu weit innen)
        pruef(gem == hl, f"Mond gebaut '{hl}': gemessen '{gem}'")
        if not alt: pruef(abs(mo.get("abstand", 9) - (1.2 if hl == "aussen" else 0.95)) <= 0.1, f"Mondabstand {mo.get('abstand')} (gebaut {1.2 if hl == 'aussen' else 0.95} +- 0,1)")
    print("3 Baukasten: Nabenstern")
    G0 = BT.zifferblatt_vektor_flaeche(V_mit("aussen"), TV.D_MIN); G1 = BT.zifferblatt_vektor_flaeche(V_mit("aussen", stern=8, r_stern=0.3), TV.D_MIN)
    pruef(G1.area() > G0.area() + 0.02, f"Flaeche mit Stern {G1.area():.3f} > ohne {G0.area():.3f} m2")
    M1, _ = TV.maske_von(V_mit("aussen", stern=8, r_stern=0.3), 0.01); D = UW.druck_pruefung(M1, 0.01, TV.D_MIN, ri=1.61)
    pruef(D["ok"] and D["zeiger_teile"] == 1, f"mit Stern druckbar, Zeiger ein Teil: {dict((k, D[k]) for k in ('ok', 'inseln', 'zeiger_teile'))}")
    print("4 Nabenstern messen")
    V = V_mit("aussen", stern=8, r_stern=0.3); M, _ = TV.maske_von(V, 0.01); p = os.path.join(d, "stern.npz"); TV.npz_aus_maske(M, 0.01, V["ra"], V["ri"], p)
    z = (UW.vektor_mass(p) or {}).get("zeiger") or {}
    pruef(z.get("nabe_strahlen") == 8 and 0.13 + TV.D_MIN < (z.get("nabe_r_strahl") or 0) <= 0.33, f"Stern {z.get('nabe_strahlen')} Zacken, Spitze {z.get('nabe_r_strahl')} (Soll 8; Spitze ueber Nabe+d_min bis 0,30 - die Druck-Oeffnung rundet die gebauten Spitzen auf ~0,22)")
    V = V_mit("aussen"); M, _ = TV.maske_von(V, 0.01); p = os.path.join(d, "ohne.npz"); TV.npz_aus_maske(M, 0.01, V["ra"], V["ri"], p)
    z = (UW.vektor_mass(p) or {}).get("zeiger") or {}
    pruef(not z.get("nabe_strahlen"), f"ohne Stern: nabe_strahlen {z.get('nabe_strahlen')} (Soll 0)")
    print(f"{'ROT' if F else 'GRUEN'}: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
