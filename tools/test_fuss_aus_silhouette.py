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

print("ERGEBNIS:", "alle ok" if not FEHLER else f"{len(FEHLER)} FEHLER")
sys.exit(1 if FEHLER else 0)
