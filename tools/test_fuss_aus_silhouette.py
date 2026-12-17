#!/usr/bin/env python3
"""test_fuss_aus_silhouette.py - Klasse 'Fuss unter dem Messfenster' (17.12.2026, P-W): ausladender Fuss eines Rundkoerpers wird aus den Foto-Silhouetten gemessen,
gemeldet (FUSS_FEHLT) und ins Drehprofil gebaut. Synthetische Fotos (analytisch gerenderter Drehkoerper, Kameras im Format flaeche_ortho), ohne GPU.
 F1  Zylinder r 1,5 mit Fuss r 1,75 bis 0,6 m: Fuss gefunden (r +-3 cm, Oberkante +-0,15 m), FUSS_FEHLT gegen das alte Modell (Profil ab 1,25 m extrudiert).
 F2  NULLKONTROLLE glatter Zylinder: kein Fuss, keine Meldung.
 F3  MODELL = WAHRHEIT (Profil enthaelt den Fuss): Fuss gemessen, KEINE Meldung.
 F4  Streifen-Hintergrund (senkrechte Fremdkanten) + glatter Zylinder: keine Meldung; mit Fuss: Fuss weiter gefunden.
 F5  nur 2 Fotos: 'nicht_messbar' + Fotoauftrag-Zeile, nichts gebaut.
 F6  Fotos nur aus einem Sektor: kein Drehkoerper gebaut (einseitig oder nicht_messbar), keine FUSS_FEHLT-Meldung.
 F7  Einbau: profil_einbauen -> Modellradius am Fuss = Foto (Vergleich danach ruhig), Ausladung >= Druckmass 0,07 m.
 F8  Ausladung 4 cm (< Druckmass 7 cm): kein Fuss.
"""
import sys, os, math, numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import cv2
import fuss_aus_silhouette as FS

FEHLER = []
def pruef(b, text):
    print(("  ok    " if b else "  FEHLER ") + text)
    if not b: FEHLER.append(text)


def kamera(C, ziel, f=900.0, W=640, H=800):
    C = np.asarray(C, float); fw = np.asarray(ziel, float) - C; fw /= np.linalg.norm(fw)
    re = np.cross(fw, [0, 0, 1.0]); re /= np.linalg.norm(re); do = np.cross(fw, re)
    R = np.vstack([re, do, fw]); t = -R @ C
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=t.tolist(), f_px=f, cx=W / 2, cy=H / 2), R


def rendern(c, R, C, teile, streifen=False, seed=0):
    """Drehkoerper aus Zylinderstuecken teile=[(r, z0, z1)] (Achse 0,0) + Boden z 0 + Hintergrund. -> Graubild uint8."""
    W, H = int(c["cx"] * 2), int(c["cy"] * 2); u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    d = np.stack([(u - c["cx"]) / c["f_px"], (v - c["cy"]) / c["f_px"], np.ones_like(u)], -1) @ R; d /= np.linalg.norm(d, axis=-1, keepdims=True)
    rng = np.random.default_rng(seed)
    # Hintergrund: Wand 25 m hinter der Achse mit Textur (+ senkrechte Streifen)
    az = np.degrees(np.arctan2(d[..., 1], d[..., 0])); bg = 120 + 25 * np.sin(az * 0.7) + rng.normal(0, 3, d.shape[:2])
    if streifen: bg += 40 * (np.floor(az / 2.0) % 2)       # senkrechte Fremdkanten alle 2 Grad (~30 px), so kraeftig wie der Koerperumriss
    img = bg.copy(); tbest = np.full(d.shape[:2], np.inf)
    tb = np.where(d[..., 2] < -1e-6, -C[2] / np.where(d[..., 2] < -1e-6, d[..., 2], -1), np.inf)       # Boden z 0
    Pb = C + tb[..., None] * d; boden = np.isfinite(tb); img[boden] = 90 + 10 * ((np.floor(Pb[boden][:, 0] * 2) + np.floor(Pb[boden][:, 1] * 2)) % 2); tbest[boden] = tb[boden]
    for r, z0, z1 in teile:
        a = d[..., 0] ** 2 + d[..., 1] ** 2; b = 2 * (C[0] * d[..., 0] + C[1] * d[..., 1]); cc = C[0] ** 2 + C[1] ** 2 - r * r
        disc = b * b - 4 * a * cc; ok = disc > 0; t = np.where(ok, (-b - np.sqrt(np.maximum(disc, 0))) / (2 * np.maximum(a, 1e-12)), np.inf)
        z = C[2] + t * d[..., 2]; hit = ok & (t > 0) & (z >= z0) & (z <= z1) & (t < tbest)
        with np.errstate(invalid='ignore'): nx = (C[0] + t * d[..., 0]) / r; ny = (C[1] + t * d[..., 1]) / r; shade = 170 + 50 * (0.6 * nx + 0.8 * ny)
        img[hit] = shade[hit] + rng.normal(0, 2, hit.sum()); tbest[hit] = t[hit]
        tc = np.where(np.abs(d[..., 2]) > 1e-6, (z1 - C[2]) / np.where(np.abs(d[..., 2]) > 1e-6, d[..., 2], 1), np.inf)    # Deckel
        Pc = C + tc[..., None] * d; cap = (tc > 0) & (np.hypot(Pc[..., 0], Pc[..., 1]) <= r) & (tc < tbest); img[cap] = 215; tbest[cap] = tc[cap]
    return np.clip(img, 0, 255).astype(np.uint8)


def szene(teile, azimute, streifen=False, D=8.0):
    bilder = []
    for i, az in enumerate(azimute):
        C = np.array([D * math.cos(math.radians(az)), D * math.sin(math.radians(az)), 1.4]); c, R = kamera(C, [0, 0, 1.2])
        im = rendern(c, R, C, teile, streifen, seed=i); I, sk = FS.bild_vorbereiten(im, c, 1.5 * c["f_px"] / D); bilder.append((I, c, sk, f"k{i:02d}"))
    return bilder


A = np.array([0.0, 0.0]); RUND8 = [0, 40, 85, 130, 180, 225, 270, 315]
MIT_FUSS = [(1.75, 0.0, 0.6), (1.5, 0.6, 6.0)]; GLATT = [(1.5, 0.0, 6.0)]
PROFIL_ALT = [[z, 1.5, 50] for z in np.arange(1.25, 6.0, 0.5)]
PROFIL_WAHR = [[0.05, 1.75, 9], [0.55, 1.75, 9], [0.61, 1.5, 9]] + PROFIL_ALT

# F1
F, prof, beob = FS.messen(szene(MIT_FUSS, RUND8), A, 0.0, 1.5)
pruef(F["urteil"] == "fuss", f"F1 Fuss gefunden ({F['urteil']}, {F.get('grund') or F.get('merkmal')})")
if F["urteil"] == "fuss":
    rf = np.median([p[1] for p in F["profil"]])
    pruef(abs(rf - 1.75) <= 0.03, f"F1 Fussradius {rf:.3f} ~ 1,75"); pruef(abs(F["z_oben"] - 0.6) <= 0.15, f"F1 Oberkante {F['z_oben']} ~ 0,6")
    pruef(abs(F["r_ref"] - 1.5) <= 0.03, f"F1 Schaft r_ref {F['r_ref']} ~ 1,5")
z1 = FS.modell_vergleich(F, PROFIL_ALT, "t")
pruef(len(z1) == 1 and z1[0].startswith("FUSS_FEHLT"), f"F1 Meldung FUSS_FEHLT gegen altes Modell: {z1[:1]}")
# F7 Einbau
if F["urteil"] == "fuss":
    neu = FS.profil_einbauen(PROFIL_ALT, F)
    pruef(abs(FS.r_modell(neu, 0.3) - 1.75) <= 0.03 and abs(FS.r_modell(neu, 2.0) - 1.5) < 1e-6, f"F7 Einbau: Modell r(0,3) {FS.r_modell(neu, 0.3):.3f}, r(2,0) {FS.r_modell(neu, 2.0):.3f}")
    pruef(FS.modell_vergleich(F, neu, "t") == [], "F7 nach Einbau ruhig")
    gp = FS.gepaart(beob, F, PROFIL_ALT, neu)
    pruef(gp["kante_neu"] > gp["kante_alt"] + 0.2 and gp["anteil_neu_schlechter"] < 0.1, f"F7 gepaart alt/neu: {gp}")
    pruef(F["ausladung"] >= FS.AUSLADUNG_MIN, f"F7 Ausladung {F['ausladung']} >= Druckmass {FS.AUSLADUNG_MIN:.3f}")
# F2 Nullkontrolle
F2, _, _ = FS.messen(szene(GLATT, RUND8), A, 0.0, 1.5)
pruef(F2["urteil"] == "kein_fuss" and FS.modell_vergleich(F2, PROFIL_ALT, "t") == [], f"F2 Nullkontrolle glatt ruhig ({F2['urteil']})")
# F3 Modell = Wahrheit
pruef(FS.modell_vergleich(F, PROFIL_WAHR, "t") == [], "F3 Modell = Wahrheit ruhig")
# F4 Streifen
F4, _, _ = FS.messen(szene(GLATT, RUND8, streifen=True), A, 0.0, 1.5)
pruef(not any(z.startswith("FUSS_FEHLT") for z in FS.modell_vergleich(F4, PROFIL_ALT, "t")), f"F4 Streifen-Hintergrund ohne Fuss ruhig ({F4['urteil']})")
F4b, _, _ = FS.messen(szene(MIT_FUSS, RUND8, streifen=True), A, 0.0, 1.5)
pruef(F4b["urteil"] == "fuss", f"F4 Streifen + Fuss gefunden ({F4b['urteil']}, {F4b.get('grund') or F4b.get('merkmal')})")
# F5 zu wenig Fotos
F5, _, _ = FS.messen(szene(MIT_FUSS, [0, 90]), A, 0.0, 1.5); z5 = FS.modell_vergleich(F5, PROFIL_ALT, "t")
pruef(F5["urteil"] == "nicht_messbar" and z5 and z5[0].startswith("FUSS_NICHT_MESSBAR") and FS.profil_einbauen(PROFIL_ALT, F5) == PROFIL_ALT, f"F5 2 Fotos -> nicht_messbar ({F5['urteil']})")
# F6 ein Sektor
F6, _, _ = FS.messen(szene(MIT_FUSS, [0, 4, 8, 12]), A, 0.0, 1.5); z6 = FS.modell_vergleich(F6, PROFIL_ALT, "t")
pruef(F6["urteil"] != "fuss" and not any(z.startswith("FUSS_FEHLT") for z in z6), f"F6 ein Sektor -> kein Drehkoerper ({F6['urteil']}: {z6[:1]})")
# F8 unter Druckmass
F8, _, _ = FS.messen(szene([(1.54, 0.0, 0.6), (1.5, 0.6, 6.0)], RUND8), A, 0.0, 1.5)
pruef(F8["urteil"] == "kein_fuss", f"F8 Ausladung 4 cm < Druckmass -> kein Fuss ({F8['urteil']})")

# ---- 17.12.2026 P-W Runde 2: STETIGER ANLAUF statt Sprungstelle (Echtlauf 004231: Foto zeigt stetigen Anlauf, Messung lieferte Stufe 0,085 m) ----
def profil_teile(rfun, z_bis=6.0, dz=0.02, z_anlauf=2.0):
    """Drehkoerper r(z) als Stapel duenner Zylinderscheiben (dz) bis z_anlauf, darueber ein Stueck."""
    T = [(float(rfun(z + dz / 2)), z, z + dz) for z in np.arange(0.0, z_anlauf, dz)]
    return T + [(float(rfun(z_anlauf + 0.01)), z_anlauf, z_bis)]

def r_konkav(z): return 1.5 + 0.30 * max(0.0, 1 - z / 1.2) ** 2      # konkaver Anlauf: unten 30 cm breiter, ab 1,2 m Schaft
def r_linear(z): return 1.5 + 0.20 * max(0.0, 1 - z / 1.0)            # linearer Anlauf 20 cm, ab 1,0 m Schaft

# F9 konkaver Anlauf: Profil je Hoehe innerhalb 3 cm, Formfamilie konkav (aus den Daten gewaehlt), Oberkante +-0,25 m
F9, _, b9 = FS.messen(szene(profil_teile(r_konkav), RUND8), A, 0.0, 1.5)
pruef(F9["urteil"] == "fuss", f"F9 konkaver Anlauf gefunden ({F9['urteil']}, {F9.get('grund') or F9.get('merkmal')})")
if F9["urteil"] == "fuss":
    pruef(F9.get("form") == "konkav", f"F9 Formfamilie {F9.get('form')} (erwartet konkav; Kreuzwerte {F9.get('formwahl', {}).get('kreuz')})")
    dev = [abs(FS.r_modell(F9["profil"], z) - F9["r_ref"] - (r_konkav(z) - 1.5)) for z in (0.05, 0.35, 0.65, 0.95)]
    pruef(max(dev) <= 0.03, f"F9 Anlauf-Profil relativ zum Schaft je Hoehe <= 3 cm (Abweichungen {np.round(dev, 3).tolist()})")
    pruef(abs(F9["z_oben"] - 1.2) <= 0.25, f"F9 Oberkante Anlauf {F9['z_oben']} ~ 1,2")
    pruef(abs(F9["r_ref"] - 1.5) <= 0.015, f"F9 Schaft r_ref {F9['r_ref']} ~ 1,5")
    neu9 = FS.profil_einbauen(PROFIL_ALT, F9); gp9 = FS.gepaart(b9, F9, PROFIL_ALT, neu9)
    pruef(gp9["kante_neu"] > gp9["kante_alt"] + 0.1 and gp9["anteil_neu_besser"] > gp9["anteil_neu_schlechter"] + 0.2, f"F9 gepaart alt/neu: {gp9}")
# F10 linearer Anlauf -> Familie linear
F10, _, _ = FS.messen(szene(profil_teile(r_linear), RUND8), A, 0.0, 1.5)
pruef(F10["urteil"] == "fuss" and F10.get("form") == "linear", f"F10 linearer Anlauf -> Familie {F10.get('form')} ({F10['urteil']}, {F10.get('formwahl', {}).get('kreuz')})")
# F1b Stufe bleibt Stufe (Familie aus den Daten, nicht vorgegeben)
pruef(F.get("form") == "stufe", f"F1b Stufen-Fuss -> Familie {F.get('form')} ({F.get('formwahl', {}).get('kreuz')})")
# F11 NULLKONTROLLE Zylinder bei 5 cm falscher Achse (Lage aus der Wolke ungenau): ruhig, Schaftradius ohne Versatz (Klasse 4,5-cm-Versatz r_ref 1,62 / 1,665)
F11, _, _ = FS.messen(szene(GLATT, RUND8), np.array([0.05, -0.03]), 0.0, 1.5)
pruef(F11["urteil"] == "kein_fuss", f"F11 Zylinder, Achse 5 cm daneben: ruhig ({F11['urteil']}, {F11.get('grund')})")
pruef(F11.get("r_ref") is not None and abs(F11["r_ref"] - 1.5) <= 0.015, f"F11 r_ref {F11.get('r_ref')} ~ 1,5 trotz Achsversatz (Versatz {F11.get('achse_versatz')})")
# F12 Sektor-Ungleichgewicht (6 Fotos aus Nordost, je 1 aus drei anderen Richtungen) + Achse daneben: Schaftradius bleibt (jede Richtung zaehlt gleich)
F12, _, _ = FS.messen(szene(GLATT, [30, 35, 40, 45, 50, 55, 160, 250, 320]), np.array([0.06, 0.04]), 0.0, 1.5)
pruef(F12.get("r_ref") is not None and abs(F12["r_ref"] - 1.5) <= 0.02, f"F12 ungleiche Sektoren: r_ref {F12.get('r_ref')} ~ 1,5")

# F13 STOERER am Fuss (Fahrrad: Streifen vor der rechten Fusskante in 4 von 8 Fotos) MIT Stoermaske: Anlauf weiter richtig, Stoerer-Beobachtungen gezaehlt
def stoerer_szene(teile, azimute, maske_mitgeben, D=8.0):
    bilder = []
    for i, az in enumerate(azimute):
        C = np.array([D * math.cos(math.radians(az)), D * math.sin(math.radians(az)), 1.4]); c, R = kamera(C, [0, 0, 1.2])
        im = rendern(c, R, C, teile, seed=i); mk = np.zeros(im.shape, bool)
        if i % 2 == 0:                                                             # Fahrrad vor der rechten Fusskante, 0..0,9 m
            T = FS.tangenten(A, C, 1.65); import flaeche_ortho as FO
            p = FO.projektion(np.array([[*T[1], 0.0], [*T[1], 0.9]]), c)[0]
            x0 = int(p[:, 0].min() - 70); x1 = int(p[:, 0].max() + 25); y0 = int(p[:, 1].min()); y1 = int(p[:, 1].max())
            x0, y0 = max(x0, 0), max(y0, 0); sub = im[y0:y1, x0:x1]; xx = np.arange(sub.shape[1])[None, :]
            im[y0:y1, x0:x1] = np.where((xx // 9) % 2 == 0, 30, 230).astype(np.uint8); mk[y0:y1, x0:x1] = True
        I, sk = FS.bild_vorbereiten(im, c, 1.5 * c["f_px"] / D)
        m_ = cv2.resize(mk.astype(np.uint8), (I.shape[1], I.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
        bilder.append((I, c, sk, f"k{i:02d}", m_ if maske_mitgeben else None))
    return bilder
F13, _, _ = FS.messen(stoerer_szene(profil_teile(r_konkav), RUND8, True), A, 0.0, 1.5)
pruef(F13["urteil"] == "fuss" and F13.get("stoerer", {}).get("werte_maskiert", 0) > 0, f"F13 Stoerer mit Maske: {F13['urteil']}, Stoerer {F13.get('stoerer')}")
if F13["urteil"] == "fuss":
    d13 = [abs(FS.r_modell(F13["profil"], z) - F13["r_ref"] - (r_konkav(z) - 1.5)) for z in (0.05, 0.35, 0.65)]
    pruef(max(d13) <= 0.04, f"F13 Profil trotz Stoerer <= 4 cm ({np.round(d13, 3).tolist()})")
F13b, _, _ = FS.messen(stoerer_szene(profil_teile(r_konkav), RUND8, False), A, 0.0, 1.5)
pruef(F13b.get("stoerer", {}).get("fotos_ohne_maske", 0) == 8, f"F13b ohne Maske laut gemeldet: {F13b.get('stoerer')}")

# F14 VERSATZ JE ANSICHT (Kamera-Restfehler: Bildmitte je Foto +-4 px daneben = Umriss je Ansicht +-3,5 cm, so gross wie der Anlauf): Profil bleibt innerhalb 3 cm
def szene_cx(teile, azimute, D=8.0, seed=5):
    rng = np.random.default_rng(seed); bilder = []
    for i, az in enumerate(azimute):
        C = np.array([D * math.cos(math.radians(az)), D * math.sin(math.radians(az)), 1.4]); c, R = kamera(C, [0, 0, 1.2])
        im = rendern(c, R, C, teile, seed=i); c = dict(c, cx=c["cx"] + float(rng.choice([-4.0, 4.0])))       # Kalibrierung minimal falsch -> Umriss je Ansicht verschoben
        I, sk = FS.bild_vorbereiten(im, c, 1.5 * c["f_px"] / D); bilder.append((I, c, sk, f"k{i:02d}"))
    return bilder
F14, _, _ = FS.messen(szene_cx(profil_teile(r_konkav), RUND8), A, 0.0, 1.5)
pruef(F14["urteil"] == "fuss", f"F14 Versatz je Ansicht: Anlauf gefunden ({F14['urteil']}, {F14.get('grund') or F14.get('merkmal')}, eigen {F14.get('eigenversatz')})")
if F14["urteil"] == "fuss":
    d14 = [abs(FS.r_modell(F14["profil"], z) - F14["r_ref"] - (r_konkav(z) - 1.5)) for z in (0.05, 0.35, 0.65, 0.95)]
    pruef(max(d14) <= 0.03, f"F14 Profil je Hoehe <= 3 cm trotz Versatz je Ansicht ({np.round(d14, 3).tolist()})")
# F15 MODELLBODEN ZU HOCH (Boden im Modell 0,3 m ueber der Strasse, Echtlauf 004231: Wolke am Fuss -0,25..-0,3): Messfenster reicht unter den Modellboden,
#     Anlauf ab dem Modellboden richtig, Turm unter dem Modellboden gemeldet
F15, _, _ = FS.messen(szene(profil_teile(r_konkav), RUND8), A, 0.3, 1.5)
pruef(F15["urteil"] == "fuss" and len(F15.get("unter_modellboden") or []) >= 2, f"F15 Modellboden 0,3 zu hoch: {F15['urteil']}, unter Modellboden {F15.get('unter_modellboden')}")
if F15["urteil"] == "fuss":
    d15 = [abs(FS.r_modell(F15["profil"], z) - F15["r_ref"] - (r_konkav(z) - 1.5)) for z in (0.35, 0.65, 0.95)]
    pruef(max(d15) <= 0.03, f"F15 Profil ab Modellboden <= 3 cm ({np.round(d15, 3).tolist()})")

print("ERGEBNIS:", "alle ok" if not FEHLER else f"{len(FEHLER)} FEHLER")
sys.exit(1 if FEHLER else 0)
