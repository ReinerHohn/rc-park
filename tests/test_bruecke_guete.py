#!/usr/bin/env python3
"""test_bruecke_guete.py - K3 (27.11.2026): robuste Guete im Bruecken-Render-Abgleich (tools/bruecke_render.py, Schalter RCPARK_BRUECKE_GUETE). CPU, ~30 s, ohne Rendern.

Befund render3 (echte Fotos): nur ~10-25 % der Modellkanten haben eine Fotokante; die alte Guete 'belegt - 0,25 x unbelegt' bestraft dann jedes richtige
Zusatzbauteil (Holm 5,29 dicht ueber der Unterkante, Bruestung 0,44 m). Szene hier (Bildraster, Wahrheit bekannt, frei gewaehlte Testzahlen):
Unterkante/Riegel/Traufe waagrecht, Holm bei y=180 (Parameter), 10 Pfosten von der Unterkante bis zum Holm. Das 'Foto' zeigt von jeder wahren Kante nur
einen Anteil (Praezision) und viele Stoerkanten (Laub, Strasse); 8 Fotos, Guete = Mittel. Gesucht wird die Holmhoehe.
Holmhoehe abgetastet 72..220 px in 4-px-Schritten (Wahrheit 180 liegt im Raster).
  1 NIEDRIGE PRAEZISION (10 %)  100 Stoerkanten: 'strafe' waehlt zu tief (Befund render3), 'kontrast' exakt; 1500 Stoerkanten (4 Saaten): 'strafe' immer am Rand
                                (mehr Modell gewinnt), 'kontrast' Median-Fehler <= 12 px (Rauschgrenze: einzelne Saaten +12..+32 px).
  2 TAUSCH Praezision 5/10/30 % x Stoerkanten 0/100/400  'kontrast' waehlt immer exakt (Wahl haengt nicht an der Praezision der Fotokanten).
  3 DOPPELKANTE  zweite Modellkante 2 px neben der Holmkante bringt <= 1/10 der echten (Versuch 27.11. 'Summe minus Zufallsrate': doppelt belohnt).
  4 ZUFALLSKANTE  Zusatzkante ohne Fotokante in den Stoerkanten bringt <= 1/4 dessen, was die echte Holmkante bringt.
  5 GEGENPROBE  ohne Schalter (und bei unbekanntem Wert) Guete bitgleich zum alten Code (Kopie unten); Guard: jede Verschiebung faellt aus dem Bild -> Foto faellt auf 'strafe'.
Aufruf: test_bruecke_guete.py [--fehler alt]   ('alt' = neue Pruefungen mit der alten Guete -> muss ROT werden). rc 0 = alle bestanden.
"""
import sys, os, math
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(HIER), "tools"))
import bruecke_render as BR

FEHLER = sys.argv[sys.argv.index("--fehler") + 1] if "--fehler" in sys.argv else ""
F = 0
W, H = 420, 300; X0, X1 = 30, 390; Y_U, Y_R, Y_T, Y_HOLM = 60, 230, 260, 180; PFOSTEN = [X0 + 40 * k for k in range(10)]
N_FOTOS = 8


def pruef(name, ok, info=""):
    global F
    print(("  ok     " if ok else "  FEHLER ") + name + (f"  [{info}]" if info else ""), flush=True)
    if not ok: F += 1


def foto(praez, n_stoer, saat=1):
    """Fotokanten: von jeder WAHREN Kante nur der Anteil praez (Stuecke >= 12 px an zufaelliger Stelle) + n_stoer Stoerkanten (Laenge 12-40, Richtung zufaellig)."""
    rng = np.random.default_rng(saat); seg = []
    def stuecke(a, b, fest, waag):
        L = b - a; n = max(1, int(praez * L // 12.0)); lang = max(12.0, praez * L / n)
        for i in range(n):
            s = a + i * L / n + rng.uniform(0, max(0.0, L / n - lang)); e = min(b, s + lang)
            seg.append((s, fest, e, fest) if waag else (fest, s, fest, e))
    for y in (Y_U, Y_HOLM, Y_R, Y_T): stuecke(X0, X1, y, True)
    for x in PFOSTEN: stuecke(Y_U, Y_HOLM, x, False)
    for _ in range(n_stoer):
        x, y = rng.uniform(0, W), rng.uniform(0, H); L = rng.uniform(12, 40); a = rng.uniform(0, np.pi)
        seg.append((x, y, x + L * math.cos(a), y + L * math.sin(a)))
    seg = np.array(seg, float); seg[:, [0, 2]] = np.clip(seg[:, [0, 2]], 0, W - 1); seg[:, [1, 3]] = np.clip(seg[:, [1, 3]], 0, H - 1)
    return BR.FotoKanten(dict(), None, teiler=1, segmente=seg, groesse=(H, W))


def fotos(praez, n_stoer, saat=1, n=N_FOTOS):
    """n Fotos derselben Szene (je eigene sichtbare Stuecke und Stoerkanten); Guete = Mittel ueber die Fotos wie in Abgleich.guete."""
    return [foto(praez, n_stoer, saat * 100 + j) for j in range(n)]


def punkte(segmente):
    """Modellsegmente (Bildraster) -> sichtbare Abtastpunkte wie in foto_guete (Klasse, Pixel, Bildlaenge)."""
    kl, u, v, w = [], [], [], []
    for x1, y1, x2, y2 in segmente:
        L = math.hypot(x2 - x1, y2 - y1); n = max(2, int(math.ceil(L)) + 1); s = np.linspace(0, 1, n)
        u.append(np.round(x1 + (x2 - x1) * s).astype(int)); v.append(np.round(y1 + (y2 - y1) * s).astype(int)); w.append(np.full(n, L / (n - 1)))
        kl.append(np.full(n, BR._klasse(np.array([math.atan2(y2 - y1, x2 - x1)]))[0]))
    return np.concatenate(kl), np.clip(np.concatenate(u), 0, W - 1), np.clip(np.concatenate(v), 0, H - 1), np.concatenate(w)


def modell(y_h, extra=()):
    seg = [(X0, y, X1, y) for y in (Y_U, y_h, Y_R, Y_T)] + [(x, Y_U, x, y_h) for x in PFOSTEN] + list(extra)
    return punkte(seg)


def guete(fks, pk, art):
    kl, u, v, w = pk; res = [BR.kanten_guete(fk, kl, u, v, w, BR.TAU, null=(art == "kontrast")) for fk in fks]
    return float(BR.guete_je_foto(res, art)[0].mean())


def wahl(fk, art):
    ys = np.arange(72, 221, 4); g = [guete(fk, modell(y), art) for y in ys]; return int(ys[int(np.argmax(g))])


NEU = "strafe" if FEHLER == "alt" else "kontrast"

print("1 NIEDRIGE PRAEZISION (10 %): duenne Stoerkanten (100) und sehr viele (1500)")
fk1 = fotos(0.10, 100)
y_alt, y_neu = wahl(fk1, "strafe"), wahl(fk1, NEU)
pruef("alte Guete 'strafe', 100 Stoerkanten: waehlt zu tief (Befund render3 nachgestellt)", y_alt < Y_HOLM - 40, f"Holm {y_alt} px, Wahrheit {Y_HOLM}")
pruef(f"neue Guete '{NEU}', 100 Stoerkanten: wahrer Holm", abs(y_neu - Y_HOLM) <= 2, f"Holm {y_neu} px")
wa, wn = [], []
for sa in range(1, 5):          # sehr dicht (~30 % der Bildflaeche Kante): Wahl streut je Saat -> 4 Saaten, Median des Fehlers
    fk_d = fotos(0.10, 1500, saat=sa); wa.append(wahl(fk_d, "strafe")); wn.append(wahl(fk_d, NEU))
pruef("alte Guete 'strafe', 1500 Stoerkanten: waehlt immer den Rand (mehr Modell gewinnt)", min(wa) >= 216, f"Holm {wa} px")
pruef(f"neue Guete '{NEU}', 1500 Stoerkanten: Median-Fehler <= 12 px", float(np.median(np.abs(np.array(wn) - Y_HOLM))) <= 12, f"Holm {wn} px")

print("2 TAUSCH Praezision 5/10/30 % x Stoerkanten 0/100/400 (eigene Saat)")
for praez in (0.05, 0.10, 0.30):
    for n_st in (0, 100, 400):
        y = wahl(fotos(praez, n_st, saat=7), NEU)
        pruef(f"'{NEU}' Praezision {praez:.0%}, {n_st} Stoerkanten", abs(y - Y_HOLM) <= 2, f"Holm {y} px")

print("3 DOPPELKANTE / 4 ZUFALLSKANTE (Praezision 10 %, 400 Stoerkanten)")
fk = fotos(0.10, 400)
g1 = guete(fk, modell(Y_HOLM), NEU)
ohne = guete(fk, punkte([(X0, y, X1, y) for y in (Y_U, Y_R, Y_T)] + [(x, Y_U, x, Y_HOLM) for x in PFOSTEN]), NEU)
gewinn_echt = g1 - ohne
gewinn_doppelt = guete(fk, modell(Y_HOLM, extra=[(X0, Y_HOLM + 2, X1, Y_HOLM + 2)]), NEU) - g1
gewinn_zufall = guete(fk, modell(Y_HOLM, extra=[(X0, 120, X1, 120)]), NEU) - g1
pruef("echte Holmkante bringt Guete", gewinn_echt > 0, f"+{gewinn_echt:.1f}")
pruef("zweite Modellkante 2 px neben dem Holm: <= 1/10 der echten Holmkante", gewinn_doppelt <= 0.1 * gewinn_echt, f"{gewinn_doppelt:+.1f}")
pruef("Zusatzkante bei y=120 (keine wahre Kante): <= 1/4 der echten Holmkante", gewinn_zufall <= 0.25 * gewinn_echt, f"{gewinn_zufall:+.1f}")


# ---- 5 GEGENPROBE: alter Code (Kopie aus bruecke-baustein b09b55689, foto_guete ab Zeile 99) gegen den Weg ohne Schalter
def alt_guete(fk, kl, u_, v_, w, tau):
    NB = BR.NB; d = fk.dt[kl, v_, u_].astype(np.float32) / BR.DQ; p = np.clip(1 - d / tau, 0, 1)
    unbelegt = float(((1 - p) * w).sum())
    m = int(math.ceil(tau)) + 1; y0, y1 = max(0, v_.min() - m), min(fk.H, v_.max() + m + 1); x0, x1 = max(0, u_.min() - m), min(fk.W, u_.max() + m + 1)
    Mm = np.zeros((NB, y1 - y0, x1 - x0), np.uint8); Mm[kl, v_ - y0, u_ - x0] = 1
    belegt = 0.0
    for b_ in range(NB):
        py, px = fk.pix[b_]; s = (py >= y0) & (py < y1) & (px >= x0) & (px < x1)
        if not s.any(): continue
        u = Mm[b_] | Mm[(b_ - 1) % NB] | Mm[(b_ + 1) % NB]
        if not u.any(): continue
        ys_, xs_ = py[s] - y0, px[s] - x0
        dm = cv2.distanceTransform((1 - u).astype(np.uint8), cv2.DIST_L2, 3)[ys_, xs_]; belegt += float(np.clip(1 - dm / tau, 0, 1).sum())
    return belegt - BR.STRAFE * unbelegt


print("5 GEGENPROBE ohne Schalter + Guard")
alt_env = os.environ.pop("RCPARK_BRUECKE_GUETE", None)
pruef("ohne Umgebungsvariable: Art 'strafe'", BR.guete_art() == "strafe")
os.environ["RCPARK_BRUECKE_GUETE"] = "quatsch"; pruef("unbekannter Wert -> 'strafe'", BR.guete_art() == "strafe"); os.environ.pop("RCPARK_BRUECKE_GUETE")
gleich = True
for tau in (BR.TAU, 5.0, 8.0):
    for y in (70, 120, 180, 220):
        kl, u, v, w = modell(y); a = [alt_guete(f, kl, u, v, w, tau) for f in fk]
        n = BR.guete_je_foto([BR.kanten_guete(f, kl, u, v, w, tau) for f in fk], BR.guete_art())[0].tolist()
        if a != n: gleich = False; print(f"    tau {tau} Holm {y}: alt {a!r} neu {n!r}")
pruef("ohne Schalter bitgleich zum alten Code (3 tau x 4 Modelle x 8 Fotos)", gleich)
y_ohne = wahl(fk1, BR.guete_art()); pruef("ohne Schalter dieselbe Wahl wie die alte Guete", y_ohne == y_alt, f"{y_ohne} gegen {y_alt}")
# Guard: Bild so niedrig, dass jede Verschiebung zu > 50 % aus dem Bild faellt -> None -> Foto alter Weg
fk_klein = BR.FotoKanten(dict(), None, teiler=1, segmente=np.array([(X0, 5.0, X1, 5.0)]), groesse=(10, W))     # 10 px hoch: jede Verschiebung >= 6 px faellt hinaus
klr, ur, vr, wr = punkte([(X0, 5, X1, 5)]); r = BR.kanten_guete(fk_klein, klr, ur, vr, wr, BR.TAU, null=True); Fr, nf = BR.guete_je_foto([r], "kontrast")
pruef("Guard Bildrand: Nullmodell None -> Fallback 'strafe'", r[4] is None and nf == 1 and abs(Fr[0] - (r[0] - BR.STRAFE * r[1])) < 1e-9, f"null {r[4]}, fallback {nf}")
if alt_env is not None: os.environ["RCPARK_BRUECKE_GUETE"] = alt_env

print(f"{'ALLE BESTANDEN' if F == 0 else f'{F} FEHLER'}")
sys.exit(1 if F else 0)
