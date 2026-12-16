#!/usr/bin/env python3
"""test_abweichung_farbprobe.py - Rot-Probe fuer abweichungsfinder.farb_probe (MALEREI-PROBE) unter echten Fotobedingungen (07.12.2026, AF-SUEDECKE).

ANLASS: Abweichungsfinder Lauf main1206d Fleck #3 fehlt_kante Sued z 14 (S 1,63, 62/65 Fotos) = Georgsbild (Wandmalerei) + Aeste + Fahrdraehte vor der
Suedwand; im Fotobild keine fehlende Ortsteinkante (Ortsteine dort im Modell, gruene Modellkanten auf der Zahnung). Die Malerei-Probe meldete eben 2 / Relief 587;
im ganzen Lauf war 'eben' in JEDEM gepruefte Befund ~0 (blinde Probe). Ursache (Klasse): STOERKANTEN je Foto (Aeste, Draehte, Schatten - in jedem Foto anders)
liefern dem Tiefen-Sweep Zufallstreffer; die alte Regel zaehlte je Partner 'nur Relief-Fenster getroffen' als Relief (Relief-Fenster 4 x so breit wie das
ebene) und 'beides getroffen' als nicht trennend -> Stoerpunkte wurden Relief, echte Malereipunkte fielen aus.
WAHRHEIT (synthetisch, bekannt): Wand x = 0, 7 Kameras in 28-33 m (wie Strassenfotos), Kanten als Liniensegmente; Fotomaske = projizierte Kanten
(Kamerarauschen +- px) + je Foto andere Stoerlinien (Aeste/Draehte), Erkennungsquote der echten Kanten < 1.
  T1 Malerei (Kanten auf der Wand) ohne Stoerung -> Malerei (wie bisher, Gegenprobe zur alten Probe).
  T2 Malerei mit Kamerarauschen 1,5 px und 15 Stoerlinien je Foto -> Malerei (ALT: nein).
  T3 Malerei mit Rauschen 2 px, 25 Stoerlinien, Erkennungsquote 0,8 -> eben > Relief (ALT: Relief > eben).
  T4 Gegenprobe Laibung 0,5 m hinter der Wand (Rauschen + Stoerung) -> NIE Malerei, Relief > eben.
  T5 Gegenprobe Vorsprung 0,4 m vor der Wand -> NIE Malerei.
  T6 Gegenprobe nur Stoerlinien (keine echte Kante): nie Malerei, und kaum verortet (Zufall darf weder eben noch Relief erzeugen; ALT: Relief 16).
  T7 versetzt_zusammen: 'farbkante_flach' 0,5 m neben einem Modellumriss -> 'versetzt' mit Schwere (zu grosse Modellecke: echte Kante liegt auf der
     Modellflaeche); Gegenprobe 9,8-m-Gemaelde paart nicht mit einer Modellkante 4,4 m daneben.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_farbprobe.py   (~20 s, CPU)
"""
import sys, os
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def kam(C, T, f=1000.0, W=1280, H=960):
    C = np.asarray(C, float); fw = np.asarray(T, float) - C; fw /= np.linalg.norm(fw)
    r = np.cross(fw, [0, 0, 1.0]); r /= np.linalg.norm(r); d = np.cross(fw, r); R = np.vstack([r, d, fw])
    return dict(R=R, t=-R @ C, f=f, cx=W / 2, cy=H / 2, W=W, H=H, C=C)


def proj(X, k):
    Xc = X @ k["R"].T + k["t"]; return np.c_[k["f"] * Xc[:, 0] / Xc[:, 2] + k["cx"], k["f"] * Xc[:, 1] / Xc[:, 2] + k["cy"]]


def szene(rauschen_px=0.0, stoer=0, versatz=0.0, quote=1.0, kanten=14, seed=1):
    """Wand x = 0 (Modell); echte Kanten bei x = versatz (0 = Malerei, < 0 Laibung, > 0 Vorsprung). Rueckgabe (fl_, infos) wie im Finder:
    fl_ = je Foto A die Modellpunkte (Strahl x Wand) der Maskenpixel, infos = Kamera + gepackte fehlt_kante-Maske + tol_med_px."""
    rng = np.random.default_rng(seed); segs = []
    for _ in range(kanten):
        y0, z0 = rng.uniform(-3, 3), rng.uniform(8, 16); a = rng.uniform(0, np.pi); L = rng.uniform(0.8, 2.0)
        segs.append((np.array([versatz, y0, z0]), np.array([versatz, y0 + L * np.cos(a), z0 + L * np.sin(a)])))
    infos, fl = {}, []
    for i, C in enumerate([(30, -18, 6), (32, -8, 3), (31, 2, 12), (29, 10, 4), (28, 18, 9), (33, -2, 20), (30, 6, 1.6)]):
        k = kam(C, (0, 0, 12)); sh = rng.normal(0, rauschen_px, 2) if rauschen_px else np.zeros(2)
        m = np.zeros((k["H"], k["W"]), np.uint8)
        for a, b in segs:
            if rng.random() > quote: continue
            p = np.round(proj(np.vstack([a, b]), k) + sh).astype(int); cv2.line(m, tuple(p[0]), tuple(p[1]), 1, 1)
        for _ in range(stoer):
            p0 = rng.uniform([200, 100], [1080, 860]); a = rng.uniform(0, np.pi); L = rng.uniform(40, 220)
            cv2.line(m, tuple(p0.astype(int)), tuple((p0 + L * np.array([np.cos(a), np.sin(a)])).astype(int)), 1, 1)
        mb = m.astype(bool); k["erg"] = {"fehlt_kante": np.packbits(mb.ravel())}; k["tol_med_px"] = max(2.0, 2.0 * rauschen_px); nr = f"f{i}"; infos[nr] = k   # Toleranz wie im Finder aus dem Kamerarauschen
        ys, xs = np.nonzero(mb)
        d = np.c_[(xs - k["cx"]) / k["f"], (ys - k["cy"]) / k["f"], np.ones(len(xs))] @ k["R"]
        s = -k["C"][0] / d[:, 0]; fl.append(dict(nr=nr, P=(k["C"] + s[:, None] * d).astype(np.float32)))
    return fl, infos


def szene_kt(versatz=0.0, stoer=25, quote_maske=0.35, rauschen_px=1.0, kanten=14, seed=5, mit_kt=True, baum=0, textur=0, maske_fotos=None):
    """WIE DAS GEORGSBILD (07.12., AF3): echte Kanten erscheinen in JEDEM Foto als gerade Fotokante (kt-Karte, Richtungsklasse), in der fehlt_kante-Maske aber
    nur zu quote_maske (lange Linie abseits der Modellkanten); je Foto 'stoer' andere Ast-/Drahtlinien (in Maske UND kt-Karte, je Foto anders).
    fl_ traegt E (3D-Richtung je Punkt auf der Wand) wie flecken(); mit_kt=False = alte Infos ohne kt (Rueckfall auf die Maske).
    baum = Zahl ECHTER 3D-Aeste 1,5-4 m VOR der Wand (16.12., F1 Fleck kurz_20261216_004625#5): in jedem Foto am selben 3D-Ort, also von den Partnern
    gezeigt und ausserhalb des Sweeps +-FARB_SWEEP_M (kein Tiefengipfel); immer in Maske und kt-Karte. textur = je Foto so viele kurze Zufallskanten NUR
    in der kt-Karte (feines Geaest, Putz, Fugen - echte Fotos haben ueberall kurze LSD-Kanten): Partner 'zeigen' dann fast jeden Punkt irgendwo im Sweep
    -> 'einmalig' greift nicht mehr (echt: Fleck #5 einmalig 0 von 600, unklar 351). maske_fotos = nur die ersten n Fotos tragen die echten Kanten in der
    fehlt_kante-Maske (Blendnische #4: Kante nur in wenigen Fotos lang genug), in der kt-Karte stehen sie immer."""
    rng = np.random.default_rng(seed); segs = []; aeste = []
    for _ in range(baum):
        x0, y0, z0 = rng.uniform(1.5, 4.0), rng.uniform(-4, 4), rng.uniform(6, 18); a = rng.uniform(0, np.pi); L = rng.uniform(0.6, 1.8)
        aeste.append((np.array([x0, y0, z0]), np.array([x0 + rng.uniform(-0.3, 0.3), y0 + L * np.cos(a), z0 + L * np.sin(a)])))
    for _ in range(kanten):
        y0, z0 = rng.uniform(-3, 3), rng.uniform(8, 16); a = rng.uniform(0, np.pi); L = rng.uniform(0.8, 2.0)
        segs.append((np.array([versatz, y0, z0]), np.array([versatz, y0 + L * np.cos(a), z0 + L * np.sin(a)])))
    infos, fl = {}, []
    for i, C in enumerate([(30, -18, 6), (32, -8, 3), (31, 2, 12), (29, 10, 4), (28, 18, 9), (33, -2, 20), (30, 6, 1.6), (31, -12, 14), (29, 14, 15)]):
        k = kam(C, (0, 0, 12)); sh = rng.normal(0, rauschen_px, 2)
        m = np.zeros((k["H"], k["W"]), np.uint8); kb = np.zeros((k["H"], k["W"]), np.uint8); ang = np.zeros((k["H"], k["W"]), np.float32)
        def zeichne(p0, p1, in_maske):
            a = (np.degrees(np.arctan2(p1[1] - p0[1], p1[0] - p0[0])) + 90.0) % 180.0
            cv2.line(kb, tuple(p0), tuple(p1), int(a // 22.5) % 8 + 1, 1)
            if in_maske: cv2.line(m, tuple(p0), tuple(p1), 1, 1); cv2.line(ang, tuple(p0), tuple(p1), float(a), 1)
        for a_, b_ in segs:
            p = np.round(proj(np.vstack([a_, b_]), k) + sh).astype(int); zeichne(p[0], p[1], rng.random() < quote_maske and (maske_fotos is None or i < maske_fotos))
        for _ in range(stoer):
            p0 = rng.uniform([200, 100], [1080, 860]); a = rng.uniform(0, np.pi); L = rng.uniform(40, 220)
            zeichne(p0.astype(int), (p0 + L * np.array([np.cos(a), np.sin(a)])).astype(int), True)
        for a_, b_ in aeste:
            p = np.round(proj(np.vstack([a_, b_]), k) + sh).astype(int); zeichne(p[0], p[1], True)
        for _ in range(textur):
            p0 = rng.uniform([0, 0], [1280, 960]); a = rng.uniform(0, np.pi); L = rng.uniform(8, 25)
            zeichne(p0.astype(int), (p0 + L * np.array([np.cos(a), np.sin(a)])).astype(int), False)
        mb = m.astype(bool); k["erg"] = {"fehlt_kante": np.packbits(mb.ravel())}; k["tol_med_px"] = max(2.0, 2.0 * rauschen_px); nr = f"f{i}"
        if mit_kt: k["kt"] = dict(bin=kb)
        infos[nr] = k
        ys, xs = np.nonzero(mb); th = np.radians(ang[ys, xs] - 90.0)
        def wand(u_, v_):
            d = np.c_[(u_ - k["cx"]) / k["f"], (v_ - k["cy"]) / k["f"], np.ones(len(u_))] @ k["R"]; s_ = -k["C"][0] / d[:, 0]; return k["C"] + s_[:, None] * d
        P = wand(xs + 0.0, ys + 0.0); P2 = wand(xs + 4 * np.cos(th), ys + 4 * np.sin(th)); E = P2 - P; E /= np.maximum(np.linalg.norm(E, axis=1, keepdims=True), 1e-9)
        fl.append(dict(nr=nr, P=P.astype(np.float32), E=E.astype(np.float32)))
    return fl, infos


def main():
    ja, p = AF.farb_probe(*szene())
    pruef(ja, f"T1 Malerei ohne Stoerung -> Malerei: {p}")
    ja, p = AF.farb_probe(*szene(1.5, 15))
    pruef(p["eben"] >= 3 * p["relief"] and p["fotos_eben"] >= AF.MIN_FOTOS, f"T2 Malerei mit Rauschen 1,5 px + 15 Stoerlinien -> eben >= 3 x Relief, >= 3 Fotos: {p}")
    ja, p = AF.farb_probe(*szene(2.0, 25, quote=0.8, seed=2))
    pruef(p["eben"] > 2 * p["relief"], f"T3 Malerei mit Rauschen 2 px + 25 Stoerlinien, Quote 0,8 -> eben > 2 x Relief: {p}")
    for vs, name in ((-0.5, "T4 Laibung 0,5 m"), (0.4, "T5 Vorsprung 0,4 m")):
        for rp, st in ((0.0, 0), (1.5, 15)):
            ja, p = AF.farb_probe(*szene(rp, st, versatz=vs, seed=3))
            pruef(not ja and p["relief"] > p["eben"], f"{name} (Rauschen {rp}, Stoerung {st}) nie Malerei, Relief > eben: {ja} {p}")
    ja, p = AF.farb_probe(*szene(1.5, 40, kanten=0, seed=4))
    pruef(not ja and p["eben"] + p["relief"] <= 0.15 * p["punkte"], f"T6 nur Stoerlinien -> nie Malerei, <= 15 % verortet: {ja} {p}")
    # T7 versetzt bleibt versetzt: eine 'ebene' Fotokante dicht neben einer Modellkante (zu grosse Modellecke - die echte Ecke faellt auf die Modellflaeche)
    def bef(art, mitte, aus, schwere, fotos, **kw):
        return dict(art=art, mitte=list(mitte), ausdehnung_m=aus, schwere=schwere, fotos=list(fotos), n_fotos=len(fotos), n_sichtbar=len(fotos), _flecken=[{}], **kw)
    fk = bef("farbkante_flach", (-7.6, 9.4, 5.5), 2.0, 0.0, ["a", "b", "c"], schwere_roh=0.7, farbkante="belegt")
    r = AF.versetzt_zusammen([fk, bef("umriss_innen", (-7.6, 9.9, 5.4), 1.8, 0.4, ["b", "c", "d"])])
    pruef(len(r) == 1 and r[0]["art"] == "versetzt" and abs(r[0]["schwere"] - 1.1) < 1e-6, f"T7 ebene Fotokante 0,5 m neben Modellumriss -> versetzt S 1,1: {[(b['art'], b['schwere']) for b in r]}")
    fk = bef("farbkante_flach", (-7.7, 14.1, 14.1), 9.8, 0.0, ["a", "b", "c"], schwere_roh=1.6, farbkante="belegt")
    r = AF.versetzt_zusammen([fk, bef("zuviel_kante", (-7.7, 18.5, 14.0), 2.0, 0.3, ["b", "c", "d"])])
    pruef(sorted(b["art"] for b in r) == ["farbkante_flach", "zuviel_kante"], f"T7 Gegenprobe: 9,8 m Gemaelde paart nicht mit Modellkante 4,4 m daneben: {[b['art'] for b in r]}")
    # T8 (07.12., AF3, Fleck main1206d#3 Georgsbild hinter Aesten/Fahrdraehten): Malerei, deren Kanten nur zu 35 % in der fehlt_kante-Maske stehen, je Foto
    # 25 andere Stoerlinien (~93 % der Maskenpixel) -> mit richtungstreuem kt-Beleg Malerei (ALT/ohne kt: unbelegt). Gegenproben T9 Laibung 0,5 m / Vorsprung 0,4 m nie Malerei, T10
    # nur Stoerlinien nie Malerei, T11 ohne kt-Karte faellt die Probe sichtbar auf die Maske zurueck (beleg 'maske').
    ja, p = AF.farb_probe(*szene_kt())
    pruef(ja and p.get("beleg") == "kt", f"T8 Malerei hinter 25 Stoerlinien/Foto, Maske nur 35 % -> Malerei mit kt-Beleg: {ja} {p}")
    for vs, name in ((-0.5, "T9 Laibung 0,5 m"), (0.4, "T9 Vorsprung 0,4 m")):
        ja, p = AF.farb_probe(*szene_kt(versatz=vs))
        pruef(not ja and p["relief"] > p["eben"], f"{name} unter Stoerlinien (kt-Beleg) nie Malerei, Relief > eben: {ja} {p}")
    ja, p = AF.farb_probe(*szene_kt(kanten=0))
    pruef(not ja and p["eben"] + p["relief"] <= 0.15 * p["punkte"], f"T10 nur Stoerlinien (kt-Beleg) -> nie Malerei, <= 15 % verortet: {ja} {p}")
    ja, p = AF.farb_probe(*szene_kt(mit_kt=False))
    pruef(p.get("beleg") == "maske" and not ja, f"T11 ohne kt-Karte Rueckfall auf die Maske (sichtbar, wie ALT: Malerei unbelegt): {ja} {p}")
    for seed in (6, 7):
        ja, p = AF.farb_probe(*szene_kt(seed=seed)); jl, pl = AF.farb_probe(*szene_kt(seed=seed, versatz=-0.5))
        pruef(ja and not jl, f"T8/T9 weitere Zufallsszene {seed}: Malerei {ja} (eben {p['eben']}, einmalig {p['einmalig']}), Laibung {jl} (Relief {pl['relief']})")
    # T12-T15 (16.12.2026, F1, Finder-Fehlalarm kurz_20261216_004625#5 = Georgsbild Sued hinter Aesten/Fahrdraehten, Nutzerwahl 'ok, Finder-Fehlalarm'):
    # echte Fotos haben ueberall kurze Kanten (Geaest, Putz, Fugen) -> die Partner 'zeigen' fast jeden Punkt, 'einmalig' greift nicht (echt einmalig 0 von 600),
    # unklar ueberwiegt (351 von 600), und die Stoertreffer streuen BEIDSEITIG (Relief hinter 51 / vor 63). Die Punktregel 'eben >= MIN_QUOTE aller Punkte'
    # (135 < 180) sprach die Malerei nie frei, obwohl 40 von 63 Fotos ebene Kanten zeigen und die Wolke flach sagt (-0,03 m).
    # REGEL NEU (nur mit kt-Beleg UND Wolken-Gegenprobe flach): Foto-Quote 'Fotos mit ebenen Kanten >= MIN_QUOTE der Gruppenfotos' statt Punktquote,
    # Relief nur als Gegenbeleg, soweit es EINSEITIG ist (|hinter - vor|, Vorzeichen-Konsistenz wie kantentiefe KT_VORZEICHEN).
    sz = dict(baum=40, stoer=10, textur=3000)
    ja, p = AF.farb_probe(*szene_kt(**sz), wolke_flach=True)
    pruef(ja, f"T12 Malerei hinter echten Aesten + dichter Fototextur, Wolke flach -> Malerei (ALT: nein): {ja} {p}")
    ja, p = AF.farb_probe(*szene_kt(**sz))
    pruef(not ja, f"T13 dieselbe Szene OHNE Wolken-Gegenprobe (Wolke fehlt/widerspricht) -> alte Punktregel, keine Malerei: {ja} {p}")
    for vs, name in ((-0.5, "T14 Laibung 0,5 m"), (0.4, "T14 Vorsprung 0,4 m")):
        ja, p = AF.farb_probe(*szene_kt(versatz=vs, **sz), wolke_flach=True)
        pruef(not ja, f"{name} hinter Aesten + Textur, auch mit Wolke flach nie Malerei (einseitiges Relief): {ja} {p}")
    ja, p = AF.farb_probe(*szene_kt(maske_fotos=2, **sz), wolke_flach=True)
    pruef(not ja, f"T15 flache Kante nur in wenigen Fotos (wie Blendnische #4: 3 von 22 Fotos eben) -> keine Malerei: {ja} {p}")
    print(f"\n{'ALLE PRUEFUNGEN BESTANDEN' if not F else f'{len(F)} FEHLER'}")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
