#!/usr/bin/env python3
"""test_form_band.py - FORMFAMILIE SCHMALER OEFFNUNGEN: Rechteck bleibt Rechteck (nischen_fenster.waehle/bogen_belegt, 26.11.2026).

Verwandt/Vorlaeufer: tools/test_fenster_form.py (T1/T2 Rundbogenfenster in Nische), tools/test_nische_wandbezug.py (D Gleichstand rund/korb), tools/fenster_form_tor.py.
Befund (Kettenlauf 1122zi2, Schwabentor f04/f03/f00/f01): fenster_form_tor meldete sechs schmale Rechteck-Schlitze/Luken (0,1-0,4 m) 'FALSCH, gebaut gerade, Fotos rund 11-18';
die Fotos (IMG_20261106_113536, Einzel-Orthos ortho_f04_einzeln) zeigen geraden Sturz. Ursache: am ganzen Umriss tragen Rechteck und Rundbogen bei halber Breite
5-7 cm gleich viel Kante (0,57 : 0,57), waehle() nahm im Gleichstand 'rund' zuerst. Fix: ein Bogen gilt gegen 'gerade' nur mit mehr Stuetze im Band ueber dem Kaempfer.
Erwartung (synthetisch, eigene Masse, Rauschen + Laibungsschatten unter dem Sturz):
  A schmaler Rechteck-Schlitz 0,13 x 0,65 m: form_aus_kanten -> 'gerade' in allen 4 Lagefehler-Fotos (vorher 'rund' = ROT).
  B Gegenprobe Rundbogen 0,13 m und 0,6 m breit: weiter 'rund' (kein Rechteck aus jedem Bogen).
  C fenster_form_tor auf den Schlitz (gebaut gerade): PASST, nicht FALSCH (vorher FALSCH rc 2).
  D bogen_belegt: Band-Normalengradient 20 : 20,5 -> kein Bogen; 25 : 12 bei 40/50 Punkten -> Bogen; alter 3er-Eintrag -> True (Rueckwaerts).
  E Durchblick: Zone mit Mitte in einer gebauten Tordurchfahrt (oeffnungen_auto.json) -> uebersprungen; Zwickel ueber dem Bogen und nicht gebaute Oeffnung nicht.
< 20 s, nur CPU. Rote Probe: --alt prueft mit der Gleichstandsregel vor dem Fix (rund zuerst) und muss A/C ROT zeigen.
"""
import sys, os, json, subprocess, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from pfade import temp_ordner
import nischen_fenster as NF

C = 0.01; U0, U1, Z0, Z1 = -1.0, 1.0, 4.0, 6.0
F = 0


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1


def bild(form, b, seed=1, du=0.0, dz=0.0, zs=4.6, zt=5.25):
    """Helle Wand, dunkle Oeffnung (Mitte u 0) Breite b, Sohlbank zs, Scheitel zt; 'gerade' mit Laibungsschatten (schraeger Sturz, 6 cm, mittelgrau)."""
    rng = np.random.default_rng(seed); h_, w_ = int((Z1 - Z0) / C), int((U1 - U0) / C)
    uu = U0 + C * (np.arange(w_) + 0.5) - du; zz = Z1 - C * (np.arange(h_) + 0.5) - dz; UU, ZZ = np.meshgrid(uu, zz)
    g = np.full((h_, w_), 200.0) + rng.normal(0, 3.0, (h_, w_)); a = b / 2
    if form == "gerade":
        g[(np.abs(UU) <= a) & (ZZ >= zs) & (ZZ <= zt)] = 60
        g[(np.abs(UU) <= a) & (ZZ > zt - 0.06) & (ZZ <= zt)] = 120          # Sturz-Laibung (Schatten schraeg, heller als das Loch)
    else:
        zk = zt - a; g[(np.abs(UU) <= a) & (ZZ >= zs) & ((ZZ <= zk) | (UU ** 2 + (ZZ - zk) ** 2 <= a * a))] = 60
    from scipy import ndimage as ndi
    return np.clip(ndi.gaussian_filter(g, 0.8), 1, 255).astype(np.uint8)


def familie(form, b, alt):
    out = []
    for i, (du, dz) in enumerate(((0.0, 0.0), (0.01, -0.01), (-0.015, 0.01), (0.005, 0.02))):
        B = NF.Bild(bild(form, b, seed=5 + i, du=du, dz=dz), U0, Z1, C)
        K = (-b / 2 - 0.02, b / 2 + 0.02, 4.58, 5.28) if b < 0.3 else (-b / 2 - 0.03, b / 2 + 0.03, 4.55, 5.30)
        r = NF.form_aus_kanten(B, K)
        out.append(r.get("bogen", {}).get("form") if "fehler" not in r else "fehler:" + r["fehler"][:30])
    return out


def main():
    alt = "--alt" in sys.argv
    if alt: NF.bogen_belegt = lambda v: True; NF.waehle = _waehle_alt         # Gleichstandsregel vor dem 26.11.2026 (rund zuerst)
    a_ = familie("gerade", 0.13, alt); pruef(all(x == "gerade" for x in a_), f"A Rechteck-Schlitz 0,13 m: {a_} (soll 4 x gerade)")
    for b in (0.13, 0.6):
        r_ = familie("rund", b, alt); pruef(sum(x == "rund" for x in r_) >= 3, f"B Rundbogen {b} m: {r_} (soll >= 3 x rund)")
    # C Form-Tor auf dem Schlitz (Unterprozess = echtes Werkzeug; --alt ersetzt waehle ueber eine Huelle)
    import cv2
    d = temp_ordner("test_fband_"); ff = os.path.join(d, "fein"); ez = os.path.join(ff, "ortho_f09_einzeln"); os.makedirs(ez)
    cv2.imwrite(os.path.join(ff, "ortho_f09.png"), bild("gerade", 0.13, seed=1))
    for i, (du, dz) in enumerate(((0.0, 0.0), (0.01, -0.01), (-0.015, 0.01), (0.005, 0.02))): cv2.imwrite(os.path.join(ez, f"foto{i}.png"), bild("gerade", 0.13, seed=20 + i, du=du, dz=dz))
    json.dump(dict(fassaden=[dict(id="f09", raster=dict(u0=U0, z1=Z1, nu=200, nz=200, zelle=C))]), open(os.path.join(ff, "fassaden.json"), "w"))
    fa = os.path.join(d, "fenster.json")
    json.dump(dict(f09=dict(o=[0, 0], d=[1, 0], n=[0, -1], fenster=[dict(u0=-0.065, u1=0.065, z0=4.6, z1=5.25, bogen=dict(form="gerade", kaempfer=5.25, scheitel=5.25))])), open(fa, "w"))
    huelle = os.path.join(d, "tor_alt.py")
    open(huelle, "w").write(f"import sys; sys.path.insert(0, {H!r}); sys.argv = sys.argv[:1] + sys.argv[1:]\nimport nischen_fenster as NF, test_form_band as T\nNF.bogen_belegt = lambda v: True; NF.waehle = T._waehle_alt\nimport fenster_form_tor as FT\nsys.exit(FT.main())\n")
    cmd = [sys.executable, "-I", huelle if alt else os.path.join(H, "fenster_form_tor.py"), fa, ff, "--aus", os.path.join(d, "tor.json")]
    r = subprocess.run(cmd, capture_output=True, text=True)
    pruef(r.returncode == 0 and "PASST" in r.stdout, f"C Form-Tor Schlitz gebaut gerade: rc {r.returncode} {r.stdout.strip().splitlines()[:1]} {r.stderr[-200:]}")
    # D bogen_belegt
    if not alt:
        pruef(NF.bogen_belegt((0.57, 5.2, 40, dict(bogen=(20.0, 9.0, 10), gerade=(20.5, 9.0, 13)))) is False, "D Band Gradient 20 : 20,5 -> kein Bogen")
        pruef(NF.bogen_belegt((0.8, 5.2, 120, dict(bogen=(25.0, 16.0, 40), gerade=(12.0, 40.0, 50)))) is True, "D Band Gradient 25 : 12 -> Bogen")
        pruef(NF.bogen_belegt((0.8, 5.2, 120)) is True, "D alter Eintrag ohne Band -> True")
        # E Durchblick: Zone in einer gebauten Tordurchfahrt (Spitzbogen u -0,18 +- 2,36, Kaempfer 3,8, Scheitel 6,8) ist kein Wandfenster; Zwickel ueber dem Bogen schon
        oa = os.path.join(d, "oeffnungen_auto.json")
        json.dump(dict(f01=dict(oeffnungen=[dict(gebaut=True, form="spitz", u=-0.18, breite=4.72, unten=0.0, kaempfer=3.8, scheitel=6.8), dict(gebaut=False, form="rund", u=5.0, breite=2.0, unten=0.0, kaempfer=2.0, scheitel=3.0)])), open(oa, "w"))
        DB = NF.durchblick_umrisse(oa, "f01")
        pruef(len(DB) == 1 and NF.in_durchblick(DB, (0.17, 0.54, 2.03, 2.73)), "E Zone im Tor (1122zi2 f01 Haus dahinter) -> Durchblick")
        pruef(not NF.in_durchblick(DB, (-2.4, -2.1, 6.0, 6.6)) and not NF.in_durchblick(DB, (4.8, 5.2, 1.0, 1.5)), "E Zwickel ueber dem Spitzbogen / nicht gebaute Oeffnung -> kein Durchblick")
        pruef(NF.durchblick_umrisse(os.path.join(d, "fehlt.json"), "f01") == [], "E ohne oeffnungen_auto.json -> keine Umrisse")
    print(f"test_form_band{' --alt' if alt else ''}: {F} Fehler"); return 1 if F else 0


def _waehle_alt(st):
    """Gleichstandsregel bis 25.11.2026 (rote Probe): einfachste im Gleichstand, Reihenfolge rund vor gerade."""
    p_ = max(v[0] for v in st.values())[0]; n_ = max(v[2] for v in st.values())
    tol = max(NF.GLEICH * p_, 2.0 * np.sqrt(p_ * (1 - p_) / max(n_, 1)))
    return next(f for f in ("rund", "gerade", "stich", "korb", "spitz") if f in st and st[f][0][0] >= p_ - tol)


if __name__ == "__main__": sys.exit(main())
