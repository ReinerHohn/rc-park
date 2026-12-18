#!/usr/bin/env python3
"""test_abweichung_kamerarest_kante.py - BEWEIS fuer die Klasse 'Kamerarest an kleinen, frei stehenden Teilen wird zuviel_kante' (18.12.2026, Plan P0-C).

ANLASS: Abweichungsfinder de8c15bbe218 (Baseline 18.12., STL f456c650) Fleck #6 zuviel_kante West (-2,29, 15,34, 47,87) S 2,238, 48 Fotos = Laterne/Haube.
Agentenbefund /media/oem/rcdaten/tmp/p0c_laterne_1218 (lat_versatz.py): Laterne im Modell richtig, das Teil liegt je Foto seitlich versetzt (Median 0,065 m
ueber 44 Fotos, einzelne bis 0,57 m). Die Ortsregistrierung je Foto (umriss_probe, 07.12. AF3) gab es nur fuer zuviel_umriss; die Innenkanten des Teils
(Gesimse, Kanten der Laterne) liefen ohne Registrierung als zuviel_kante. Fix: kante_probe (Schalter RCPARK_FINDER_KANTE_REGISTRIERUNG, Standard aus).
WAHRHEIT (synthetisch, bekannt): Turm 8 x 8 x 20 m mit Kegel (r 2,5, h 4) und frei stehender LATERNE auf der Spitze (Zylinder r 0,7 z 23,6..25,2 + Gesimsring
r 0,95 h 0,2 bei z 24,4 + Deckplatte r 0,9 h 0,15 bei z 25,2). Die FOTOS sind mit je Foto um die Bildachse gerollter Kamera (Drehpunkt Turmmitte z 12)
aufgenommen: die Laterne wandert SEITLICH um +-rest m, der Fuss gegenlaeufig; im Finder stehen die nominellen Kameras.
  L0 Kamerarest seitlich +-0,45 m: Modell = Wahrheit -> mit Schalter KEIN zuviel_kante mit Schwere > 0 an der Laterne (z >= 23,4); OHNE Schalter (alter Finder)
     steht dort ein zuviel_kante mit Schwere > 0 (Rot-Nachweis: der Finder sah die Luecke).
  L1 Gegenprobe Teil falsch gesetzt: Modell-Laterne 0,6 m nach +x versetzt (gleich gerichtet in allen Fotos), gleicher Kamerarest -> Laterne bleibt Befund
     (Schwere > 0, zuviel_kante/versetzt/zuviel_umriss).
  L2 Gegenprobe erfundene Kante an der Wand (nicht frei): Modell mit Gurtband z 10 (8,8 x 8,8 x 0,6), Fotos ohne, gleicher Kamerarest -> Band bleibt Befund
     mit Schwere > 0 (vor der Fassade keine Registrierung, kante_probe zaehlt das Foto unter 'nicht_frei').
  L3 Nullkontrolle: kein Kamerarest, Modell = Wahrheit -> kein Befund mit Schwere > 0 an der Laterne (mit Schalter).
  L4 Sichtbarkeit (nie still): mit Schalter traegt jeder zuviel_kante-Befund 'kante_probe'; mindestens ein L0-Befund steht als 'kamerarest_kante'
     (Schwere 0, schwere_roh > 0) in der Liste; ohne Schalter traegt kein Befund 'kante_probe' (Standard aus = alter Finder).
  L5 Quelltext: kante_probe enthaelt keine Orts-/Bauteil-Literale (Laterne, Haube, Koordinaten).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_kamerarest_kante.py   (~2 min, CPU)
"""
import sys, os, json, math, shutil, glob, re, inspect
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import test_abweichungsfinder as T

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def laterne(dx=0.0, band=False):
    rumpf = T.turm(band=band)
    def zyl(r, z0, z1):
        c = trimesh.creation.cylinder(radius=r, height=z1 - z0, sections=24); c.apply_translation([dx, 0, 0.5 * (z0 + z1)]); return c
    return trimesh.util.concatenate([rumpf, zyl(0.7, 23.6, 25.2), zyl(0.95, 24.3, 24.5), zyl(0.9, 25.2, 25.35)])


def main():
    if not hasattr(AF, "kante_probe"): pruef(False, "kante_probe fehlt (alter Finder)")
    else:
        src = re.sub(r'""".*?"""', "", inspect.getsource(AF.kante_probe), flags=re.S); src = re.sub(r"#.*", "", src)
        bad = re.findall(r"laterne|haube|knauf|47\.|15\.3|-2\.2", src, flags=re.I)
        pruef(not bad, f"L5 kante_probe ohne Orts-/Bauteil-Literale: {bad}")
    tmp = __import__("pfade").temp_ordner(prefix="abwf_kamrestk_")
    alt_env = os.environ.get(AF.SCHALTER_KANTE_REG) if hasattr(AF, "SCHALTER_KANTE_REG") else None
    try:
        od = os.path.join(tmp, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(od, "audit", "himmel_cache"))
        fd = os.path.join(tmp, "daten", "t", "fotos"); os.makedirs(fd); os.makedirs(os.path.join(tmp, "modelle", "stl"))
        obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
                   seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
        op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w"))
        json.dump([], open(os.path.join(od, "elemente.json"), "w"))
        n = 10
        def fotos(rest):
            """Seitlicher Kamerarest: jedes Foto mit um die optische Achse gerollter Kamera (Drehpunkt Turmmitte z 12) - Laterne +-rest m seitlich."""
            for f_ in glob.glob(os.path.join(od, "messprotokoll", "K-*.json")): os.remove(f_)
            piv = np.array([0.0, 0.0, 12.0])
            for i in range(n):
                az = 2 * math.pi * i / n + 0.3; C = np.array([38 * math.cos(az), 38 * math.sin(az), 2.0 + 8 * (i % 3)])
                k = T.kamera(C, T=(0, 0, 16.0), f=1000.0, W=960, H=1280); nr = f"k{i}"
                json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
                dz = (rest if i % 2 == 0 else -rest) * (1.0 + 0.2 * ((i // 2) % 3 - 1))
                d_ = dz / (24.4 - piv[2]); R0, _ = cv2.Rodrigues(np.array(k["rvec"])); achse = R0[2]          # optische Achse (Welt): Rollen
                Rd, _ = cv2.Rodrigues(achse * d_); C2 = piv + Rd @ (C - piv); R2 = R0 @ Rd.T
                kf = dict(k, rvec=cv2.Rodrigues(R2)[0].ravel().tolist(), t=(-R2 @ C2).tolist())
                im, sky = T.foto(laterne(), kf); cv2.imwrite(os.path.join(fd, f"{nr}.png"), im)
                cv2.imwrite(os.path.join(od, "audit", "himmel_cache", f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
        def lauf(m, name, an=True):
            os.environ[AF.SCHALTER_KANTE_REG] = "1" if an else "0"
            p = os.path.join(tmp, "modelle", "stl", name + ".stl"); m.export(p)
            rc = AF.main([op, "--stl", p, "--root", tmp, "--aus", os.path.join(tmp, "aus"), "--name", name, "--kameras", str(n), "--breite", "1280",
                          "--ohne_seg", "--bilder", "0", "--elemente", "aus"])
            return rc, json.load(open(os.path.join(tmp, "aus", name, "abweichungen.json")))["befunde"]
        def oben(B, arten=("zuviel_kante", "versetzt", "zuviel_umriss", "umriss_innen")):
            return [b for b in B if b["art"] in arten and b["mitte"][2] >= 23.4]
        def band(B):
            return [b for b in B if b["art"] in ("zuviel_kante", "versetzt", "umriss_innen") and 8.5 <= b["mitte"][2] <= 11.5 and b["schwere"] > 0]
        def kurz(B): return [(b["art"], b["mitte"], b["schwere"], b.get("n_fotos"), b.get("kante_probe")) for b in B][:4]
        fotos(0.0)
        rc, B = lauf(laterne(), "null")
        pruef(rc == 0 and not [b for b in oben(B) if b["schwere"] > 0], f"L3 Nullkontrolle ohne Kamerarest: kein Befund an der Laterne {kurz(oben(B))}")
        fotos(0.45)
        rc, B = lauf(laterne(), "rest_alt", an=False)
        alt = [b for b in oben(B, ("zuviel_kante",)) if b["schwere"] > 0]
        pruef(rc == 0 and bool(alt), f"L0 ROT-Nachweis alter Finder (Schalter aus): zuviel_kante an der Laterne mit Schwere > 0: {kurz(alt)}")
        pruef(not [b for b in B if "kante_probe" in b], "L4 Schalter aus: kein Befund traegt kante_probe (Standard = alter Finder)")
        rc, B = lauf(laterne(), "rest_neu")
        pruef(rc == 0 and not [b for b in oben(B, ("zuviel_kante",)) if b["schwere"] > 0],
              f"L0 Kamerarest +-0,45 m seitlich -> kein zuviel_kante mit Schwere > 0 an der Laterne: {kurz(oben(B))}")
        kr = oben(B, ("kamerarest_kante",))
        pruef(bool(kr) and all(b["schwere"] == 0 and b.get("schwere_roh", 0) > 0 and b.get("kante_probe") for b in kr),
              f"L4 Kamerarest steht sichtbar als kamerarest_kante (Schwere 0, schwere_roh, kante_probe): {kurz(kr)}")
        pruef(all(b.get("kante_probe") for b in B if b["art"] == "zuviel_kante"), "L4 Schalter an: jeder zuviel_kante-Befund traegt kante_probe")
        rc, B = lauf(laterne(dx=0.6), "versetzt")
        z = [b for b in oben(B) if b["schwere"] > 0]
        pruef(bool(z), f"L1 Gegenprobe Laterne 0,6 m falsch gesetzt bleibt Befund (Schwere > 0): {kurz(oben(B, ('zuviel_kante', 'versetzt', 'zuviel_umriss', 'kamerarest_kante')))}")
        rc, B = lauf(laterne(band=True), "band")
        pruef(bool(band(B)), f"L2 Gegenprobe erfundenes Gurtband an der Wand bleibt Befund (Schwere > 0): {kurz([b for b in B if 8.5 <= b['mitte'][2] <= 11.5])}")
    finally:
        if alt_env is None: os.environ.pop(getattr(AF, "SCHALTER_KANTE_REG", "_"), None)
        else: os.environ[AF.SCHALTER_KANTE_REG] = alt_env
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{'ALLE PRUEFUNGEN BESTANDEN' if not F else f'{len(F)} FEHLER'}")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
