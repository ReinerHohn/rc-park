#!/usr/bin/env python3
"""konvergenz.py <objekt.json> --lauf ID [--daten DIR] [--lesen DIR] [--fein-json F] [--aus DIR] [--k 5] [--schwelle 0.02] [--trocken]
FESTE, OBJEKTIVE Messgroesse je Seite und Lauf + PLATEAU-Erkennung (Nutzer 24.11.2026: "Augenmass ist doof").

Warum: Jeder Kettenlauf waehlte fuer das Foto-Tor andere Fotos (kam_wahl der Kantenstufe) -> audit/foto_diff_*.json gemischt aus 22.-24.11., keine Seite,
keine Zeitreihe, Laeufe nicht vergleichbar (Lehre NICHTS_GEBRACHT 10.11. Kreis a205314: Tor-Gewinn nur auf GEMEINSAMEN Fotos rechnen).

1. FESTER FOTOSATZ je Seite (audit/konvergenz_fotosatz.json, einmal automatisch gewaehlt, danach NICHT geaendert):
   Seite = Wand des Grundrisses objekt.json rahmen_wand (u0..u1 x v0..v1, z 0..hoehe_m; sonst STL-Huelle) mit Aussennormale +x/-x/+y/-y;
   Name IMMER aus objekt.json seiten_konvention (keine eigene Kompassrechnung, Lehre 24.11.).
   Je K-Datei (messprotokoll/K-*.json, kamera_rahmen.kamera_ok, sfm_guete nicht 'schlecht'): Wand mit groesster Guete
      g = cos(Blick gegen Aussennormale, 3D) x Abdeckung (Anteil eines 9x9-Wandgitters im Bild) x Groesse (Bildanteil der Wand / 0,3, max 1),
      nur Kamera vor der Wand, cos >= cos 40 Grad, Abdeckung >= 0,5. Fuer die besten 4k je Seite Schaerfe (Laplace-Varianz, relativ zum besten);
      Wertung g x Schaerfe(0,2..1); Vielfalt: kein zweites Foto < 3 m und < 15 Grad Blickunterschied zu einem gewaehlten (Videobilder-Dubletten).
   k = 5 je Seite (BEGRUENDUNG): Seitenwert = MEDIAN je Seite; der Median aus 5 haelt 2 ausgefallene/falsche Kameras aus (aus 3 nur 1). Nachweis
      foto_tor_bezug 17.11.: je Foto traegt das Vorzeichen nur zu ~83 %, erst das Mittel ueber Fotos trennt (6 Fotos 84 %, ~10 Fotos 92 %) -> 4 Seiten x 5
      = 20 Fotos im Ganzen; mehr kostet je Foto ~10 s GPU am Kettenende, Seiten mit wenig Fotos (Rueckseite) haben ohnehin selten mehr als 5 gute.
   Pflege: verschwindet ein Foto (K-Datei weg/veraltet/'schlecht', Bild weg, Kamera nicht mehr vor dieser Seite), wird es durch das beste noch nicht
   gewaehlte Foto dieser Seite ersetzt, gemeldet und die Seite in diesem Lauf als BRUCH markiert (Reihe beginnt dort neu). Sonst bleibt der Satz.
2. GROBES F1 je Foto aus foto_diff (Kettenmodus: tools/foto_diff_batch.py auf das End-STL, Ausgabe <daten>/konvergenz/<lauf>/, das Objekt-audit bleibt
   unberuehrt): P = 1 - anteil_modellkanten_ohne_foto, R = 1 - anteil_fotokanten_ohne_modell, F1 = 2PR/(P+R); nicht beurteilbar -> zaehlt nicht.
   Seite = Median der F1 ihrer Fotos; keine beurteilbare Aufnahme -> "kein Beleg" (None, NIE 0).
   GRENZE (ANNAHME): foto_diff bewertet das ganze im Foto sichtbare Modell (bei senkrechtem Blick ueberwiegt die Seite, Nachbarseiten/Dach zaehlen mit);
   tol 0,35 m (= 4 mm H0) -> Feinteile bewegen das grobe F1 kaum, deshalb 3.
3. FEINES F1 je Bauteil (Nachtrag 24.11.): Bauteile + Kamerawahl aus audit/neben_details.json (Stufe neben_details: beste SfM-Kamera je Bauteil), Geometrie
   (Fassadenrahmen o/d/n + u/z/w bzw. Achse/r/z) und Kameras beim ersten Lauf EINGEFROREN. Messung tools/teil_fotoform.py f1_fein (voll aufgeloeste Kanten,
   FEIN_TOL_M 3 cm ueber die Teiltiefe in Pixel; trennt Formfamilien, wo das Haupt-F1 blind war - kanten-messen.md 11.11.) am Bauteil-STL, das aus dem
   End-STL mit neben_details.auswahl ausgeschnitten wird. BELASTBAR nur, wenn die wirksame Aufloesung am Bauteil 2 x rms_px x Abstand / f (Kamerafehler in
   Metern) und 3 cm hoechstens 5 cm ist (Ziel ~5 cm: 0,6 mm H0, unter dem Druckmindestmass 0,8 mm = 7 cm echt - feiner bringt nichts). Fernere Kameras ->
   "fein nicht belastbar (x cm)" -> Fotoauftrag (Nahaufnahme). Seite fein = Median der Bauteile ihrer Fassaden (Normale -> Achse -> seiten_konvention);
   Rundteile (dach_profil) eigene Gruppe "rund".
4. STATUS je Seite (KEIN "fertig"; Nutzer 24.11.: Plateau = Methode erschoepft, nicht Stillstand): Reihe ab dem letzten Bruch, nur Laeufe mit Beleg.
   Gewinn der letzten zwei Laeufe je < Schwelle (grob UND fein, soweit belegt) -> "PLATEAU (Methode erschoepft)" + WO der Restfehler sitzt (groesste
   FEHLT/FALSCH-Treffer der foto_diff je Bauteil/Zone, Bauteile mit groesstem Fein-Defizit) -> gezielt neue Methode; sonst "steigt";
   letzter Gewinn < -Schwelle -> "faellt (Rueckschritt)"; < 3 belegte Laeufe -> "Reihe zu kurz"; kein Beleg -> "kein Beleg (Datendecke -> Fotoauftrag)".
   SCHWELLE 2 Prozentpunkte (BEGRUENDUNG): gleicher Stand + gleiche Kameras messen bitgleich (foto_tor_bezug-Nachweis 17.11.: Wiederholung = 0); die echte
   Lauf-zu-Lauf-Streuung kommt aus den neu geschaetzten Kameras. Gibt es in der Reihe zwei Laeufe mit gleichem STL-Hash (= gleicher Stand), wird ihre
   Differenz als gemessene Streuung genommen: Schwelle = max(2 pp, 2 x Streuung). Zusaetzlich je Seite die Standardabweichung der F1 ueber die
   Fotos (spreizung_fotos: Lage der Fotos zueinander, KEIN Rauschen - der Gewinn wird deshalb GEPAART je Foto gerechnet, siehe gewinn()).
5. VERLUST WOLKE -> MODELL je Seite (Nachtrag 24.11., tools/konvergenz_wolke.py): dieselben Fotos, dieselbe foto_diff-Kantenlogik fuer die DICHTE WOLKE der
   Kette (Punkte + PCA-Normalen, Splat/Tiefentest des Punktrenders) und gepaart fuer das Modell in derselben Punktfassung; Bewertungsbereich, dmed und
   Verdecker vom Modell -> f1_wolke, f1_modell_gleich, verlust = f1_wolke - f1_modell_gleich (Median je Foto), status_wolke "Modellierung verliert" /
   "Daten fehlen" / "Modell besser als Wolke" / "gleich" (Schwellen ANNAHME mit Begruendung dort). --ohne-wolke schaltet ab; --lesen liest
   DIR/konvergenz_wolke.json, sonst <quelle>/konvergenz_wolke.json.
6. FORMSITZ (Nachtrag 24.11. abends, tools/formsitz.py; MESSFEHLER: das grobe F1 lag am Schwabentor je Seite nur 0,00-0,16 ueber Zufall = blind fuer den
   Formsitz): Tiefen-IoU Modell gegen dichte Wolke aus denselben Kameras (|dz| < 25 cm), Zufall = Modell 1,3/2,1 m verschoben, Trennschaerfe = Wolkenhaelfte
   gegen Wolkenhaelfte minus deren Zufall (was ein perfektes Modell hier ueber Zufall laege). Felder formsitz, formsitz_null, formsitz_trennschaerfe,
   formsitz_relativ, formsitz_trennt, med_dz, a10, a25, kontur. ER ERSETZT DAS GROBE F1 IM URTEIL: status = steigt/PLATEAU/faellt aus der formsitz-Reihe
   (+ fein wie bisher), aber NUR wenn formsitz_trennt; sonst "nicht trennbar (Zufallsniveau)" (kein PLATEAU). Ohne Formsitz (keine Wolke, --ohne-formsitz)
   bleibt das alte Urteil aus dem groben F1 mit HINWEIS (Rueckfall, nicht trennscharf). --lesen liest DIR/formsitz.json.
7. HOEHENSITZ (Nachtrag 24.11. nachts, tools/hoehensitz.py; Befund: der Formsitz ist fast HOEHENBLIND, Modell +-0,3 m in z -> Abfall <= 0,005): waagerechte
   Strukturlinien (Traufe, Gesimse, Dachfuss, Sohlbank/Sturz, Uhrkanten) als Spruenge der Aussenlage je Wandstreifen und Hoehe im 3D-Rahmen je Seite, Modell
   gegen dichte Wolke; Zufall = Modell 1,3/2,1 m in z, Trennschaerfe = Wolkenhaelfte gegen Wolkenhaelfte minus deren Zufall. Felder hoehensitz,
   hoehensitz_null, hoehensitz_trennschaerfe, hoehensitz_trennt, hoehe_a10, hoehe_a25, hoehe_med_dz, hoehe_fehler (Linien mit falscher Hoehe).
   URTEIL: status_hoehe = steigt/PLATEAU/faellt aus der hoehensitz-Reihe NUR wenn hoehensitz_trennt; es ergaenzt den Seitenstatus (status_mit_hoehe):
   faellt die Hoehe, faellt die Seite; steigt sie, ist die Seite nicht im PLATEAU. --ohne-hoehe schaltet ab; --lesen liest DIR/hoehensitz.json.
Ausgabe: Zeile in audit/konvergenz.jsonl (lauf, zeit, git, stl_sha, je Seite F1 grob/fein + n + Status + Restfehler), Text, audit/konvergenz.png (F1 je
Seite ueber die Laeufe, grob und fein). --lesen DIR: foto_diff_<foto>.json aus DIR statt neu rechnen (Probe/Test); --fein-json: teil_fotoform-Bericht lesen.
--aus DIR: Fotosatz/Reihe/Bild dorthin statt audit/ (Probe ohne Objektordner). --trocken: keine Zeile anhaengen.
8. RAUSCHEN STATT FESTER SCHWELLE (Nachtrag 25.11., tools/wiederholstreuung.py; Analyse 1122zd/ze/zf: "steigt/PLATEAU" bei Deltas < 0,01, Hoehensitz
   streute bei GLEICHEM STL bis 0,05): (a) Laeufe mit gleichem STL-Hash sind EIN Stand - die Reihe fasst sie zusammen (der neueste zaehlt), ein Gewinn
   zwischen ihnen ist Rauschen, nie "kein Fortschritt". (b) Schwelle je Schritt = max(--schwelle, k x Streuung), Streuung = max(Wiederholstreuung des
   Masses aus Paaren gleichen Stands, Bootstrap-Standardfehler des gepaarten Gewinns), k = t-Quantil (5 %, zweiseitig). (c) Je Seite und Mass
   'vergleich' gegen den letzten Lauf mit ANDEREM Stand: besser / GLEICH (im Rauschen) / schlechter / nicht messbar, mit abstand_streuung.
   HAUPTMASS je Bauteil (bauteile_fotos): feines F1 (teil_fotoform f1_f) je Bauteil an ALLEN Fotos des festen Satzes, die das Teil fein belastbar
   zeigen (wirksame Aufloesung <= 5 cm, >= FEIN_MIN_PX Feinkanten) - nicht nur an den 1-2 eingefrorenen Kameras; < 3 gemeinsame Fotos -> "nicht messbar".
   Zeile konvergenz_zeile "KONVERGENZ: x besser, y gleich (Rauschen), z schlechter von N messbaren Bauteilen; M nicht messbar" (gesamtkette Ergebniszeile).
   GROBES F1 NUR, WENN ES GEGEN SEINE NULLKONTROLLE TRAEGT (--grob auto|an|aus, Standard auto): Nullkontrolle = konvergenz_wolke (Modell-Kantenkarte
   1,3/2,1 m verschoben, m0 je Foto); Seite signifikant, wenn mean(m - m0) > k x Standardfehler UND Median-Guete >= guete_min von konvergenz_wolke.
   Trug im letzten gemessenen Lauf KEINE Seite, misst auto weder foto_diff_batch noch konvergenz_wolke (~10 min) - Nachpruefung jeder GROB_NACHPRUEFEN-te
   Lauf; Seiten ohne Signifikanz haben status_grob "nicht trennbar (Zufallsniveau)". Ergebnis grob_zeile (gesamtkette Ergebniszeile).
Exit 0 = Zeile geschrieben, 1 = Aufruf falsch, 3 = keine Seite mit Beleg (Bericht, kein Kettenfehler),
4 = KONVERGENZ NICHT GEMESSEN (eine Gruppe grob oder fein NUR aus Messfehlern: OOM/Absturz/keine Ausgabe; Zeile trotzdem geschrieben, Stufe nicht in Ordnung).
Jeder None-Wert hat einen Grund: fotos_grund / bauteile_fein_grund je Seite (Praefix MESSFEHLER oder DATENDECKE); messfehler/gemessen/modus_grob je Zeile.
--modus-grob punkt|raster (fest im Fotosatz messart_grob, Wechsel = Bruch), --stl P misst ein anderes STL im selben Rahmen (Rueckrechnung), --threads N.
Wiederholung derselben Lauf-ID ersetzt deren Zeile (Kette wiederholt die Stufe nach Speichermangel).
Verwandt/Vorlaeufer: tools/konvergenz_bericht.py (Kreis, 10.11.), tools/konvergenz_wolke.py, tools/formsitz.py, tools/hoehensitz.py.
Umgebung: cv2/numpy (Kettenmodus ruft foto_diff_batch/teil_fotoform mit venv-seg auf): /media/oem/scan/venv-seg/bin/python -I tools/konvergenz.py ...
"""
import os as _os
if __name__ == "__main__": _os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # 04.12.2026 (Thread-Ueberbuchung, wie 03.12. LZ1/KET37): OpenBLAS startet sonst 28 spinnende Faeden je Prozess; Kinder erben. Vor numpy setzen.
import sys, os, json, glob, math, time, hashlib, subprocess, argparse
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HIER)
sys.path.insert(0, HIER)
PY_SEG = "/media/oem/scan/venv-seg/bin/python"
ACHSEN = {"+x": (1.0, 0.0), "-x": (-1.0, 0.0), "+y": (0.0, 1.0), "-y": (0.0, -1.0)}
COS_MIN = math.cos(math.radians(40)); ABD_MIN = 0.5; K_STD = 5; SCHWELLE = 0.02
FEIN_TOL_M = 0.03; FEIN_ZIEL_M = 0.05; FEIN_MIN_PX = 150
PLATEAU = "PLATEAU (Methode erschoepft)"; STEIGT = "steigt"; FAELLT = "faellt (Rueckschritt)"; KURZ = "Reihe zu kurz"
KEIN = "kein Beleg (Datendecke -> Fotoauftrag)"
# 24.11.2026 (Kette 1122zb): alle Seiten 'kein Beleg (Datendecke -> Fotoauftrag)', Ursache waren Werkzeugfehler (foto_diff_batch 20/20 CUDA-OOM am eigenen
# 1500-MiB-Deckel, teil_fotoform FileNotFoundError durch Pfad statt Objektname) - kein Datenbefund. Scheitert die MESSUNG, heisst der Status so:
MESSFEHLER = "Messfehler (Werkzeug, kein Datenbefund) -> Werkzeug beheben, kein Fotoauftrag"
# Nachtrag 24.11. (Agent konvergenz-f1): jeder None-Wert traegt einen GRUND (fotos_grund / bauteile_fein_grund je Seite, Praefix MF = Werkzeug, DD = Foto/Kamera);
# eine Gruppe grob oder fein NUR aus Messfehlern -> Exit 4 "KONVERGENZ NICHT GEMESSEN" (Kette: Stufe nicht in Ordnung, nicht still rc 3).
MF = "MESSFEHLER"; DD = "DATENDECKE"; MODUS_GROB_STD = "raster"
# 25.11.2026 (tools/wiederholstreuung.py): Masse mit Vergleich gegen den Vorlauf; grobes F1 uebersprungen, wenn es gegen seine Nullkontrolle nicht traegt
FELDER_VERGLEICH = ("f1", "f1_fein", "formsitz", "hoehensitz")
GROB_AUS = "uebersprungen (grobes F1 nicht ueber seiner Nullkontrolle)"; UEBERSPRUNGEN = "UEBERSPRUNGEN"
FEIN_NICHT = "nicht messbar (< 3 Bauteile mit feinem Wert)"
GROB_NACHPRUEFEN = 5     # auto: spaetestens jeder 5. Lauf misst das grobe F1 wieder (ein besseres Modell koennte ueber Zufall kommen)


def messfehler_grob(quelle):
    """Fotos, deren grobe Messung (foto_diff_batch, <quelle>/batch_ergebnis.json) mit Fehler endete -> {nr: fehlertext}."""
    try: E = json.load(open(os.path.join(quelle, "batch_ergebnis.json"))).get("ergebnisse") or {}
    except (OSError, ValueError): return {}
    return {k.split("|", 1)[-1]: v["fehler"] for k, v in E.items() if isinstance(v, dict) and v.get("fehler")}


def status_messfehler(status, fotos, fehl_grob, fein_fehlgeschlagen, rund=False):
    """KEIN -> MESSFEHLER, wenn kein Wert entstand, WEIL die Messung scheiterte: grob alle Fotos der Seite mit Werkzeugfehler (rund: feine Messung gescheitert)."""
    if status != KEIN: return status
    if rund: return MESSFEHLER if fein_fehlgeschlagen else status
    return MESSFEHLER if fotos and all(nr in fehl_grob for nr in fotos) else status


# ---------------------------------------------------------------- Geometrie
def rodrigues(rv):
    rv = np.asarray(rv, float); th = np.linalg.norm(rv)
    if th < 1e-12: return np.eye(3)
    k = rv / th; Kx = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * Kx + (1 - math.cos(th)) * Kx @ Kx


def kamera(K):
    """K-Datei-Inhalt -> dict(R, t, C, d (Blickrichtung Welt), f, cx, cy, W, H, rms)."""
    k = K.get("kamera") or K; R = rodrigues(k["rvec"]); t = np.asarray(k["t"], float)
    W, H = (k.get("bild") or [2 * k.get("cx", 1000), 2 * k.get("cy", 750)])[:2]
    return dict(R=R, t=t, C=-R.T @ t, d=R.T @ np.array([0, 0, 1.0]), f=float(k["f_px"]), cx=float(k.get("cx", W / 2)), cy=float(k.get("cy", H / 2)),
                W=float(W), H=float(H), rms=float(k.get("rms_px") or 1.0), guete=((k.get("sfm_guete") or {}).get("klasse")))


def projizieren(cam, X):
    Xc = X @ cam["R"].T + cam["t"]; z = Xc[:, 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        u = cam["f"] * Xc[:, 0] / z + cam["cx"]; v = cam["f"] * Xc[:, 1] / z + cam["cy"]
    return u, v, z


def waende(obj, huelle=None):
    """Vier Waende {achse: dict(name, n, mitte, gitter)}; Rechteck aus rahmen_wand (sonst huelle = (x0, x1, y0, y1, z1)), Namen aus seiten_konvention."""
    rw = obj.get("rahmen_wand") or {}; sk = obj.get("seiten_konvention") or {}
    if all(k in rw for k in ("u0", "u1", "v0", "v1")): x0, x1, y0, y1 = (float(rw[k]) for k in ("u0", "u1", "v0", "v1")); z1 = float(obj.get("hoehe_m") or 20.0)
    elif huelle is not None: x0, x1, y0, y1, z1 = huelle
    else: raise ValueError("weder rahmen_wand noch STL-Huelle - Seiten nicht bestimmbar")
    if obj.get("hoehe_m"): z1 = float(obj["hoehe_m"])
    s = np.linspace(0.05, 0.95, 9); out = {}
    for ax, (nx, ny) in ACHSEN.items():
        if nx: xw = x1 if nx > 0 else x0; P = [[xw, y0 + a * (y1 - y0), b * z1] for a in s for b in s]
        else: yw = y1 if ny > 0 else y0; P = [[x0 + a * (x1 - x0), yw, b * z1] for a in s for b in s]
        P = np.array(P); out[ax] = dict(name=str(sk.get(ax, ax)).split()[0], n=np.array([nx, ny, 0.0]), mitte=P.mean(0), gitter=P)
    return out


def wand_guete(cam, w):
    """(g, cos, abdeckung, groesse) der Kamera fuer Wand w; g = 0, wenn die Kamera nicht vor der Wand steht oder zu schraeg/zu wenig sieht."""
    vor = float((cam["C"] - w["mitte"]) @ w["n"]); cosb = float(-cam["d"] @ w["n"])
    if vor <= 0.5 or cosb < COS_MIN: return 0.0, cosb, 0.0, 0.0
    u, v, z = projizieren(cam, w["gitter"]); im = (z > 0.5) & (u >= 0) & (u < cam["W"]) & (v >= 0) & (v < cam["H"]); abd = float(im.mean())
    if abd < ABD_MIN: return 0.0, cosb, abd, 0.0
    pu, pv = u[im], v[im]; flaeche = (pu.max() - pu.min()) * (pv.max() - pv.min()) / (cam["W"] * cam["H"])
    gr = float(min(1.0, flaeche / 0.3)); return cosb * abd * gr, cosb, abd, gr


def seite_von(cam, W_):
    best = (None, 0.0, 0, 0, 0)
    for ax, w in W_.items():
        g = wand_guete(cam, w)
        if g[0] > best[1]: best = (ax,) + g
    return best


# ---------------------------------------------------------------- Kandidaten / Fotosatz
def foto_pfad(fotos_dir, nr):
    p = glob.glob(os.path.join(fotos_dir, glob.escape(nr) + ".*")) or glob.glob(os.path.join(fotos_dir, glob.escape(nr) + "_*"))
    return p[0] if p else None


def schaerfe(pfad):
    try:
        import cv2
        im = cv2.imread(pfad, cv2.IMREAD_GRAYSCALE)
        if im is None: return None
        s = 1200.0 / max(im.shape); im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else im
        h, w = im.shape; im = im[h // 6:5 * h // 6, w // 6:5 * w // 6]
        return float(cv2.Laplacian(im, cv2.CV_64F).var())
    except Exception: return None


def kandidaten(od, obj, W_, fotos_dir):
    """Alle brauchbaren Kameras {foto: dict(achse, g, cos, abd, gr, C, d, rms, f)} (Seite = beste Wand)."""
    mp = os.path.join(od, "messprotokoll"); out = {}
    try: import kamera_rahmen as KR
    except Exception: KR = None
    for kp in sorted(glob.glob(os.path.join(mp, "K-*.json"))):
        nr = os.path.basename(kp)[2:-5]
        try:
            K = json.load(open(kp)); k = K.get("kamera") or {}
            if KR is not None and not KR.kamera_ok(kp, k, mp): continue
            cam = kamera(K)
        except Exception: continue
        if cam["guete"] == "schlecht" or not foto_pfad(fotos_dir, nr): continue
        ax, g, cosb, abd, gr = seite_von(cam, W_)
        if ax is None: continue
        out[nr] = dict(achse=ax, g=round(g, 4), cos=round(cosb, 3), abd=round(abd, 3), gr=round(gr, 3), C=cam["C"].round(2).tolist(),
                       d=cam["d"].round(4).tolist(), rms=cam["rms"], f=cam["f"])
    return out


def _zu_nah(a, b):
    return np.linalg.norm(np.subtract(a["C"], b["C"])) < 3.0 and float(np.dot(a["d"], b["d"])) > math.cos(math.radians(15))


def seite_waehlen(kand, ax, k, fotos_dir, ausser=(), schaerfe_fn=schaerfe):
    """Beste k Fotos einer Seite (Wertung g x Schaerfe, Vielfalt). ausser = schon gewaehlte (nicht nochmal, aber Vielfalt gegen sie)."""
    c = sorted(((nr, e) for nr, e in kand.items() if e["achse"] == ax and nr not in ausser), key=lambda q: -q[1]["g"])[:4 * k + 4]
    sv = {nr: schaerfe_fn(foto_pfad(fotos_dir, nr) or "") for nr, _ in c}; smax = max([v for v in sv.values() if v] or [1.0])
    c = sorted(c, key=lambda q: -(q[1]["g"] * min(1.0, max(0.2, (sv[q[0]] or 0.2 * smax) / smax))))
    gew = [dict(foto=nr2, **kand[nr2]) for nr2 in ausser if nr2 in kand]; out = []
    for nr, e in c:
        if len(out) >= k: break
        if any(_zu_nah(e, q) for q in gew + out): continue
        out.append(dict(foto=nr, **e, schaerfe=round(sv[nr] / smax, 3) if sv[nr] else None))
    return out


def fotosatz_anlegen(kand, W_, k, fotos_dir, lauf, schaerfe_fn=schaerfe):
    S = dict(version=1, angelegt=dict(lauf=lauf, zeit=time.strftime("%Y-%m-%d %H:%M:%S")), k=k,
             k_grund="Median aus 5 haelt 2 falsche Kameras aus; Foto-Tor-Nachweis 17.11.: erst ~10-20 Fotos trennen sicher (4 Seiten x 5)",
             regel="danach NICHT aendern; nur verschwundene/unbrauchbare Fotos ersetzen (Bruch der Reihe)", seiten={}, ersetzungen=[])
    for ax, w in W_.items():
        fo = seite_waehlen(kand, ax, k, fotos_dir, schaerfe_fn=schaerfe_fn)
        S["seiten"][ax] = dict(name=w["name"], fotos=[f["foto"] for f in fo], wahl=[{q: f[q] for q in ("foto", "g", "cos", "abd", "gr", "schaerfe")} for f in fo],
                               serie_ab=lauf, kandidaten=sum(1 for e in kand.values() if e["achse"] == ax))
    return S


def fotosatz_pflegen(S, kand, fotos_dir, lauf, schaerfe_fn=schaerfe):
    """Fehlende/unbrauchbare Fotos ersetzen -> {achse: [ersetzungen]} (leer = Satz unveraendert)."""
    bruch = {}
    for ax, s in S["seiten"].items():
        weg = [nr for nr in s["fotos"] if nr not in kand or kand[nr]["achse"] != ax]
        if not weg: continue
        bleib = [nr for nr in s["fotos"] if nr not in weg]
        neu = seite_waehlen(kand, ax, len(weg), fotos_dir, ausser=tuple(bleib), schaerfe_fn=schaerfe_fn)
        s["fotos"] = bleib + [f["foto"] for f in neu]; s["serie_ab"] = lauf
        e = dict(lauf=lauf, seite=s["name"], weg=[dict(foto=nr, grund="K-Datei/Bild fehlt oder unbrauchbar" if nr not in kand else f"jetzt Seite {kand[nr]['achse']}") for nr in weg],
                 neu=[f["foto"] for f in neu]); S["ersetzungen"].append(e); bruch[ax] = e
    return bruch


# ---------------------------------------------------------------- Feine Bauteile
def bauteile_einfrieren(nd, rahmen, kams_K, W_):
    """neben_details.json + Fassadenrahmen -> {name: dict(gruppe, geo, kameras=[dict(foto, aufloesung_m, belastbar)])}."""
    out = {}
    for b in nd.get("bauteile") or []:
        nm = b.get("name")
        if not nm: continue
        if b.get("art") == "rund":
            geo = dict(art="rund", achse=b["achse"], r=b["r"], z0=b["z"][0], z1=b["z"][1]); gruppe = "rund"
        else:
            fr = rahmen.get(b.get("fassade"))
            if not fr: continue
            geo = dict(art="fassade", fassade=b["fassade"], o=fr["o"], d=fr["d"], n=fr["n"], u0=b["u"][0], u1=b["u"][1], z0=b["z"][0], z1=b["z"][1],
                       w0=b.get("w", [-0.3, 0.3])[0], w1=b.get("w", [-0.3, 0.3])[1])
            n = np.asarray(fr["n"], float); i = int(np.argmax(np.abs(n[:2]))); gruppe = ("+" if n[i] > 0 else "-") + "xy"[i]
        ks = []
        for a in b.get("ansichten") or []:
            if not a or not a.get("foto") or a["foto"] in [q["foto"] for q in ks]: continue
            cam = kams_K.get(a["foto"])
            if cam is None: continue
            mpx = float(a.get("abstand_m") or 0) / cam["f"]; aufl = max(FEIN_TOL_M, 2.0 * cam["rms"] * mpx)
            ks.append(dict(foto=a["foto"], modus=a.get("modus"), m_je_px=round(mpx, 4), aufloesung_m=round(aufl, 3), belastbar=aufl <= FEIN_ZIEL_M))
            if len(ks) >= 2: break
        out[nm] = dict(gruppe=gruppe, seite=W_[gruppe]["name"] if gruppe in W_ else gruppe, geo=geo, kameras=ks)
    return out


def bauteil_kasten(geo, rand=0.5):
    if geo["art"] == "rund":
        a, r = geo["achse"], geo["r"] + rand; return [a[0] - r, a[1] - r, geo["z0"] - rand], [a[0] + r, a[1] + r, geo["z1"] + rand]
    o, d, n = (np.asarray(geo[k], float) for k in ("o", "d", "n"))
    P = np.array([list(o + u * d + w * n) for u in (geo["u0"], geo["u1"]) for w in (geo["w0"], geo["w1"])])
    return [P[:, 0].min() - rand, P[:, 1].min() - rand, geo["z0"] - rand], [P[:, 0].max() + rand, P[:, 1].max() + rand, geo["z1"] + rand]


def zerteilen(T, kmin, kmax, kante=0.1, stufen=12, aussen_behalten=False):
    """Dreiecke (n,3,3), die den Kasten [kmin, kmax] (Achsenbox) beruehren, durch Kantenmitten-Viertelung bis Kante <= `kante` zerteilen; Stuecke ausserhalb
    fallen weg. Zweck (24.11.2026, Rueckrechnung 1120/Handmodell): neben_details.auswahl nimmt nur Dreiecke mit ALLEN Ecken im Kasten (Guard gegen Faecher) -
    grob triangulierte Modelle (ebene Wand aus wenigen grossen Dreiecken) ergaben dann ein LEERES Bauteil (Uhr Sued, Tor Sued, Fenster West: 0 Dreiecke)
    und kein feines F1, obwohl das Modell dort eine glatte Wand hat (= fehlendes Relief, das das F1 bestrafen soll). Rechnung je Ebene unveraendert.
    aussen_behalten=True (03.12.2026, Befund Null-Bezug Martinstor/Kaufhaus: Gesamt-STL-Umbau in tests/schleife_einpflanzen.py verlor 279 m2 = 9,6 % bzw.
    117 m2 = 2,4 % der Modellflaeche, weil die Stuecke grosser Wand-/Dachdreiecke AUSSERHALB des Kastens hier wegfielen -> Loecher, Turm hinter dem Dach
    sichtbar, Kontrollzonen 'kante fehlt' 2 -> 10 von 18): Stuecke ausserhalb des Kastens bleiben (unzerteilt) erhalten - Ergebnis = luecklose Zerlegung von T.
    Standard False = bisheriges Verhalten (Teile ausschneiden braucht nur den Kasteninhalt)."""
    kmin, kmax = np.asarray(kmin, float), np.asarray(kmax, float)
    def drin(X): return (X.min(1) <= kmax).all(1) & (X.max(1) >= kmin).all(1)
    d0 = drin(T); X = T[d0]; fertig = [T[~d0]] if aussen_behalten else []
    for _ in range(stufen):
        if not len(X): break
        L = np.linalg.norm(X - np.roll(X, 1, axis=1), axis=2).max(1); fertig.append(X[L <= kante]); X = X[L > kante]
        if not len(X): break
        a, b, c = X[:, 0], X[:, 1], X[:, 2]; ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        X = np.concatenate([np.stack(q, 1) for q in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))]); d = drin(X)
        if aussen_behalten: fertig.append(X[~d])
        X = X[d]
    fertig.append(X)
    return np.concatenate(fertig) if fertig else T[:0]


def teile_schreiben(stl, obj, bt, td):
    """Bauteil-STLs (STL-Einheit) aus dem End-STL ausschneiden (neben_details.auswahl auf der eingefrorenen Geometrie); grosse Dreiecke, die den
    Bauteilkasten nur durchqueren (Mitte/Ecken ausserhalb), werden vorher zerteilt (zerteilen) - sonst ist das Teil grober Modelle leer."""
    import neben_details as ND
    fk = float(obj.get("stl_massstab", 87)) / 1000.0 if obj.get("stl_einheit_mm", True) else 1.0
    T = ND.stl_laden(stl, fk); n = 0
    lo_, hi_ = T.min(1), T.max(1); kante_ = np.linalg.norm(T - np.roll(T, 1, axis=1), axis=2).max(1)
    for nm, e in bt.items():
        g = dict(e["geo"]); g.setdefault("name", nm)
        sel = ND.auswahl(T, g)
        kmin, kmax = bauteil_kasten(g, rand=0.3)
        gross = ~sel & (kante_ > 0.1) & (lo_ <= kmax).all(1) & (hi_ >= kmin).all(1)
        Tz = zerteilen(T[gross], kmin, kmax, kante=0.25) if gross.any() else T[:0]
        Tt = np.concatenate([T[sel], Tz[ND.auswahl(Tz, g)]]) if len(Tz) else T[sel]
        if not len(Tt): continue                                   # teil_fotoform verwirft selbst zu kleine Teile (min_px)
        V = (Tt / fk).astype("<f4"); A = np.zeros(len(V), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])); A["v"] = V
        with open(os.path.join(td, nm + ".stl"), "wb") as fh: fh.write(b"\0" * 80 + np.uint32(len(V)).tobytes() + A.tobytes())
        n += 1
    return n


# ---------------------------------------------------------------- Messgroessen
def f1(p, r):
    return 2 * p * r / (p + r) if p + r > 0 else 0.0


def f1_foto(d):
    """foto_diff-JSON -> F1 oder None (nicht beurteilbar)."""
    if not d or d.get("beurteilbar") is False: return None
    try: return f1(1.0 - float(d["anteil_modellkanten_ohne_foto"]), 1.0 - float(d["anteil_fotokanten_ohne_modell"]))
    except (KeyError, TypeError, ValueError): return None


def median_oder_none(v):
    v = [x for x in v if x is not None]
    return (float(np.median(v)), len(v), float(np.std(v)) if len(v) > 1 else None) if v else (None, 0, None)


def diff_lesen(d, nr):
    for p in (os.path.join(d, f"foto_diff_{nr}.json"), *glob.glob(os.path.join(d, "*", glob.escape(nr), f"foto_diff_{nr}.json"))):
        if os.path.exists(p):
            try: return json.load(open(p)), p
            except Exception: return None, p
    return None, None


def fein_lesen(tf, bt):
    """teil_fotoform-Bericht -> {bauteil: (f1_fein Median ueber die eingefrorenen belastbaren Kameras | None, n, flecken)}."""
    out = {}
    for nm, e in bt.items():
        je = ((tf or {}).get("teile") or {}).get(nm) or {}; v = []; fl = []
        for k in e["kameras"]:
            q = je.get(k["foto"])
            if not k.get("belastbar") or not isinstance(q, dict) or "f1_f" not in q or min(q.get("mkf_px", 0), q.get("fkf_px", 0)) < FEIN_MIN_PX: continue
            v.append(float(q["f1_f"])); fl += [dict(foto=k["foto"], **{a: f_.get(a) for a in ("px", "xyz", "welt") if a in f_}) for f_ in (q.get("gelb") or [])[:3]]
        m = median_oder_none(v); out[nm] = (m[0], m[1], fl)
    return out


def grund_grob(d, batch_fehler=None, batch_rc=None):
    """Grund, warum ein Foto KEINEN groben F1-Wert hat (None = Wert vorhanden). MESSFEHLER = Werkzeug, DATENDECKE = Foto/Kamera."""
    if batch_fehler: return f"{MF} foto_diff: {str(batch_fehler)[:160]}"
    if d is None: return f"{MF} keine foto_diff-Ausgabe" + (f" (foto_diff_batch {batch_rc})" if batch_rc else "")
    if d.get("beurteilbar") is False: return f"{DD} nicht beurteilbar (Modellkanten {d.get('modellkanten_px')} px; Kamera sieht das Modell nicht oder Foto leer)"
    if f1_foto(d) is None: return f"{MF} foto_diff-JSON ohne anteil_modellkanten_ohne_foto/anteil_fotokanten_ohne_modell"
    return None


def gruende_fein(tf, bt, tf_fehler=None, geschnitten=None):
    """{bauteil: Grund} fuer Bauteile OHNE feinen Wert (dieselben Regeln wie fein_lesen). geschnitten = aus dem STL ausgeschnittene Teile (None = unbekannt)."""
    out = {}
    for nm, e in bt.items():
        bel = [k for k in e["kameras"] if k.get("belastbar")]
        if not e["kameras"]: out[nm] = f"{DD} keine SfM-Kamera beim Einfrieren"; continue
        if not bel:
            out[nm] = f"{DD} keine belastbare Kamera (beste Aufloesung {min(k['aufloesung_m'] for k in e['kameras']) * 100:.0f} cm > {FEIN_ZIEL_M * 100:.0f} cm -> Nahaufnahme)"; continue
        if geschnitten is not None and nm not in geschnitten: out[nm] = "MODELL leer im eingefrorenen Kasten (keine Flaeche +-w um die Fassadenebene: Wand verschoben oder fehlt)"; continue
        if tf_fehler: out[nm] = f"{MF} teil_fotoform: {str(tf_fehler)[:160]}"; continue
        je = ((tf or {}).get("teile") or {}).get(nm)
        if not je: out[nm] = f"{DD} teil_fotoform: Teil in keinem Foto beurteilbar"; continue
        g = []
        for k in bel:
            q = je.get(k["foto"])
            if not isinstance(q, dict): g.append(f"{k['foto']}: kein Ergebnis")
            elif "f1_f" not in q: g.append(f"{k['foto']}: ohne f1_f")
            elif min(q.get("mkf_px", 0), q.get("fkf_px", 0)) < FEIN_MIN_PX: g.append(f"{k['foto']}: Feinkanten {q.get('mkf_px', 0)}/{q.get('fkf_px', 0)} px < {FEIN_MIN_PX}")
            else: g = None; break
        if g: out[nm] = f"{DD} " + "; ".join(g)[:200]
    return out


def ist_messfehler(gruende, schluessel):
    """Alle genannten Eintraege haben einen MESSFEHLER-Grund (und es gibt mindestens einen)."""
    s = list(schluessel)
    return bool(s) and all(str(gruende.get(k) or "").startswith(MF) for k in s)


def _wert(x):
    return x[0] if isinstance(x, (tuple, list)) else x


def gewinn(a, b):
    """Gewinn von Lauf a nach Lauf b. a/b = Wert oder (Wert, {foto|bauteil: F1}). GEPAART: Median der Differenzen auf den gemeinsam belegten
    Fotos/Bauteilen (Lehre 10.11.: Gewinn nur auf gemeinsamen Fotos; die Fotos eines Satzes liegen 0,28..0,78 auseinander - eine fehlende Aufnahme
    verschoebe den Median sonst um Zehntel); ohne Gemeinsame: Differenz der Mediane."""
    da = a[1] if isinstance(a, (tuple, list)) and len(a) > 1 else {}; db = b[1] if isinstance(b, (tuple, list)) and len(b) > 1 else {}
    gem = [k for k in (db or {}) if (da or {}).get(k) is not None and db[k] is not None]
    if gem: return float(np.median([db[k] - da[k] for k in gem]))
    return _wert(b) - _wert(a)


def status_reihe(werte, schwelle, schwelle_fn=None):
    """werte = Eintraege (Wert oder (Wert, Einzelwerte); Wert None = kein Beleg) ab dem letzten Bruch, aeltester zuerst.
    schwelle_fn(a, b) -> Schwelle fuer den Schritt a -> b (25.11.: max(schwelle, k x Streuung), schwelle_rauschen); ohne: feste schwelle."""
    if not werte or _wert(werte[-1]) is None: return KEIN
    v = [x for x in werte if _wert(x) is not None]
    if len(v) < 3: return KURZ
    g1, g2 = gewinn(v[-3], v[-2]), gewinn(v[-2], v[-1])
    s1, s2 = (schwelle_fn(v[-3], v[-2]), schwelle_fn(v[-2], v[-1])) if schwelle_fn else (schwelle, schwelle)
    if g2 < -s2: return FAELLT
    return PLATEAU if g1 < s1 and g2 < s2 else STEIGT


def schwelle_rauschen(basis, wied):
    """Schwelle je Schritt (25.11.2026, tools/wiederholstreuung.py): max(basis, k x Streuung) mit Streuung = max(Wiederholstreuung des Masses, Bootstrap-
    Standardfehler des gepaarten Gewinns dieses Schritts, Aufloesung), k = t-Quantil der benutzten Quelle. Ohne Rauschmass bleibt die basis."""
    import wiederholstreuung as WS
    def fn(a, b):
        d = WS.paar_differenzen(a, b); s, ks = [], []
        if wied: s.append(wied["sigma"]); ks.append(WS.k_faktor(wied["m"]))
        sb = WS.bootstrap_se(d) if len(d) >= WS.N_MIN else None
        if sb is not None: s.append(sb); ks.append(WS.k_faktor(len(d) - 1))
        return max(basis, max(ks) * max(s + [WS.AUFLOESUNG])) if s else basis
    return fn


def auszug_seite(feld):
    """Laufzeile -> {gruppe: (Wert, Einzelwerte)} eines Seitenmasses (fuer wiederholstreuung)."""
    return lambda z: {g: (e.get(feld), e.get(EINZEL.get(feld, "")) or {}) for g, e in (z.get("seiten") or {}).items() if e.get(feld) is not None}


def bauteile_fotos(tf, rms=None):
    """teil_fotoform-Bericht -> {bauteil: {foto: f1_f}} an ALLEN Fotos, die das Teil fein belastbar zeigen (Hauptmass 25.11.): f1_f vorhanden, Feinkanten Modell
    und Foto >= FEIN_MIN_PX, wirksame Aufloesung max(FEIN_TOL_M, 2 x rms x Meter/Pixel) <= FEIN_ZIEL_M (Meter/Pixel = FEIN_TOL_M / tol_px; rms je Foto aus der
    K-Datei, fehlt sie: 1 px)."""
    out = {}
    for nm, je in ((tf or {}).get("teile") or {}).items():
        v = {}
        for f, q in (je or {}).items():
            if f.startswith("_") or not isinstance(q, dict) or q.get("f1_f") is None: continue
            if min(q.get("mkf_px", 0), q.get("fkf_px", 0)) < FEIN_MIN_PX: continue
            tp = q.get("tol_px")
            if tp and max(FEIN_TOL_M, 2.0 * float((rms or {}).get(f) or 1.0) * FEIN_TOL_M / float(tp)) > FEIN_ZIEL_M: continue
            v[f] = round(float(q["f1_f"]), 4)
        if v: out[nm] = v
    return out


_TF_CACHE = {}


def auszug_bauteile(z):
    """Laufzeile -> {bauteil: (Median, {foto: f1_f})}. Zeilen vor dem 25.11. ohne 'bauteile_fotos': aus <quelle>/teil_fotoform.json nachgelesen (rms 1 px)."""
    bf = z.get("bauteile_fotos")
    if bf is None and z.get("quelle"):
        p = os.path.join(z["quelle"], "teil_fotoform.json")
        if p not in _TF_CACHE:
            try: _TF_CACHE[p] = bauteile_fotos(json.load(open(p)))
            except (OSError, ValueError): _TF_CACHE[p] = None
        bf = _TF_CACHE[p]
    return {nm: (float(np.median(list(v.values()))), v) for nm, v in (bf or {}).items() if v}


def grob_nullkontrolle(wolke):
    """konvergenz_wolke-Bericht -> {gruppe: dict(ueber_zufall, se, n, guete, signifikant)}: traegt das grobe F1 (Punktfassung, m) gegen seine Nullkontrolle
    (dieselbe Kantenkarte 1,3/2,1 m verschoben, m0)? signifikant = n >= 3, mean(m - m0) > k(n-1) x Standardfehler und Median-Guete >= guete_min des Berichts."""
    import wiederholstreuung as WS
    gmin = ((wolke or {}).get("schwellen") or {}).get("guete_min"); out = {}
    for g, e in ((wolke or {}).get("seiten") or {}).items():
        q = [(x["m"], x["m0"]) for x in (e.get("fotos") or {}).values() if isinstance(x, dict) and x.get("m") is not None and x.get("m0") is not None]
        if len(q) < WS.N_MIN: out[g] = dict(n=len(q), signifikant=False, grund=f"{len(q)} Fotos < {WS.N_MIN}"); continue
        d = np.array([m - m0 for m, m0 in q]); se = float(d.std(ddof=1) / math.sqrt(len(d))); gu = float(np.median([(m - m0) / max(1e-6, 1 - m0) for m, m0 in q]))
        sig = bool(d.mean() > WS.k_faktor(len(d) - 1) * max(se, WS.AUFLOESUNG) and (gmin is None or gu >= gmin))
        out[g] = dict(ueber_zufall=round(float(d.mean()), 4), se=round(se, 4), n=len(d), guete=round(gu, 4), guete_min=gmin, signifikant=sig)
    return out


def grob_entscheid(zeilen, wahl):
    """--grob auto|an|aus -> (messen: bool, grund). auto: misst, solange kein frueherer Lauf eine Nullkontrolle hat oder der letzte gemessene trug; trug er
    nicht, wird uebersprungen, bis GROB_NACHPRUEFEN - 1 Laeufe ohne Messung vergangen sind."""
    if wahl == "aus": return False, "abgeschaltet (--grob aus)"
    if wahl == "an": return True, "erzwungen (--grob an)"
    idx = [i for i, z in enumerate(zeilen) if z.get("grob_null")]
    if not idx: return True, "keine fruehere Nullkontrolle"
    z = zeilen[idx[-1]]; seit = len(zeilen) - 1 - idx[-1]
    if z.get("grob_signifikant"): return True, f"Lauf {z.get('lauf')}: grob traegt gegen die Nullkontrolle"
    if seit >= GROB_NACHPRUEFEN - 1: return True, f"Nachpruefung (seit {z.get('lauf')} {seit} Laeufe ohne Messung)"
    return False, f"Lauf {z.get('lauf')}: keine Seite ueber der Nullkontrolle (" + ", ".join(f"{g} {q.get('ueber_zufall')}+-{q.get('se')}" for g, q in z["grob_null"].items()) + ")"


def status_seite(sg, sf):
    """grob/fein-Status -> Seitenstatus. PLATEAU nur, wenn grob flach und fein flach (oder fein ohne Beleg)."""
    if sg in (GROB_AUS, TRENNT_NICHT): return sf if sf in (STEIGT, FAELLT, PLATEAU) else TRENNT_NICHT     # grob ohne Aussage -> nur fein urteilt
    if sg == KEIN: return KEIN
    if FAELLT in (sg, sf): return FAELLT
    if STEIGT in (sg, sf): return STEIGT
    if sg == PLATEAU and sf in (PLATEAU, KEIN, FEIN_NICHT): return PLATEAU
    return KURZ


EINZEL = {"f1": "fotos", "f1_fein": "bauteile_fein", "formsitz": "fotos_formsitz", "hoehensitz": "streifen_hoehensitz"}
TRENNT_NICHT = "nicht trennbar (Zufallsniveau)"


def status_mit_formsitz(sform, sf, trennt):
    """Seitenstatus, wenn ein FORMSITZ vorliegt (tools/formsitz.py, Nachtrag 24.11.): er ersetzt das grobe F1 als Formmass, weil das grobe F1 nur 0,00-0,16
    ueber Zufall lag. Trennt der Formsitz auf dieser Seite nicht (Trennschaerfe < TRENN_MIN), gibt es KEIN PLATEAU/steigt-Urteil aus der Form; nur ein
    belegtes feines steigt/faellt bleibt."""
    if not trennt: return sf if sf in (STEIGT, FAELLT) else TRENNT_NICHT
    return status_seite(sform, sf)


def status_mit_hoehe(status, sh):
    """Seitenstatus + HOEHENSITZ-Status (tools/hoehensitz.py, Nachtrag 24.11.): der Formsitz ist hoehenblind, deshalb ergaenzt die Hoehe das Urteil -
    faellt die Hoehe (belegt, trennt), faellt die Seite; steigt sie, ist die Seite nicht im PLATEAU (auch nicht 'nicht trennbar'/'zu kurz').
    Ohne belegten Hoehenstatus (KEIN/KURZ/nicht trennbar/None) bleibt der Seitenstatus."""
    if sh == FAELLT: return FAELLT
    if sh == STEIGT and status in (PLATEAU, TRENNT_NICHT, KURZ, KEIN): return STEIGT
    return status


def reihe(zeilen, gruppe, feld):
    """Eintraege (Wert, Einzelwerte) einer Gruppe ab dem letzten Bruch (einschliesslich). 25.11.2026: aufeinanderfolgende Laeufe mit GLEICHEM STL-Hash sind
    EIN Stand (1122zd/ze: zweimal gemessen, Unterschied = Rauschen) - der neuere (mit Wert) ersetzt den aelteren, sonst hiesse Wiederholung 'kein Gewinn'."""
    v = []; sha_ = None
    for z in zeilen:
        e = (z.get("seiten") or {}).get(gruppe)
        if e is None: continue
        if e.get("bruch"): v = []; sha_ = None
        x = (e.get(feld), e.get(EINZEL.get(feld, "")) or {})
        if v and sha_ and z.get("stl_sha") == sha_:
            if x[0] is not None or v[-1][0] is None: v[-1] = x
        else: v.append(x)
        sha_ = z.get("stl_sha")
    return v


def streuung(zeilen, gruppe, feld="f1"):
    """Groesster |gepaarter Gewinn| zwischen aufeinanderfolgenden Laeufen mit GLEICHEM STL (= gleicher Stand zweimal gemessen; Unterschied nur aus den
    neu geschaetzten Kameras) oder None."""
    d = []
    for a, b in zip(zeilen, zeilen[1:]):
        ea, eb = (a.get("seiten") or {}).get(gruppe) or {}, (b.get("seiten") or {}).get(gruppe) or {}
        if a.get("stl_sha") and a.get("stl_sha") == b.get("stl_sha") and ea.get(feld) is not None and eb.get(feld) is not None and not eb.get("bruch"):
            d.append(abs(gewinn((ea[feld], ea.get(EINZEL[feld]) or {}), (eb[feld], eb.get(EINZEL[feld]) or {}))))
    return max(d) if d else None


def restfehler(diffs, fotos, bt, gruppe, fein, n=5):
    """WO sitzt der Rest: groesste foto_diff-Treffer der Seitenfotos, je Bauteil-Kasten (sonst Zone 'Wand z~') summiert; Bauteile mit groesstem Fein-Defizit."""
    kaesten = {nm: bauteil_kasten(e["geo"]) for nm, e in bt.items()}; summe = {}
    for nr in fotos:
        for t in (diffs.get(nr) or {}).get("treffer") or []:
            x = t.get("xyz")
            if not x: continue
            ort = next((nm for nm, (lo, hi) in kaesten.items() if all(lo[i] <= x[i] <= hi[i] for i in range(3))), None) or f"Zone z~{5 * round(x[2] / 5):.0f} m"
            art = "FEHLT" if str(t.get("art", "")).startswith("FEHLT") else "FALSCH"; k_ = (ort, art)
            summe[k_] = summe.get(k_, 0.0) + float(t.get("laenge_m") or 0)
    grob = [dict(ort=o, art=a, laenge=round(l, 1)) for (o, a), l in sorted(summe.items(), key=lambda q: -q[1])[:n]]
    fd = sorted(((nm, v[0]) for nm, v in fein.items() if bt[nm]["gruppe"] == gruppe and v[0] is not None), key=lambda q: q[1])[:n]
    ohne = [nm for nm, e in bt.items() if e["gruppe"] == gruppe and not any(k.get("belastbar") for k in e["kameras"])]
    return dict(grob=grob, fein=[dict(bauteil=nm, f1_fein=round(v, 3), defizit=round(1 - v, 3)) for nm, v in fd], fein_nicht_belastbar=ohne[:n])


# ---------------------------------------------------------------- Bild
def kurve(zeilen, gruppen, pfad):
    """Kleine Vielfache: je Seite ein Feld, F1 grob (blau) und fein (orange) ueber die Laeufe; Bruch = senkrechte Strichlinie."""
    import cv2
    n = len(gruppen); sp = 2 if n > 1 else 1; zl = (n + sp - 1) // sp; FW, FH, M = 520, 320, 48
    img = np.full((zl * FH + 40, sp * FW, 3), (251, 252, 252), np.uint8)
    farbe = {"f1": (214, 120, 42), "f1_fein": (52, 104, 235), "f1_wolke": (96, 160, 34), "formsitz": (150, 50, 140), "hoehensitz": (40, 40, 40)}   # BGR von #2a78d6 / #eb6834 / #22a060 / #8c3296 / #282828
    cv2.putText(img, "je Seite: blau F1 grob, orange F1 fein, gruen Wolke, violett FORMSITZ, schwarz HOEHENSITZ; Strich = Bruch", (10, 26), 0, 0.5, (40, 40, 40), 1, cv2.LINE_AA)
    for i, (g, name) in enumerate(gruppen):
        x0, y0 = (i % sp) * FW + M, 40 + (i // sp) * FH + 30; w, h = FW - M - 20, FH - 100
        cv2.putText(img, name, (x0, y0 - 10), 0, 0.6, (11, 11, 11), 1, cv2.LINE_AA)
        for yv in (0.0, 0.25, 0.5, 0.75, 1.0):
            yy = int(y0 + h - yv * h); cv2.line(img, (x0, yy), (x0 + w, yy), (225, 225, 225), 1)
            cv2.putText(img, f"{yv:.2f}", (x0 - 40, yy + 4), 0, 0.38, (82, 81, 78), 1, cv2.LINE_AA)
        L = len(zeilen)
        if not L: continue
        xs = [int(x0 + (j + 0.5) * w / L) for j in range(L)]
        for j, z in enumerate(zeilen):
            e = (z.get("seiten") or {}).get(g) or {}
            if e.get("bruch") and j: cv2.line(img, (xs[j] - int(w / L / 2), y0), (xs[j] - int(w / L / 2), y0 + h), (150, 150, 150), 1, cv2.LINE_4)
        for feld, col in farbe.items():
            pts = [(xs[j], int(y0 + h - ((z.get("seiten") or {}).get(g) or {}).get(feld) * h)) if (((z.get("seiten") or {}).get(g) or {}).get(feld) is not None) else None for j, z in enumerate(zeilen)]
            for a, b in zip(pts, pts[1:]):
                if a and b: cv2.line(img, a, b, col, 2, cv2.LINE_AA)
            for p in pts:
                if p: cv2.circle(img, p, 4, col, -1, cv2.LINE_AA)
        if L <= 8:
            for j, z in enumerate(zeilen): cv2.putText(img, str(z.get("lauf", j))[-10:], (xs[j] - 34, y0 + h + 18), 0, 0.35, (82, 81, 78), 1, cv2.LINE_AA)
        st = ((zeilen[-1].get("seiten") or {}).get(g) or {}).get("status", "")
        cv2.putText(img, st[:44], (x0, y0 + h + 40), 0, 0.45, (11, 11, 11), 1, cv2.LINE_AA)
        ez = (zeilen[-1].get("seiten") or {}).get(g) or {}
        if ez.get("status_wolke"): cv2.putText(img, f"Wolke: {ez['status_wolke']} (verlust {ez.get('verlust')})"[:56], (x0, y0 + h + 58), 0, 0.42, (34, 110, 30), 1, cv2.LINE_AA)
    cv2.imwrite(pfad, img)


# ---------------------------------------------------------------- Ablauf
def git_hash():
    try: return subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=10).stdout.strip() or None
    except Exception: return None


def sha(p):
    try: return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
    except Exception: return None


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--lauf", required=True); ap.add_argument("--daten")
    ap.add_argument("--lesen", help="foto_diff_<foto>.json hier lesen statt rechnen"); ap.add_argument("--fein-json", help="teil_fotoform-Bericht lesen statt rechnen")
    ap.add_argument("--aus"); ap.add_argument("--k", type=int, default=K_STD); ap.add_argument("--schwelle", type=float, default=SCHWELLE)
    ap.add_argument("--trocken", action="store_true"); ap.add_argument("--ohne-fein", action="store_true")
    ap.add_argument("--ohne-wolke", action="store_true"); ap.add_argument("--wolke", help="dichte Wolke (npy, Kamerarahmen) statt der Standardwolke")
    ap.add_argument("--ohne-formsitz", action="store_true"); ap.add_argument("--ohne-hoehe", action="store_true")
    ap.add_argument("--modus-grob", choices=["punkt", "raster"], help="Messart grobes F1 (Standard: aus dem Fotosatz, sonst raster); Wechsel = BRUCH der Reihe")
    ap.add_argument("--threads", type=int, help="Faeden foto_diff_batch (Standard raster 2, punkt 3)")
    ap.add_argument("--stl", help="anderes STL im selben Rahmen messen (Rueckrechnung/Vergleich, z. B. Handmodell); Standard objekt.json stl")
    ap.add_argument("--grob", choices=["auto", "an", "aus"], default="auto", help="grobes F1 + Wolkenvergleich: auto = nur, wenn es gegen seine Nullkontrolle traegt")
    a = ap.parse_args(argv)
    import wiederholstreuung as WS
    obj = json.load(open(a.objekt)); od = os.path.dirname(os.path.abspath(a.objekt))
    root = os.path.dirname(os.path.dirname(od)); fotos_dir = os.path.join(root, obj.get("fotos_dir", ""))
    audit = os.path.join(root, obj.get("audit") or os.path.relpath(os.path.join(od, "audit"), root)); aus = a.aus or audit; os.makedirs(aus, exist_ok=True)
    stl = os.path.abspath(a.stl) if a.stl else os.path.join(root, obj.get("stl") or "-")
    huelle = None
    if not obj.get("rahmen_wand") and os.path.exists(stl):
        import neben_details as ND
        fk = float(obj.get("stl_massstab", 87)) / 1000.0 if obj.get("stl_einheit_mm", True) else 1.0; T = ND.stl_laden(stl, fk).reshape(-1, 3)
        huelle = (T[:, 0].min(), T[:, 0].max(), T[:, 1].min(), T[:, 1].max(), T[:, 2].max() - T[:, 2].min())
    W_ = waende(obj, huelle)
    if not obj.get("seiten_konvention"): print("HINWEIS: objekt.json ohne seiten_konvention - Seiten heissen nach Achsen (+x/-x/+y/-y)")
    kand = kandidaten(od, obj, W_, fotos_dir)
    sp = os.path.join(aus, "konvergenz_fotosatz.json"); bruch = {}
    if os.path.exists(sp):
        S = json.load(open(sp)); bruch = fotosatz_pflegen(S, kand, fotos_dir, a.lauf)
        for e in bruch.values(): print(f"FOTOSATZ ERSETZT ({e['seite']}): {e['weg']} -> {e['neu']} - BRUCH der Reihe ab {a.lauf}")
    else:
        S = fotosatz_anlegen(kand, W_, a.k, fotos_dir, a.lauf); bruch = {ax: dict(neu=True) for ax in S["seiten"]}
        print(f"FOTOSATZ ANGELEGT (fest ab jetzt): " + "; ".join(f"{s['name']} {len(s['fotos'])}" for s in S["seiten"].values()))
    # Reihe lesen; fruehere Zeilen DIESER Lauf-ID (Kette wiederholt die Stufe nach Speichermangel) zaehlen nicht doppelt, die neue ersetzt sie
    jp = os.path.join(aus, "konvergenz.jsonl"); zeilen = []
    if os.path.exists(jp):
        for ln in open(jp):
            try: zeilen.append(json.loads(ln))
            except Exception: pass
    zeilen = [z for z in zeilen if z.get("lauf") != a.lauf]
    # Messart grob fest im Fotosatz (punkt = CPU-Punktrender, raster = GPU); Wechsel = BRUCH aller Seiten (Werte nicht vergleichbar: 093 Nord raster 0,177/0,624, punkt 0,170/0,568)
    modus = a.modus_grob or S.get("messart_grob") or MODUS_GROB_STD
    alt_modus = S.get("messart_grob") or next((z.get("modus_grob") or "raster" for z in reversed(zeilen) if any(e.get("f1") is not None for e in (z.get("seiten") or {}).values())), None)
    if alt_modus and alt_modus != modus:
        print(f"MESSART GROB {alt_modus} -> {modus}: BRUCH aller Seiten ab {a.lauf}")
        for ax in S["seiten"]: bruch.setdefault(ax, dict(messart=modus))
    S["messart_grob"] = modus
    # feine Bauteile einfrieren (erst, wenn neben_details vorliegt)
    ndp = os.path.join(audit, "neben_details.json")
    if "bauteile" not in S and os.path.exists(ndp) and not a.ohne_fein:
        try:
            import neben_details as ND
            kams_K = {}
            for kp in glob.glob(os.path.join(od, "messprotokoll", "K-*.json")):
                try: kams_K[os.path.basename(kp)[2:-5]] = kamera(json.load(open(kp)))
                except Exception: pass
            S["bauteile"] = bauteile_einfrieren(json.load(open(ndp)), ND.fassaden_rahmen(audit, a.daten), kams_K, W_); S["bauteile_ab"] = a.lauf
            for g in set(e["gruppe"] for e in S["bauteile"].values()): bruch.setdefault(g, dict(neu=True))
            print(f"BAUTEILE EINGEFROREN: {len(S['bauteile'])}, davon fein belastbar {sum(1 for e in S['bauteile'].values() if any(k['belastbar'] for k in e['kameras']))}")
        except Exception as ex: print(f"HINWEIS: Bauteile nicht eingefroren ({type(ex).__name__}: {str(ex)[:160]}) - nur grobes F1")
    bt = S.get("bauteile") or {}
    json.dump(S, open(sp + ".tmp", "w"), indent=1, ensure_ascii=False); os.replace(sp + ".tmp", sp)
    satz = sorted({nr for s in S["seiten"].values() for nr in s["fotos"]})
    # --- grob messen / lesen (25.11.: nur, wenn es gegen seine Nullkontrolle traegt - grob_entscheid)
    batch_rc = None; grob_an, grob_grund_ = grob_entscheid(zeilen, a.grob) if not a.lesen else (True, "gelesen (--lesen)")
    if not grob_an: print(f"GROBES F1 UEBERSPRUNGEN: {grob_grund_} (--grob an erzwingt)")
    if not grob_an: quelle = os.path.join(a.daten or aus, "konvergenz", a.lauf); os.makedirs(quelle, exist_ok=True)
    elif a.lesen: quelle = a.lesen
    else:
        quelle = os.path.join(a.daten or aus, "konvergenz", a.lauf); os.makedirs(quelle, exist_ok=True)
        if not os.path.exists(stl): batch_rc = f"STL fehlt: {stl}"
        elif satz:
            for p_ in glob.glob(os.path.join(quelle, "m", "*", "foto_diff_*.json")) + [os.path.join(quelle, "batch_ergebnis.json")]:   # Wiederholung: nichts Altes lesen
                try: os.remove(p_)
                except OSError: pass
            r = subprocess.run([PY_SEG, "-W", "ignore", "-I", os.path.join(HIER, "foto_diff_batch.py"), a.objekt, "--aus", quelle, "--stl", f"m={stl}",
                                "--fotos", ",".join(satz), "--modus", modus, "--threads", str(a.threads or (3 if modus == "punkt" else 2))], cwd=root, capture_output=True, text=True,
                               env=dict(os.environ, CUDA_VISIBLE_DEVICES="") if modus == "punkt" else dict(os.environ))
            if r.returncode: batch_rc = r.returncode; print(f"HINWEIS: foto_diff_batch rc {r.returncode}: {(r.stderr or r.stdout)[-300:]}")
    fehl_grob = messfehler_grob(quelle) if grob_an else {}
    if fehl_grob: print(f"FEHLER: grobe Messung (foto_diff_batch) {len(fehl_grob)} von {len(satz)} Fotos ohne Ergebnis, z. B. {next(iter(fehl_grob))}: {next(iter(fehl_grob.values()))[:100]} - Werkzeugfehler, kein Datenbefund")
    diffs, alt, grob_grund = {}, [], ({} if grob_an else {nr: f"{UEBERSPRUNGEN} {grob_grund_}" for nr in satz})
    for nr in (satz if grob_an else []):
        d, p = diff_lesen(quelle, nr)
        gg = grund_grob(d, fehl_grob.get(nr), batch_rc)
        if gg: grob_grund[nr] = gg
        if d is None: continue
        diffs[nr] = d; kp = os.path.join(od, "messprotokoll", f"K-{nr}.json")
        if p and os.path.exists(kp) and os.path.getmtime(kp) > os.path.getmtime(p) + 1: alt.append(nr)
    if alt: print(f"HINWEIS: {len(alt)} foto_diff aelter als ihre K-Datei (Kamera seither neu): {alt[:6]} - Werte gehoeren zu einem frueheren Stand")
    # --- fein messen / lesen
    tf = None; fein_fehl = False; tf_fehler = None; geschnitten = None
    if bt and a.fein_json and os.path.exists(a.fein_json): tf = json.load(open(a.fein_json))
    elif bt and a.fein_json: tf_fehler = f"--fein-json {a.fein_json} fehlt"
    elif bt and a.lesen: tf_fehler = "nicht gemessen (--lesen ohne --fein-json)"
    elif bt and a.ohne_fein: tf_fehler = "abgeschaltet (--ohne-fein)"
    elif bt and not os.path.exists(stl): tf_fehler = f"STL fehlt: {stl}"
    elif bt:
        from pfade import temp_ordner
        td = temp_ordner("konv_teile_"); nt = teile_schreiben(stl, obj, bt, td); geschnitten = {os.path.basename(p_)[:-4] for p_ in glob.glob(os.path.join(td, "*.stl"))}
        fot = sorted({k["foto"] for e in bt.values() for k in e["kameras"] if k["belastbar"]}); tfp = os.path.join(quelle, "teil_fotoform.json")
        if os.path.exists(tfp): os.remove(tfp)
        if nt and fot:
            # --stl = das gemessene Gesamtmodell als Verdecker (sonst objekt.json stl - bei --stl/Rueckrechnung das falsche Modell)
            r = subprocess.run([PY_SEG, "-W", "ignore", "-I", os.path.join(HIER, "teil_fotoform.py"), a.objekt, "--teile_dir", td, "--fotos", ",".join(fot), "--stl", stl,
                                "--wolke_verdeckung", "aus", "--fein", "an", "--aus", tfp], cwd=root, capture_output=True, text=True,
                               env=dict(os.environ, CUDA_VISIBLE_DEVICES="") if modus == "punkt" else dict(os.environ))
            if r.returncode:
                print(f"FEHLER: teil_fotoform rc {r.returncode} (feine Messung gescheitert - Werkzeugfehler, kein Datenbefund): {(r.stderr or r.stdout)[-300:]}"); fein_fehl = True
                tf_fehler = f"rc {r.returncode}: " + (((r.stderr or r.stdout).strip().splitlines() or ["?"])[-1])[:160]
            if os.path.exists(tfp) and not r.returncode: tf = json.load(open(tfp))
            elif not tf_fehler: tf_fehler = "kein Bericht geschrieben"
    fein = fein_lesen(tf, bt) if bt else {}
    fein_grund = gruende_fein(tf, bt, tf_fehler, geschnitten) if bt else {}
    # --- Wolke gegen Modell (Verlust der Modellierung) messen / lesen
    wolke = None; wj = os.path.join(a.lesen or quelle, "konvergenz_wolke.json")
    if os.path.exists(wj) and not a.lesen: os.remove(wj)       # uebersprungen ODER neu gerechnet: keinen alten Bericht derselben Lauf-ID lesen (30.11. UH1: auch wenn der Unterlauf scheitert)
    if grob_an and not a.ohne_wolke and not a.lesen and satz and os.path.exists(stl):
        try:
            r = subprocess.run([PY_SEG, "-W", "ignore", "-I", os.path.join(HIER, "konvergenz_wolke.py"), a.objekt, "--aus", os.path.join(quelle, "wolke"), "--fotosatz", sp,
                                "--json", wj] + (["--wolke", a.wolke] if a.wolke else []), cwd=root, capture_output=True, text=True, timeout=2400)
            if r.returncode: print(f"HINWEIS: konvergenz_wolke rc {r.returncode}: {(r.stdout + r.stderr)[-300:]}")
        except subprocess.TimeoutExpired: print("HINWEIS: konvergenz_wolke nach 2400 s abgebrochen - kein Wolkenvergleich in diesem Lauf")
    if not a.ohne_wolke and os.path.exists(wj):
        try: wolke = json.load(open(wj))
        except Exception as ex: print(f"HINWEIS: {wj} unlesbar ({ex})")
    # --- Formsitz (Tiefen-IoU Modell gegen dichte Wolke, Nullprobe + Trennschaerfe; tools/formsitz.py, CPU)
    form = None; fj = os.path.join(a.lesen or quelle, "formsitz.json"); hj = os.path.join(a.lesen or quelle, "hoehensitz.json")
    # 30.11.2026 (Befund UH1, Klasse "Zwischenstand nach Existenz"): Bericht derselben Lauf-ID vor dem Neurechnen weg - scheitert der Unterlauf (rc/Timeout),
    # galt sonst still die alte Datei (Wiederholung nach Speichermangel) und speiste den PLATEAU-Status. Ohne Neurechnen (--lesen) bleibt sie.
    for q_ in (fj, hj):
        if not a.lesen and os.path.exists(q_): os.remove(q_)
    if not a.ohne_formsitz and not a.lesen and satz and os.path.exists(stl):
        try:
            r = subprocess.run([PY_SEG, "-W", "ignore", "-I", os.path.join(HIER, "formsitz.py"), a.objekt, "--fotosatz", sp, "--json", fj, "--bild", os.path.join(aus, "formsitz.jpg")]
                               + (["--wolke", a.wolke] if a.wolke else []), cwd=root, capture_output=True, text=True, timeout=1200,
                               env=dict(os.environ) if os.environ.get("RCPARK_FORMSITZ_GPU", "1") != "0" else dict(os.environ, CUDA_VISIBLE_DEVICES=""))   # 04.12.2026: Z-Puffer GPU, bitgleich
            if r.returncode: print(f"HINWEIS: formsitz rc {r.returncode}: {(r.stdout + r.stderr)[-300:]}")
        except subprocess.TimeoutExpired: print("HINWEIS: formsitz nach 1200 s abgebrochen - Status ohne Formsitz (Rueckfall grobes F1, nicht trennscharf)")
    if not a.ohne_formsitz and os.path.exists(fj):
        try: form = json.load(open(fj))
        except Exception as ex: print(f"HINWEIS: {fj} unlesbar ({ex})")
    # --- Hoehensitz (waagerechte Strukturlinien Modell gegen dichte Wolke, Nullprobe in z + Trennschaerfe; tools/hoehensitz.py, CPU)
    hoehe = None; hj = os.path.join(a.lesen or quelle, "hoehensitz.json")
    if not a.ohne_hoehe and not a.lesen and satz and os.path.exists(stl):
        try:
            r = subprocess.run([PY_SEG, "-W", "ignore", "-I", os.path.join(HIER, "hoehensitz.py"), a.objekt, "--fotosatz", sp, "--json", hj, "--bild", os.path.join(aus, "hoehensitz.jpg")]
                               + (["--wolke", a.wolke] if a.wolke else []), cwd=root, capture_output=True, text=True, timeout=900, env=dict(os.environ, CUDA_VISIBLE_DEVICES=""))
            if r.returncode: print(f"HINWEIS: hoehensitz rc {r.returncode}: {(r.stdout + r.stderr)[-300:]}")
        except subprocess.TimeoutExpired: print("HINWEIS: hoehensitz nach 900 s abgebrochen - Status ohne Hoehe (Formsitz ist hoehenblind)")
    if not a.ohne_hoehe and os.path.exists(hj):
        try: hoehe = json.load(open(hj))
        except Exception as ex: print(f"HINWEIS: {hj} unlesbar ({ex})")
    if form is None and not a.ohne_formsitz: print("HINWEIS: kein Formsitz - Status aus grobem F1 (Nullprobe 24.11.: nur 0,00-0,16 ueber Zufall, PLATEAU-Urteil ungeprueft)")
    # --- Zeile
    Z = dict(lauf=a.lauf, zeit=time.strftime("%Y-%m-%d %H:%M:%S"), git=git_hash(), stl_sha=sha(stl), stl=os.path.relpath(stl, root) if stl.startswith(root + os.sep) else stl,
             modus_grob=modus, quelle=quelle, seiten={},
             wolke=(wolke or {}).get("wolke"), wolke_schwellen=(wolke or {}).get("schwellen"))
    gruppen = [(ax, s["name"]) for ax, s in S["seiten"].items()] + ([("rund", "rund")] if any(e["gruppe"] == "rund" for e in bt.values()) else [])
    for g, name in gruppen:
        fo = S["seiten"][g]["fotos"] if g in S["seiten"] else []
        fv = {nr: (round(f1_foto(diffs.get(nr)), 4) if f1_foto(diffs.get(nr)) is not None else None) for nr in fo}
        m, nn, se = median_oder_none(list(fv.values()))
        fb = {nm: v[0] for nm, v in fein.items() if bt[nm]["gruppe"] == g}; mf, nf, _ = median_oder_none(list(fb.values()))
        e = dict(name=name, f1=round(m, 4) if m is not None else None, n=nn, spreizung_fotos=round(se, 4) if se else None, fotos=fv,
                 f1_fein=round(mf, 4) if mf is not None else None, n_fein=nf, bauteile_fein={k: (round(v, 3) if v is not None else None) for k, v in fb.items()},
                 bruch=g in bruch, bruch_grund=None if g not in bruch else ("Reihe neu angelegt" if bruch[g].get("neu") is True else
                                                                            f"Messart grob -> {bruch[g]['messart']}" if bruch[g].get("messart") else
                                                                            f"Foto ersetzt: {[w_['foto'] for w_ in bruch[g].get('weg', [])]} -> {bruch[g].get('neu')}"),
                 fotos_grund={nr: grob_grund.get(nr, f"{MF} ohne Grund") for nr, v in fv.items() if v is None},
                 bauteile_fein_grund={k: fein_grund.get(k, f"{MF} ohne Grund") for k, v in fb.items() if v is None})
        e["nicht_gemessen"] = [t for t, ja in (("grob", g != "rund" and e["f1"] is None and ist_messfehler(e["fotos_grund"], fv)),
                                                ("fein", e["f1_fein"] is None and ist_messfehler(e["bauteile_fein_grund"], fb))) if ja]
        we = ((wolke or {}).get("seiten") or {}).get(g)
        if we:
            e.update(f1_wolke=we.get("f1_wolke"), f1_modell_gleich=we.get("f1_modell_gleich"), verlust=we.get("verlust"), abdeckung_wolke=we.get("abdeckung"),
                     guete_wolke=we.get("guete_wolke"), guete_modell=we.get("guete_modell"), verlust_zufall=we.get("verlust_zufall"),
                     n_wolke=we.get("n"), status_wolke=we.get("status"), fotos_wolke={nr: q.get("w") for nr, q in (we.get("fotos") or {}).items()})
        fe = ((form or {}).get("seiten") or {}).get(g)
        if fe and fe.get("n"):
            e.update(formsitz=fe.get("formsitz"), formsitz_null=fe.get("formsitz_null"), formsitz_guete=fe.get("guete"), formsitz_relativ=fe.get("relativ"),
                     formsitz_trennschaerfe=fe.get("trennschaerfe"), formsitz_decke=fe.get("decke"), formsitz_trennt=bool(fe.get("trennt")), n_formsitz=fe.get("n"),
                     med_dz=fe.get("med_dz"), a10=fe.get("a10"), a25=fe.get("a25"), kontur=fe.get("kontur"), kontur_null=fe.get("kontur_null"),
                     fotos_formsitz=fe.get("fotos") or {})
        he = ((hoehe or {}).get("seiten") or {}).get(g)
        if he and he.get("hoehensitz") is not None:
            e.update(hoehensitz=he.get("hoehensitz"), hoehensitz_null=he.get("hoehensitz_null"), hoehensitz_guete=he.get("guete"),
                     hoehensitz_trennschaerfe=he.get("trennschaerfe"), hoehensitz_trennt=bool(he.get("trennt")), hoehe_a10=he.get("a10"), hoehe_a25=he.get("a25"),
                     hoehe_med_dz=he.get("med_dz"), hoehe_n_linien=he.get("n_wolke"), hoehe_fehler=(he.get("fehler") or [])[:5])
        Z["seiten"][g] = e
    allf = [v for e in Z["seiten"].values() for v in e["fotos"].values()]; allb = [v[0] for v in fein.values()]
    Z["gesamt"] = dict(f1=median_oder_none(allf)[0], n=median_oder_none(allf)[1], f1_fein=median_oder_none(allb)[0], n_fein=median_oder_none(allb)[1])
    # 25.11.2026 grobes F1 gegen seine Nullkontrolle (konvergenz_wolke m0) + Hauptmass feines F1 je Bauteil an allen belastbaren Fotos
    gnull = grob_nullkontrolle(wolke) if (grob_an and wolke) else None
    Z.update(grob=dict(gemessen=grob_an, grund=grob_grund_), grob_null=gnull, grob_signifikant=(any(q.get("signifikant") for q in gnull.values()) if gnull else None))
    if tf:
        rms_ = {}
        for f_ in {f_ for je in (tf.get("teile") or {}).values() for f_ in (je or {})}:
            try: rms_[f_] = kamera(json.load(open(os.path.join(od, "messprotokoll", f"K-{f_}.json"))))["rms"]
            except Exception: pass
        Z["bauteile_fotos"] = bauteile_fotos(tf, rms_)
    zeilen_neu = zeilen + [Z]; i_ = len(zeilen_neu) - 1
    WIED = {f: WS.streuung_wiederholung(zeilen_neu, auszug_seite(f)) for f in FELDER_VERGLEICH}; WIED["bauteil_fein"] = WS.streuung_wiederholung(zeilen_neu, auszug_bauteile)
    Z["wiederholstreuung"] = {f: ({k: v for k, v in w.items() if k != "proben"} if w else None) for f, w in WIED.items()}
    j_ = WS.vorlauf_anderer_stand(zeilen_neu, i_); Z["vorlauf_anderer_stand"] = zeilen_neu[j_].get("lauf") if j_ is not None else None
    for g, name in gruppen:
        e = Z["seiten"][g]; st_, stf_ = streuung(zeilen_neu, g, "f1"), streuung(zeilen_neu, g, "f1_fein")
        fn_g, fn_f = schwelle_rauschen(a.schwelle, WIED["f1"]), schwelle_rauschen(a.schwelle, WIED["f1_fein"])
        rg, rf = reihe(zeilen_neu, g, "f1"), reihe(zeilen_neu, g, "f1_fein")
        s_eff = fn_g(rg[-2], rg[-1]) if len(rg) > 1 and rg[-1][0] is not None and rg[-2][0] is not None else a.schwelle
        sf_eff = fn_f(rf[-2], rf[-1]) if len(rf) > 1 and rf[-1][0] is not None and rf[-2][0] is not None else a.schwelle
        sg = status_reihe(rg, s_eff, fn_g) if g != "rund" else KEIN
        if g != "rund" and not grob_an: sg = GROB_AUS
        elif g != "rund" and gnull and g in gnull and not gnull[g].get("signifikant") and sg not in (KEIN, KURZ): sg = TRENNT_NICHT   # grob traegt hier nicht
        sf = status_reihe(rf, sf_eff, fn_f)
        if sf != KEIN and (e.get("n_fein") or 0) < WS.N_MIN: sf = FEIN_NICHT                # 25.11.: < 3 Bauteile mit Wert -> kein feines Seitenurteil
        e.update(status_grob=sg, status_fein=sf, status=status_seite(sg, sf) if g != "rund" else sf, schwelle=round(s_eff, 4), schwelle_fein=round(sf_eff, 4),
                 streuung_gleicher_stand=round(st_, 4) if st_ is not None else None, streuung_fein_gleicher_stand=round(stf_, 4) if stf_ is not None else None)
        if gnull and g in gnull: e["grob_null"] = gnull[g]
        if e.get("formsitz") is not None and g != "rund":                                   # Formsitz ersetzt das grobe F1 im Urteil (nur wenn er trennt)
            fn_o = schwelle_rauschen(a.schwelle, WIED["formsitz"]); ro = reihe(zeilen_neu, g, "formsitz")
            so_eff = fn_o(ro[-2], ro[-1]) if len(ro) > 1 and ro[-2][0] is not None else a.schwelle
            sform = status_reihe(ro, so_eff, fn_o) if e["formsitz_trennt"] else TRENNT_NICHT
            e.update(status_formsitz=sform, schwelle_formsitz=round(so_eff, 4), status=status_mit_formsitz(sform, sf, e["formsitz_trennt"]))
        if e.get("hoehensitz") is not None and g != "rund":                                 # Hoehensitz ergaenzt (Formsitz ist hoehenblind)
            fn_h = schwelle_rauschen(a.schwelle, WIED["hoehensitz"]); rh = reihe(zeilen_neu, g, "hoehensitz")
            sh_eff = fn_h(rh[-2], rh[-1]) if len(rh) > 1 and rh[-2][0] is not None else a.schwelle
            sh = status_reihe(rh, sh_eff, fn_h) if e["hoehensitz_trennt"] else TRENNT_NICHT
            e.update(status_hoehe=sh, schwelle_hoehe=round(sh_eff, 4), status=status_mit_hoehe(e["status"], sh))
        if j_ is not None:                                                                    # je Mass: Vergleich gegen den letzten Lauf mit ANDEREM Stand
            ev = (zeilen_neu[j_].get("seiten") or {}).get(g) or {}
            e["vergleich"] = {f: WS.vergleich((ev.get(f), ev.get(EINZEL.get(f, "")) or {}), (e.get(f), e.get(EINZEL.get(f, "")) or {}), WIED[f], pflicht_n=(f == "f1_fein"))
                              for f in FELDER_VERGLEICH if e.get(f) is not None or ev.get(f) is not None}
            ohne = dict(f1=gnull is not None and g in gnull and not gnull[g].get("signifikant"), formsitz=e.get("formsitz_trennt") is False,
                        hoehensitz=e.get("hoehensitz_trennt") is False)
            for f, ja in ohne.items():                                                         # Mass ohne Trennschaerfe/Nullkontrolle: kein Urteil, auch ueber dem Rauschen
                if ja and f in e["vergleich"] and e["vergleich"][f]["urteil"] != WS.NICHT:
                    e["vergleich"][f] = dict(e["vergleich"][f], urteil=WS.NICHT, grund=TRENNT_NICHT + " - Abstand zum Rauschen nur Bericht")
        e["status"] = status_messfehler(e["status"], S["seiten"].get(g, {}).get("fotos", []), fehl_grob, fein_fehl, rund=(g == "rund"))
        if "fein" in e["nicht_gemessen"]: e["status_fein"] = MESSFEHLER
        if "grob" in e["nicht_gemessen"]: e["status_grob"] = MESSFEHLER
        if e["status"] == MESSFEHLER: e["messfehler"] = dict(grob=sorted(nr for nr in S["seiten"].get(g, {}).get("fotos", []) if nr in fehl_grob), fein=fein_fehl)
        if e["status"] in (PLATEAU, KEIN, TRENNT_NICHT) or e["status"].startswith("faellt"):
            e["restfehler"] = restfehler(diffs, S["seiten"].get(g, {}).get("fotos", []), bt, g, fein)
    # 25.11.2026 HAUPTMASS: feines F1 je Bauteil gegen den letzten Lauf mit ANDEREM Stand (gleicher Stand = Wiederholung), Urteil nur ueber k x Streuung
    bb = auszug_bauteile(Z); jb = WS.vorlauf_anderer_stand(zeilen_neu, i_, hat=lambda z_: bool(auszug_bauteile(z_)))
    ba = auszug_bauteile(zeilen_neu[jb]) if jb is not None else {}
    KB = {}
    for nm in sorted(set(bt) | set(bb)):
        if nm not in bb: KB[nm] = dict(urteil=WS.NICHT, n=0, grund=fein_grund.get(nm) or "in diesem Lauf an keinem Foto fein belastbar gemessen"); continue
        if jb is None: KB[nm] = dict(urteil=WS.NICHT, n=len(bb[nm][1]), grund="kein Vorlauf mit anderem STL-Stand und Bauteilmessung"); continue
        KB[nm] = WS.vergleich(ba.get(nm, (None, {})), bb[nm], WIED["bauteil_fein"], pflicht_n=True)
    zl_, zz_ = WS.zusammenfassen(KB)
    gz_ = ("grobes F1 uebersprungen: " + grob_grund_) if not grob_an else ("grobes F1 gemessen, traegt gegen Nullkontrolle: " + (", ".join(f"{S['seiten'][g]['name'] if g in S['seiten'] else g} {'ja' if q.get('signifikant') else 'nein'}"
                                                                                                                       for g, q in gnull.items()) if gnull else "unbekannt (keine Nullkontrolle)"))
    Z.update(konvergenz_bauteile=KB, konvergenz_zaehlung=zz_, konvergenz_vorlauf=zeilen_neu[jb].get("lauf") if jb is not None else None, konvergenz_zeile=zl_, grob_zeile=gz_[:300])
    try: json.dump(dict(lauf=a.lauf, zeit=Z["zeit"], stl_sha=Z["stl_sha"], wiederholstreuung=WIED), open(os.path.join(aus, "wiederholstreuung.json"), "w"), indent=1, ensure_ascii=False)
    except OSError as ex: print(f"HINWEIS: wiederholstreuung.json nicht geschrieben ({ex})")
    mfg = sorted(nr for nr, q in grob_grund.items() if q.startswith(MF)); mff = sorted(nm for nm, q in fein_grund.items() if q.startswith(MF))
    Z["messfehler"] = dict(grob=len(mfg), grob_von=len(satz), fein=len(mff), fein_von=len(bt), beispiel=([grob_grund[mfg[0]]] if mfg else []) + ([fein_grund[mff[0]]] if mff else []))
    Z["gemessen"] = not any(e["nicht_gemessen"] or e["status"] == MESSFEHLER for e in Z["seiten"].values())
    if not a.trocken:
        alt_ = []
        if os.path.exists(jp):
            for ln in open(jp):
                try:
                    if json.loads(ln).get("lauf") == a.lauf: continue                       # Wiederholung derselben Stufe ersetzt ihre Zeile
                except Exception: pass
                alt_.append(ln if ln.endswith("\n") else ln + "\n")
        with open(jp + ".tmp", "w") as fh: fh.writelines(alt_ + [json.dumps(Z, ensure_ascii=False) + "\n"])
        os.replace(jp + ".tmp", jp)
    try: kurve(zeilen_neu, gruppen, os.path.join(aus, "konvergenz.png"))
    except Exception as ex: print(f"HINWEIS: Kurvenbild nicht geschrieben ({type(ex).__name__}: {ex})")
    # --- Text
    print(f"KONVERGENZ Lauf {a.lauf} ({len(zeilen_neu)} Laeufe in der Reihe, Satz {len(satz)} Fotos, {len(bt)} Bauteile):")
    for g, name in gruppen:
        e = Z["seiten"][g]
        fg = f"grob F1 {e['f1']:.3f} (n {e['n']}" + (f", Fotos streuen +-{e['spreizung_fotos']:.2f}" if e["spreizung_fotos"] else "") + ")" if e["f1"] is not None else ("grob: uebersprungen" if not grob_an else "grob: kein Beleg")
        ff = f"fein F1 {e['f1_fein']:.3f} (n {e['n_fein']})" if e["f1_fein"] is not None else "fein: kein Beleg"
        print(f"  {name}: {fg}; {ff} -> {e['status']}" + (f" [BRUCH: {e['bruch_grund']}]" if e["bruch"] else ""))
        for nr, q in list(e["fotos_grund"].items())[:3]: print(f"      ohne grob {nr}: {q}")
        if e["bauteile_fein_grund"]: print(f"      ohne fein {len(e['bauteile_fein_grund'])}/{len(e['bauteile_fein'])}: " + "; ".join(f"{k}: {q[:90]}" for k, q in list(e["bauteile_fein_grund"].items())[:2]))
        if e.get("formsitz") is not None:
            print(f"      Formsitz {e['formsitz']:.3f} (Zufall {e['formsitz_null']}, Trennschaerfe {e['formsitz_trennschaerfe']}, relativ {e['formsitz_relativ']}) med|dz| {e['med_dz']} m"
                  f" a25 {e['a25']} kontur {e['kontur']} -> {e['status_formsitz']}")
        if e.get("hoehensitz") is not None:
            fl = "; ".join(f"z {q['z']} m {q['art']}" + (f" {q['dz']:+.2f}" if q.get("dz") is not None else "") for q in (e.get("hoehe_fehler") or [])[:2])
            print(f"      Hoehensitz {e['hoehensitz']:.3f} (Zufall {e['hoehensitz_null']}, Trennschaerfe {e['hoehensitz_trennschaerfe']}) a10 {e['hoehe_a10']} a25 {e['hoehe_a25']}"
                  f" med|dz| {e['hoehe_med_dz']} m -> {e['status_hoehe']}" + (f" | {fl}" if fl else ""))
        if e.get("status_wolke"): print(f"      Wolke F1 {e['f1_wolke']} / Modell (Punktfassung) {e['f1_modell_gleich']} -> verlust {e['verlust']} (ueber Zufall {e.get('verlust_zufall')}), Abdeckung {e['abdeckung_wolke']} (n {e['n_wolke']}): {e['status_wolke']}")
        for f_, v_ in (e.get("vergleich") or {}).items():
            print(f"      gegen {Z['vorlauf_anderer_stand']} {f_}: {v_['urteil']}" + (f" (d {v_['delta']:+.4f}, Schwelle {v_['schwelle']:.4f} = {v_['k']} x {v_['streuung']:.4f} [{v_['quelle']}],"
                  f" Abstand/Streuung {v_['abstand_streuung']:+.1f}, n {v_['n']})" if "schwelle" in v_ else f" ({v_.get('grund')})"))
        for q in (e.get("restfehler") or {}).get("grob", [])[:3]: print(f"      Rest grob: {q['art']} {q['ort']} {q['laenge']} m Kante")
        for q in (e.get("restfehler") or {}).get("fein", [])[:3]: print(f"      Rest fein: {q['bauteil']} F1 {q['f1_fein']}")
        if (e.get("restfehler") or {}).get("fein_nicht_belastbar"): print(f"      fein nicht belastbar (Kamera zu fern/ungenau -> Nahaufnahme): {e['restfehler']['fein_nicht_belastbar']}")
    for nm, v_ in Z["konvergenz_bauteile"].items():
        print(f"  Bauteil {nm}: {v_['urteil']}" + (f" (d {v_['delta']:+.4f}, Schwelle {v_['schwelle']:.4f}, n {v_['n']})" if "schwelle" in v_ else f" ({str(v_.get('grund'))[:100]})"))
    print(Z["konvergenz_zeile"] + (f" (gegen {Z['konvergenz_vorlauf']})" if Z.get("konvergenz_vorlauf") else "") + " | " + Z["grob_zeile"])
    print(f"Reihe: {jp}  Bild: {os.path.join(aus, 'konvergenz.png')}  Fotosatz: {sp}")
    if not Z["gemessen"]:
        print(f"KONVERGENZ NICHT GEMESSEN - NICHT IN ORDNUNG: Messfehler grob {Z['messfehler']['grob']}/{Z['messfehler']['grob_von']} Fotos, fein "
              f"{Z['messfehler']['fein']}/{Z['messfehler']['fein_von']} Bauteile; Gruppen "
              + ", ".join(f"{e['name']} ({'+'.join(e['nicht_gemessen']) or 'grob'})" for e in Z["seiten"].values() if e["nicht_gemessen"] or e["status"] == MESSFEHLER)
              + " | " + " | ".join(Z["messfehler"]["beispiel"]))
        return 4
    return 0 if any(e["f1"] is not None or e["f1_fein"] is not None for e in Z["seiten"].values()) else 3


if __name__ == "__main__":
    sys.exit(main())
