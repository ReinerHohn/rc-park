#!/usr/bin/env python3
"""test_erfindung_kamerawahl.py - KAMERAWAHL des Erfindungs-Tors nur mit SICHT auf den Raum (10.12.2026, Planschritt M1, Umgang-Ecken ohne Eckbeleg).

Befund (Messung /media/oem/rcdaten/tmp/m1_kameras/trichter.json, Kurzkette kurz_20261210_113528): je Umgang-Ecke sehen 164-273 registrierte Kameras mit Foto
den Eckpfeiler-Raum geometrisch FREI (Strahl gegen das gebaute Modell), 49-62 davon sind Finder-Kameras. erfindung_tor waehlte aber die MAX_KAM Kameras mit der
GROESSTEN Projektion OHNE Sichtpruefung (_sichtbar = nur 'Mitte vor der Kamera und im Bild') - das sind steile Nahblicke von unten, in denen die Ecke hinter
dem Dachueberstand liegt: 9-14 der 16 gewaehlten sahen den Raum nicht (Bilder e01/e05/e07: nur Traufunterseite). Klasse: Kamerawahl nach Bildgroesse statt
nach Sicht - verdeckte Kameras verdraengen sehende, das Tor meldet 'unentschieden' (= Fotoauftrag), obwohl die Fotos da sind.
  A) Szene Turm + Ueberstand (Gesims) unter dem Raum: Nahkamera steil von unten (grosse Projektion, Raum verdeckt) vs. Fernkameras waagrecht (kleiner, frei) -> Wahl nimmt
     nur freie, Zaehler nennt die verdeckten (sichtbarer Fehlerpfad).
  B) GEGENPROBE: ohne Verdecker (kein Ueberstand) bleibt die Reihenfolge nach Groesse (Nahkamera zuerst).
  C) Nullfall: keine Kamera sieht frei -> leere Wahl, Zaehler frei 0 (kein Urteil 'belegt' moeglich, Tor meldet 'ungesehen').
  D) Quelltext: pruefen() nutzt kameras_fuer_raum (nicht mehr _sichtbar allein), keine Ortsliterale in der Funktion; Pool = alle zugelassenen (S04, ort_zugelassen).
Ohne GPU, < 5 s."""
import os, sys, re, inspect
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)


def kamera(nr, C, ziel, f=1000.0, W=2000, H=1500):
    """Kamera am Ort C, Blick auf ziel (Achse z vorwaerts, y nach unten) im Format von AT.umgebung()['kams']."""
    C = np.asarray(C, float); z = np.asarray(ziel, float) - C; z /= np.linalg.norm(z)
    x = np.cross(z, [0, 0, 1.0]); x = x / np.linalg.norm(x) if np.linalg.norm(x) > 1e-6 else np.array([1.0, 0, 0]); y = np.cross(z, x)
    R = np.stack([x, y, z]); t = -R @ C
    return dict(nr=nr, R=R, k=dict(t=t.tolist(), bild=[W, H], f_px=f, cx=W / 2, cy=H / 2))


def szene(ueberstand=True):
    import trimesh
    turm = trimesh.creation.box(extents=[10, 10, 36]); turm.apply_translation([0, 0, 18])          # Turm 10 x 10 m bis z 36
    teile = [turm]
    if ueberstand:
        gesims = trimesh.creation.box(extents=[13, 13, 0.4]); gesims.apply_translation([0, 0, 35.9]); teile.append(gesims)   # Gesims/Ueberstand 1,5 m unter dem Raum
    return trimesh.util.concatenate(teile)


def main():
    import erfindung_tor as ET
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    if not hasattr(ET, "kameras_fuer_raum"):
        pruef(False, "erfindung_tor.kameras_fuer_raum fehlt (Wahl nach Projektion ohne Sicht, _sichtbar)"); print("FEHLER: " + "; ".join(FEHLER)); return 1
    kk = [dict(xy=[[4.7, 4.7], [5.0, 4.7], [5.0, 5.0], [4.7, 5.0]], z=[36.3, 37.7])]     # Eckpfeiler-Raum an der Ecke (5, 5) unter der Traufe
    mitte = [4.85, 4.85, 37.0]; rv = np.zeros(3)
    nah = kamera("nah_steil", [9, 9, 1.6], mitte)                 # 4 m vor der Ecke, steil nach oben: Ueberstand verdeckt
    fern = [kamera(f"fern_{i}", [5 + 60 * np.cos(a), 5 + 60 * np.sin(a), 36.0], mitte) for i, a in enumerate(np.radians([20, 45, 70]))]
    kams = [nah] + fern
    print("A) Turm mit Gesims-Ueberstand unter dem Raum")
    m = szene(True); ray = RayMeshIntersector(m)
    W, Z = ET.kameras_fuer_raum(kams, kk, rv, (ray, m), 16)
    pruef("nah_steil" not in W and set(W) == {c["nr"] for c in fern}, f"Wahl nur freie Fernkameras: {W}")
    pruef(Z.get("verdeckt") == 1 and Z.get("frei") == 3 and Z.get("im_bild") == 4, f"Zaehler sichtbar: {Z}")
    print("B) GEGENPROBE ohne Ueberstand")
    m0 = szene(False); W0, Z0 = ET.kameras_fuer_raum(kams, kk, rv, (RayMeshIntersector(m0), m0), 16)
    pruef(W0[:1] == ["nah_steil"] and len(W0) == 4, f"ohne Verdecker Reihenfolge nach Groesse, Nahkamera zuerst: {W0}")
    W1, _ = ET.kameras_fuer_raum(kams, kk, rv, (RayMeshIntersector(m0), m0), 2)
    pruef(W1 == W0[:2], f"max_kam begrenzt: {W1}")
    print("C) Nullfall: nur die verdeckte Kamera")
    Wn, Zn = ET.kameras_fuer_raum([nah], kk, rv, (ray, m), 16)
    pruef(Wn == [] and Zn.get("frei") == 0 and Zn.get("verdeckt") == 1, f"leere Wahl, laut gezaehlt: {Wn} {Zn}")
    print("D) Quelltext")
    q = inspect.getsource(ET.pruefen)
    pruef("kameras_fuer_raum(" in q, "pruefen() waehlt ueber kameras_fuer_raum")
    # S04 10.12.: Kandidaten aus ALLEN zugelassenen Kameras (ort_zugelassen), nicht aus dem Kasten-Satz des Finders (U["kams"]); Schleife ueber denselben Pool
    q_ = re.sub(r"#.*", "", q)
    pruef("ort_zugelassen(" in q_ and "kameras_fuer_raum(pool" in q_ and "for cam in pool" in q_,
          "pruefen() waehlt aus allen zugelassenen Kameras (AF.ort_zugelassen), nicht aus dem Finder-Kastensatz (S04)")
    f_ = re.sub(r"#.*", "", re.sub(r'"""[\s\S]*?"""', "", inspect.getsource(ET.kameras_fuer_raum)))
    pruef(not re.search(r"ecke|umgang|schwab|\[-?\d+\.\d+,", f_, re.I), "keine Orts-/Bauteil-Literale in kameras_fuer_raum")
    print("FEHLER: " + "; ".join(FEHLER) if FEHLER else "alle Pruefungen bestanden")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
