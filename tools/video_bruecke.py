#!/usr/bin/env python3
"""video_bruecke.py - BRUECKENBILDER aus Videos, die DURCH ein Bauwerk fahren/gehen (Torbogen, Durchfahrt), fuer EIN SfM-Modell ueber mehrere Seiten.
Anlass (Kettenlauf schwabentor-1122k, 22.11.2026): Nordseite 2,1 Mio. Wolkenpunkte, Suedseite 12 000 - die Suedfotos gibt es (Teil 1, 127 Bilder), aber kein Bild
verbindet die Teile, die Lage von Teil 1 ist nicht belegbar (seiten_modelle.json 'fotoluecken'). Es fehlt die BRUECKE. Ein Video durch den Bogen (Strassenbahn-
Fuehrerstand, Rundgang) ist eine lueckenlose Bildfolge ueber beide Seiten.
Schon versucht (19.11., lage-seiten.md): Zeitfenster +-12 Bilder um Videotreffer (Gegenseite leer: 0,5 fps = 24 s, viel zu duenn, und nur Bilder aus ganzen Clips);
Videosuche mit Treffer-Beweis nur gegen die Objektfotos EINER Seite (findet nur gesehene Seiten). Neu hier:
  1. SUCHE (yt-dlp, Anfragen nur aus objekt.json name/ort x VORLAGEN, keine festen Video-IDs) -> Kandidaten, Titel mit dem Objektnamen zuerst.
  2. GROBRASTER je Clip in kleiner Aufloesung (<= 480p, lange Clips <= 360p; ganze Videos nur so): alle --raster s ein Bild gegen Referenzfotos JEDES Seiten-Teils
     (seiten_modelle.json / seiten.json eines frueheren Laufs; sonst GPS-Sektoren der eigenen Fotos; sonst ein Teil) - ALIKED+LightGlue (video_suchen.treffer).
     Dazu die Helligkeit alle 0,5 s (der Bogen ist ein kurzer dunkler Abschnitt).
  3. DURCHFAHRT erkennen (durchfahrten(), rein, getestet): (a) 'zwei_seiten' = Treffer auf zwei verschiedene Teile im Abstand <= --max-luecke s;
     (b) 'bogen' = Treffer auf einen Teil und unmittelbar davor/danach ein kurzer Helligkeitseinbruch (<= --max-bogen s). Der Abschnitt reicht vom ersten Treffer
     der Anfahrt bis zum letzten Treffer der anderen Seite bzw. symmetrisch um den Bogen (Ausfahrt so lang wie die Anfahrt, hoechstens --nach-max s).
  4. Nur diesen Abschnitt in voller Aufloesung (<= 1080p) laden (yt-dlp --download-sections), Datei mit ffprobe pruefen (schwabentor-1122: video.mp4 182 MB ohne
     Dateikopf = 'Invalid data', der Clip 'Strassenbahnlinie 1 unter dem Schwabentor' ging so still verloren) und DICHT als Bilder ablegen: Bildabstand aus dem
     optischen Fluss (Farneback, Median der Verschiebung - bewegte Bahn/Personen zaehlen nicht), so dass Nachbarbilder >= --ueberlapp ueberlappen (nicht fest verdrahtet); im erlaubten Fenster das
     schaerfste Bild (Laplace), Bewegungsunschaerfe < 0,3 x Abschnittsmedian nur, wenn das Fenster nichts Besseres hat (dann 'unscharf' im Manifest).
  5. Ausgabe --aus/video_bruecke.json (Beleg je Clip: Treffer je Teil, max. Inlier, Bogen, Abschnitte) + je Abschnitt Ordner bruecke_<clip>_<t0>/vf_NNNN.jpg mit
     manifest.json (Clip-ID, Zeit, Reihenfolge, Schaerfe, Fluss) + --aus/bruecke_geprueft.json im Format von bilder_vorpruefen (fuer fotos_sammeln --geprueft):
     Brueckenbilder sind durch die Bildfolge belegt, nicht durch eigene Treffer (der Bogen zeigt keine Objektfotos). Im Sammelordner heissen sie
     'video_bruecke_bruecke_<clip>_<t0>__vf_NNNN.jpg' -> iphone_sfm.paarliste macht daraus Sequenzpaare (+-10) und Schluesselbilder x alle Fotos (beide Teile).
LIZENZ: YouTube = Standardlizenz, NUR Messvorlage (Kameras/Bruecke), NIE Textur oder Produktinhalt (modelle/LIZENZ_WERKZEUGE.md, wie video_frames_*).
Zwischenstaende: raster_<id>.json je Clip (wiederverwendet, wenn Referenz und Parameter gleich), Vorschauvideos werden nach dem Raster geloescht.
  tools/py tools/video_bruecke.py <objekt.json> --aus <ordner> [--teile <seiten_modelle.json|seiten.json>] [--fotos <ordner>] [--nur ID ...] [--max-clips 12] [--nur-grob]
rc 0 = gelaufen (auch ohne Durchfahrt: Objekte ohne Durchfahrt liefern einfach keine), 2 = keine Referenz, 3 = Suche/alle Downloads gescheitert.
"""
import os, sys, json, glob, argparse, subprocess, time, shutil, re, hashlib
import numpy as np

T = os.path.dirname(os.path.abspath(__file__))
LIZENZ = "YouTube Standardlizenz - NUR Messvorlage (Kameras/Bruecke im SfM), NIE Textur/Farbe/Produktinhalt (modelle/LIZENZ_WERKZEUGE.md)"
# Suchvorlagen: {name} = Objektname, {ort} = Ort aus objekt.json. Generisch: Objekte ohne Durchfahrt liefern keinen Treffer.
VORLAGEN = ["{name} {ort}", "{name} Durchfahrt", "{name} Straßenbahn", "{ort} Straßenbahn Führerstandsmitfahrt", "{ort} Straßenbahn Führerstand", "{ort} tram cab ride",
            "{ort} walking tour 4K", "{ort} walking tour", "{ort} Altstadt Rundgang", "{name} walk", "{ort} Führerstandsmitfahrt Linie", "{ort} Straßenbahn Linie Führerstand"]
MARKE = "bruecke_"          # Ordnername der Abschnitte (im Sammelordner 'video_bruecke_bruecke_<clip>_<t0>__vf_NNNN') - seiten_erkennen erkennt Brueckenbilder daran
RASTER_VERSION = "v4-grobfein"           # Zwischenstand raster_<id>.json gilt nur mit gleicher Version (v3: Anteil strukturloser Bloecke je Rasterbild)


# ---------------------------------------------------------------- reine Logik (tools/test_video_bruecke.py)
def anfragen(name, ort, vorlagen=VORLAGEN):
    """Suchanfragen aus objekt.json name/ort (Klammerzusatz und Ortsteil nach Komma weg), ohne Dubletten, Reihenfolge der Vorlagen."""
    name = (name or "").split("(")[0].strip(); ort = (ort or "").split(",")[0].strip(); aus = []
    for v in vorlagen:
        if ("{name}" in v and not name) or ("{ort}" in v and not ort): continue
        q = " ".join(v.format(name=name, ort=ort).split())
        if q and q not in aus: aus.append(q)
    return aus


def kandidaten_ordnen(kand, name, max_clips, max_s):
    """Hoechstens die Haelfte der Plaetze fuer Titel mit dem Objektnamen (nach Anfrage/Platz), der Rest reihum ueber die Anfragen (Platz 1 jeder Anfrage, dann Platz 2 ...):
    Fuehrerstandsfahrten nennen das Bauwerk nie im Titel und duerfen nicht hinter zwanzig Drohnenclips verschwinden. Der Rest nach der Zahl der Anfragen, die den Clip
    fanden (22.11.: Linie-1-Fahrt cIn_23k0DRc kam in 4 Anfragen, wurde aber bei 14 Plaetzen reihum nie gerastert; Rundgaenge 45-98 min fielen unter --max-s 2400). Ueber max_s raus."""
    nm = (name or "").split("(")[0].strip().lower()
    k = [c for c in kand if c.get("dauer") and c["dauer"] <= max_s]
    mit = sorted((c for c in k if nm and nm in (c.get("titel") or "").lower()), key=lambda c: (c.get("rang", 0), c.get("platz", 0)))[:max(1, max_clips // 2)]
    rest = sorted((c for c in k if c not in mit), key=lambda c: (-c.get("n_anfragen", 1), c.get("platz", 0), c.get("rang", 0)))
    return (mit + rest)[:max_clips]


def laeufe(zeiten, luecke):
    """Sortierte Zeiten -> Laeufe [t0, t1], Luecken <= luecke werden ueberbrueckt."""
    out = []
    for t in sorted(zeiten):
        if out and t - out[-1][1] <= luecke: out[-1][1] = t
        else: out.append([t, t])
    return out


def bogen_dips(hell, fenster_s=10.0, faktor=0.6, max_bogen_s=8.0, min_bogen_s=1.0, schwarz=15.0):
    """hell = [(t, mittlere Helligkeit[, schnitt])] -> kurze dunkle Abschnitte [(t0, t1)]: Helligkeit < faktor x Median der Umgebung (+-fenster_s), Dauer
    min_bogen_s..max_bogen_s (laenger = Tunnel/Nacht, kuerzer = Flackern/Blende) und nicht schwarz (Mittel >= schwarz: Abblenden/Titelkarten, hBlkpdGf6LY 0-52 s)."""
    if len(hell) < 3: return []
    t = np.array([x[0] for x in hell], float); h = np.array([x[1] for x in hell], float); dunkel = np.zeros(len(t), bool)
    for i in range(len(t)):
        m = (np.abs(t - t[i]) <= fenster_s); dunkel[i] = h[i] < faktor * float(np.median(h[m]))
    dt = float(np.median(np.diff(t))) if len(t) > 1 else 1.0; out = []
    for a, b in laeufe(t[dunkel].tolist(), 1.5 * dt):
        if min_bogen_s <= b - a <= max_bogen_s and h[(t >= a) & (t <= b)].mean() >= schwarz: out.append((a, b))
    return out


def schnitt_zwischen(hell, t0, t1, rand=0.5):
    """Gibt es einen Bildschnitt (3. Feld in hell) im offenen Intervall (t0 + rand, t1 - rand)? Ein Schnitt zwischen Treffern und Bogen = keine Durchfahrt."""
    return any(len(x) > 2 and x[2] and t0 + rand < x[0] < t1 - rand for x in hell)


def schnitt(h0, h1, grenze=0.6):
    """Histogramm-Abstand (L1/2 der normierten 32-Klassen-Histogramme) zweier Graubilder-Histogramme > grenze = harter Bildschnitt."""
    return bool(0.5 * float(np.abs(h0 - h1).sum()) > grenze)


FLACH_MAX = 0.4    # ANNAHME: ab diesem Anteil strukturloser Bildbloecke (einfarbiger Grund) ist das Bild kein Ortsvideo (wyzOTzUZXyU: Tor-Modell auf Weiss)


def flach_anteil(grau, block=16, std_max=3.0):
    """Anteil der block x block-Bloecke eines Graubilds ohne Struktur (Standardabweichung < std_max) - einfarbiger Studio-/Rendergrund."""
    h, w = (grau.shape[0] // block) * block, (grau.shape[1] // block) * block
    if h == 0 or w == 0: return 0.0
    b = grau[:h, :w].astype(np.float32).reshape(h // block, block, w // block, block)
    return float((b.std(axis=(1, 3)) < std_max).mean())


def seitenlaeufe(raster, min_inlier, dominanz=1.5, luecke=6.0, min_treffer=2, flach_max=FLACH_MAX):
    """Je Rasterbild der DOMINANTE Teil (>= min_inlier und >= dominanz x zweitbester Teil; sonst gemischt/kein Urteil) -> Laeufe desselben Teils
    (Luecken <= luecke s, >= min_treffer Bilder): [dict(teil, t0, t1, treffer, max_inlier)] zeitlich sortiert."""
    dom = []
    for r in raster:
        if r.get("flach", 0.0) >= flach_max: continue            # Objekt ohne Umgebung (Modell/Rendering auf einfarbigem Grund) - kein Ortsvideo
        d = sorted(((v, k) for k, v in (r.get("treffer") or {}).items()), reverse=True)
        if d and d[0][0] >= min_inlier and (len(d) == 1 or d[0][0] >= dominanz * d[1][0]): dom.append((r["t"], d[0][1], d[0][0]))
    out = []
    for t, k, n in dom:
        if out and out[-1]["teil"] == k and t - out[-1]["t1"] <= luecke: o = out[-1]; o["t1"] = t; o["treffer"] += 1; o["max_inlier"] = max(o["max_inlier"], n)
        else: out.append(dict(teil=k, t0=t, t1=t, treffer=1, max_inlier=n))
    return [o for o in out if o["treffer"] >= min_treffer]


def anfahrten(raster, L, hell, min_treffer=5, abriss=10.0, nach_max=30.0, vor=2.0):
    """FAHRT (Fuehrerstand, Rundgang geradeaus): die Vorwaertskamera sieht nur die ANFAHRTSSEITE - nach dem Bogen liegt das Tor im Ruecken, der dominante Teil wechselt nie
    (22.11.2026 cIn_23k0DRc: Teil 1 waechst 649-680 s bis 227 Inlier und reisst ab; kein dunkler Bogen, die Frontscheibe ist hell). Lauf mit >= min_treffer Bildern, dessen
    Inlier WACHSEN (Mittel der zweiten Haelfte > erste Haelfte), danach >= abriss s kein Treffer desselben Teils und kein Bildschnitt -> Abschnitt Lauf + Durchfahrt
    (so lang wie die Anfahrt, hoechstens nach_max): Bogeninneres und Bebauung dahinter, die eine Gegenfahrt/ein Rundgang mit Rueckblick ebenfalls sieht."""
    out = []
    for i, X in enumerate(L):
        if X["treffer"] < min_treffer: continue
        n = [r["treffer"].get(X["teil"], 0) for r in raster if X["t0"] <= r["t"] <= X["t1"]]; h = len(n) // 2
        if h == 0 or np.mean(n[h:]) <= np.mean(n[:h]): continue
        nxt = [Y["t0"] for Y in L[i + 1:] if Y["teil"] == X["teil"]]
        lang = min(nach_max, max(X["t1"] - X["t0"], 2 * vor))
        if (nxt and nxt[0] - X["t1"] < abriss) or schnitt_zwischen(hell, X["t1"], X["t1"] + lang): continue
        out.append(dict(t0=max(0.0, X["t0"] - vor), t1=X["t1"] + lang, art="anfahrt", teile=[str(X["teil"])], uebergang=round(X["t1"], 1),
                        beleg={str(X["teil"]): dict(treffer=X["treffer"], max_inlier=int(X["max_inlier"]), t=[round(X["t0"], 1), round(X["t1"], 1)])}))
    return out


def durchfahrten(raster, hell, min_inlier, max_luecke=30.0, min_treffer=2, vor=2.0, nach_max=30.0, max_abschnitt=120.0, dominanz=1.5, lauf_luecke=6.0, anfahrt=True, **bogen_kw):
    """raster = [dict(t, treffer={teil: inlier})], hell = [(t, helligkeit)] -> Liste dict(t0, t1, art, teile, beleg, uebergang).
    zwei_seiten: Lauf von Teil A (dominant, seitenlaeufe) und direkt danach ein Lauf von Teil B != A, Luecke <= max_luecke s. Abschnitt = Ende A - Laenge A .. Anfang B +
    Laenge B (je hoechstens nach_max s). bogen: ein Lauf und ein kurzer dunkler Abschnitt (bogen_dips) <= max_luecke s danach (Anfahrt -> Bogen -> Ausfahrt) oder davor;
    Abschnitt symmetrisch um den Bogen (Ausfahrt so lang wie die Anfahrt, hoechstens nach_max). Ueberlappende Abschnitte werden vereint, Laenge <= max_abschnitt."""
    L = seitenlaeufe(raster, min_inlier, dominanz, lauf_luecke, min_treffer)
    if not L: return []
    dips = bogen_dips(hell, **bogen_kw); out = []
    beleg = lambda *xs: {str(x["teil"]): dict(treffer=x["treffer"], max_inlier=int(x["max_inlier"]), t=[round(x["t0"], 1), round(x["t1"], 1)]) for x in xs}
    for A, B in zip(L, L[1:]):
        if A["teil"] != B["teil"] and B["t0"] - A["t1"] <= max_luecke:
            out.append(dict(t0=max(0.0, A["t1"] - min(nach_max, max(A["t1"] - A["t0"], 2 * vor)) - vor), t1=B["t0"] + min(nach_max, max(B["t1"] - B["t0"], 2 * vor)) + vor,
                            art="zwei_seiten", teile=sorted({str(A["teil"]), str(B["teil"])}), beleg=beleg(A, B), uebergang=round((A["t1"] + B["t0"]) / 2, 1)))
    for X in L:
        a, b = X["t0"], X["t1"]
        for d0, d1 in dips:
            if (0 <= d0 - b <= max_luecke and not schnitt_zwischen(hell, b, d0)) or a <= d0 <= b:            # Anfahrt (Treffer) -> Bogen -> Ausfahrt, ohne Bildschnitt dazwischen
                lang = min(nach_max, max(d0 - a, 2 * vor)); out.append(dict(t0=max(0.0, d0 - lang - vor), t1=d1 + lang, art="bogen", teile=[str(X["teil"])], beleg=beleg(X), bogen=[round(d0, 1), round(d1, 1)], uebergang=round(d0, 1)))
                break
            if 0 <= a - d1 <= max_luecke and not schnitt_zwischen(hell, d1, a):                            # Bogen -> Blick zurueck/Ausfahrt mit Treffern (Rundgang dreht sich um)
                lang = min(nach_max, max(b - d1, 2 * vor)); out.append(dict(t0=max(0.0, d0 - lang), t1=d1 + lang + vor, art="bogen", teile=[str(X["teil"])], beleg=beleg(X), bogen=[round(d0, 1), round(d1, 1)], uebergang=round(d1, 1)))
                break
    if anfahrt: out += [x for x in anfahrten(raster, L, hell, nach_max=nach_max, vor=vor) if not any(y["t0"] <= x["uebergang"] <= y["t1"] for y in out)]
    out.sort(key=lambda x: x["t0"]); ver = []
    for x in out:
        if ver and x["t0"] <= ver[-1]["t1"]:
            v = ver[-1]; v["t1"] = max(v["t1"], x["t1"]); v["teile"] = sorted(set(v["teile"]) | set(x["teile"])); v["art"] = v["art"] if v["art"] == x["art"] else "zwei_seiten+bogen"
            for k, b_ in x["beleg"].items(): v["beleg"].setdefault(k, b_)
        else: ver.append(dict(x))
    for v in ver:
        if v["t1"] - v["t0"] > max_abschnitt:
            m = v.get("uebergang", (v["t0"] + v["t1"]) / 2); v["t0"], v["t1"] = max(v["t0"], m - max_abschnitt / 2), min(v["t1"], m + max_abschnitt / 2); v["gekuerzt"] = True
        v["t0"], v["t1"] = round(v["t0"], 1), round(v["t1"], 1); v["schnitte"] = sum(1 for x in hell if len(x) > 2 and x[2] and v["t0"] < x[0] < v["t1"])   # > 0: Abschnitt aus mehreren Einstellungen (keine lueckenlose Folge)
    return ver


def bilder_waehlen(fluss, schaerfe, breite, ueberlapp=0.7, min_anteil_schaerfe=0.3, max_schritt=None):
    """fluss[i] = Verschiebung (px, Median) von Bild i-1 nach i (fluss[0] egal), schaerfe[i] = Laplace-Varianz, breite = Bildbreite (px, gleiche Skala wie fluss).
    Waehlt Indizes so, dass die aufsummierte Verschiebung zwischen zwei gewaehlten Bildern <= (1-ueberlapp) x breite bleibt (Nachbarn ueberlappen >= ueberlapp);
    im erlaubten Fenster (zweite Haelfte des Wegs) das schaerfste Bild. max_schritt (Bilder): hoechstens so weit bis zum naechsten gewaehlten Bild, egal was der Fluss sagt -
    22.11. ppoP-G31RcE: im dunklen Bogen und beim schnellen Umdrehen (Bewegungsunschaerfe) unterschaetzt der Fluss die Bewegung, Luecken 3 und 5,5 s, 0 Inlier: Zeitkette riss.
    Rueckgabe (indizes, unscharf_menge)."""
    n = len(fluss)
    if n == 0: return [], set()
    grenze = (1.0 - ueberlapp) * breite; med = float(np.median(schaerfe)) if n else 0.0; wahl = [0]; unscharf = set(); i = 0
    while i < n - 1:
        weg = 0.0; fenster = []
        for j in range(i + 1, n):
            weg += float(fluss[j])
            if weg > grenze and fenster: break
            if weg >= 0.5 * grenze or j == n - 1: fenster.append(j)
            if weg > grenze: break
            if max_schritt and j - i >= max_schritt:
                if not fenster: fenster.append(j)
                break
        if not fenster: fenster = [min(n - 1, i + 1)]
        gut = [j for j in fenster if schaerfe[j] >= min_anteil_schaerfe * med]
        j = max(gut or fenster, key=lambda k: (schaerfe[k], k))       # gleich scharf: das spaeteste (weniger Bilder bei gleicher Ueberlappung)
        if not gut: unscharf.add(j)
        if j <= i: j = i + 1
        wahl.append(j); i = j
    return wahl, unscharf


def gps_sektoren(pfade, mitte, n_sektoren=4, nah=(15.0, 300.0)):
    """Rueckfall ohne Seitenteile: eigene Fotos nach GPS-Standrichtung um die Objektmitte in n_sektoren Sektoren (0 = Nord). pfade -> {sektor: [pfad]}."""
    sys.path.insert(0, T); from paarvorwahl import gps_aus_exif; import seiten_erkennen as SE
    aus = {}
    for p in pfade:
        q = gps_aus_exif(p)
        if q is None: continue
        w, d = SE.richtung(mitte, q)
        if nah[0] <= d <= nah[1]: aus.setdefault(int(((w + 180.0 / n_sektoren) % 360.0) // (360.0 / n_sektoren)), []).append(p)
    return aus


# ---------------------------------------------------------------- Referenz je Teil
def referenz_teile(teile_json, fotos_dir, min_bilder=30):
    """{teil: [bildpfad]} aus seiten_modelle.json (teile[].liste) oder seiten.json (seiten[] + gemeinschaft); nur Nicht-Videobilder (Fremd-/Videobilder als
    Referenz bestaetigen sich selbst, video_suchen.referenzfotos 17.11.). Bildnamen liegen im Sammelordner fotos_dir."""
    d = json.load(open(teile_json)); aus = {}
    def ok(n): return "__vf_" not in n and os.path.isfile(os.path.join(fotos_dir, n))
    if "teile" in d:
        for t in d["teile"]:
            if t.get("liste") and os.path.isfile(t["liste"]) and t.get("bilder", 0) >= min_bilder:
                aus[t["teil"]] = [os.path.join(fotos_dir, l.strip()) for l in open(t["liste"]) if l.strip() and ok(l.strip())]
    elif "seiten" in d:
        g = d["gemeinschaft"]
        for i, s in enumerate(d["seiten"]):
            if s["bilder"] < min_bilder: continue
            gs = set(s["gruppen"]); aus[i] = [os.path.join(fotos_dir, n) for n, k in g.items() if k in gs and ok(n)]
    return {k: sorted(v) for k, v in aus.items() if v}


def auswahl(pfade, n, eigen_zuerst="eigen__"):
    """n Referenzfotos gleichmaessig ueber den Teil; eigene Fotos bevorzugt (wenn >= n vorhanden)."""
    e = [p for p in pfade if os.path.basename(p).startswith(eigen_zuerst)]; L = e if len(e) >= n else pfade
    return L[::max(1, len(L) // n)][:n]


# ---------------------------------------------------------------- Video-Ein/Ausgabe
SPERRE_MUSTER = ("confirm you're not a bot", "confirm you’re not a bot", "not a bot", "http error 429", "too many requests", "rate-limited", "rate limited")
GESPERRT = "QUELLE GESPERRT"
DICHTE_VERSION = "v2-max0.5s"          # Manifest mit anderer Version = Bilder neu ziehen (aus dem behaltenen Abschnittsvideo, ohne Download)


def gesperrt(stderr):
    """yt-dlp-Fehlertext -> True, wenn die QUELLE den Abruf sperrt (Bot-Pruefung/429), nicht das Video fehlt. 22.11.2026: ab ~19:10 'Sign in to confirm you're not a bot'
    fuer jeden Abruf - die Kette meldete das als 'kein Download' wie einen fehlenden Clip; richtig ist 'Quelle gesperrt, spaeter wiederholen'."""
    t = (stderr or "").lower()
    return any(m in t for m in SPERRE_MUSTER)


def video_ok(p):
    """ffprobe: Datei lesbar, Videostrom mit Dauer > 0 -> (ok, dauer_s, breite, hoehe)."""
    if not p or not os.path.isfile(p) or os.path.getsize(p) < 10000: return False, 0.0, 0, 0
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", p], capture_output=True, text=True)
    try:
        j = json.loads(r.stdout); s = j["streams"][0]; du = float(j["format"]["duration"]); return du > 0, du, int(s["width"]), int(s["height"])
    except Exception: return False, 0.0, 0, 0


def laden(vid, ziel, hoehe, abschnitt=None, versuche=("avc1", "vp9", "")):
    """yt-dlp mit ffprobe-Pruefung; bei kaputter Datei naechster Codec. Rueckgabe (pfad|None, meldung)."""
    os.makedirs(ziel, exist_ok=True); meld = []
    for cod in versuche:
        for f in glob.glob(os.path.join(ziel, "v.*")): os.remove(f)
        fmt = f"bv*[height<={hoehe}][vcodec^={cod}]" if cod else f"bv*[height<={hoehe}]/b[height<={hoehe}]"
        cmd = ["yt-dlp", "-q", "--no-warnings", "-f", fmt, "-o", os.path.join(ziel, "v.%(ext)s"), "--no-playlist", "--no-cache-dir", "--paths", "temp:" + ziel]
        if abschnitt: cmd += ["--download-sections", f"*{abschnitt[0]:.1f}-{abschnitt[1]:.1f}"]
        r = subprocess.run(cmd + [f"https://youtu.be/{vid}"], capture_output=True, text=True, timeout=1800)
        if gesperrt(r.stderr): return None, f"{GESPERRT} (Bot-Pruefung/Ratenbegrenzung) - spaeter wiederholen: " + (r.stderr or "").strip()[-100:]
        vv = [p for p in glob.glob(os.path.join(ziel, "v.*")) if not p.endswith((".part", ".ytdl"))]
        ok = video_ok(vv[0]) if vv else (False, 0, 0, 0)
        if ok[0]: return vv[0], f"{cod or 'beliebig'} {ok[2]}x{ok[3]} {ok[1]:.0f} s"
        meld.append(f"{cod or 'beliebig'}: " + ("Datei unlesbar (ffprobe)" if vv else "kein Download " + (r.stderr or "").strip()[-120:]))
    return None, "; ".join(meld)


def feinzeiten(raster_grob, min_inlier, fein=1.0, rand=None, anteil=0.5):
    """Zeiten fuer die Verfeinerung: um jedes Grobbild mit einem Teil >= anteil x min_inlier im Abstand fein, +-rand s (Standard: Grobschritt), ohne schon gerasterte Zeiten."""
    if len(raster_grob) < 2: return []
    schritt = float(np.median(np.diff([r["t"] for r in raster_grob]))); rand = schritt if rand is None else rand; alt = {round(r["t"]) for r in raster_grob}; z = set()
    for r in raster_grob:
        if any(v >= anteil * min_inlier for v in (r.get("treffer") or {}).values()):
            for t in np.arange(max(0.0, r["t"] - rand), r["t"] + rand + 1e-6, fein):
                if round(float(t)) not in alt: z.add(round(float(t), 2))
    return sorted(z)


def grobraster(video, R_teile, s, min_inlier, raster, kante=640, zeiten=None):
    """Ein Bild je raster s (oder genau an den Zeiten 'zeiten') gegen die Referenzen jedes Teils; Helligkeit alle 0,5 s (nur ohne 'zeiten').
    Rueckgabe (raster_liste, hell_liste)."""
    import cv2, video_suchen as VS
    cap = cv2.VideoCapture(video); fps = cap.get(cv2.CAP_PROP_FPS) or 25.0; i = 0; nxt_h = 0.0 if zeiten is None else float("inf"); RL = []; HL = []; zu = {k: {} for k in R_teile}; h_vor = None
    Z = list(zeiten) if zeiten is not None else None; nxt_r = (Z.pop(0) if Z else float("inf")) if Z is not None else 0.0
    while True:
        if nxt_r == float("inf") and nxt_h == float("inf"): break
        ok = cap.grab()
        if not ok: break
        t = i / fps; i += 1
        if t + 0.5 / fps < min(nxt_r, nxt_h): continue
        ok, im = cap.retrieve()
        if not ok: continue
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY); f = kante / max(g.shape)
        if f < 1: g = cv2.resize(g, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
        if t + 0.5 / fps >= nxt_h:
            hi = cv2.calcHist([g], [0], None, [32], [0, 256]).ravel(); hi = hi / max(1.0, hi.sum())
            HL.append((round(t, 2), round(float(g.mean()), 1), int(schnitt(h_vor, hi)) if h_vor is not None else 0)); h_vor = hi; nxt_h += 0.5
        if t + 0.5 / fps >= nxt_r:
            tr = {}
            for k, R in R_teile.items():
                n, _ = VS.treffer(g, R, None, s, min_inlier, zu[k])
                if n: tr[str(k)] = int(n)
            RL.append(dict(t=round(t, 2), treffer=tr, flach=round(flach_anteil(g), 3)))
            if Z is None: nxt_r += raster
            else:
                while Z and Z[0] <= t + 0.5 / fps: Z.pop(0)
                nxt_r = Z.pop(0) if Z else float("inf")
    cap.release(); return RL, HL


def dicht_ablegen(video, ziel, ueberlapp, max_bilder, kante_fluss=320, t_versatz=0.0, max_abstand_s=0.5):
    """Abschnittsvideo -> ziel/vf_NNNN.jpg (dicht nach optischem Fluss) + Liste der Manifest-Eintraege."""
    import cv2
    cap = cv2.VideoCapture(video); fps = cap.get(cv2.CAP_PROP_FPS) or 25.0; fl = []; sch = []; prev = None; W = None
    while True:
        ok, im = cap.read()
        if not ok: break
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY); f = kante_fluss / g.shape[1]; k = cv2.resize(g, None, fx=f, fy=f, interpolation=cv2.INTER_AREA); W = k.shape[1]
        s1 = cv2.resize(g, None, fx=min(1, 1000 / max(g.shape)), fy=min(1, 1000 / max(g.shape)), interpolation=cv2.INTER_AREA); sch.append(float(cv2.Laplacian(s1, cv2.CV_64F).var()))
        if prev is None: fl.append(0.0)
        else:
            F = cv2.calcOpticalFlowFarneback(prev, k, None, 0.5, 3, 15, 3, 5, 1.2, 0); fl.append(float(np.median(np.hypot(F[..., 0], F[..., 1]))))   # Median: vorbeifahrende Bahn (< 50 % des Bildes) zaehlt nicht als Kamerabewegung
        prev = k
    cap.release()
    if not fl: return [], dict(fehler="keine Bilder im Abschnittsvideo")
    wahl, unscharf = bilder_waehlen(fl, sch, W, ueberlapp, max_schritt=max(1, int(round(max_abstand_s * fps))) if max_abstand_s else None)
    gekappt = len(wahl) > max_bilder
    if gekappt: wahl = [wahl[int(round(x))] for x in np.linspace(0, len(wahl) - 1, max_bilder)]
    os.makedirs(ziel, exist_ok=True); ws = set(wahl); cap = cv2.VideoCapture(video); i = 0; nr = 0; man = []
    while True:
        ok, im = cap.read()
        if not ok: break
        if i in ws:
            nm = f"vf_{nr:04d}.jpg"; cv2.imwrite(os.path.join(ziel, nm), im, [cv2.IMWRITE_JPEG_QUALITY, 94])
            man.append(dict(file=nm, nr=nr, bild=i, t=round(t_versatz + i / fps, 3), schaerfe=round(sch[i], 1), fluss_seit_vorher=round(float(sum(fl[(wahl[nr - 1] + 1 if nr else i):i + 1])), 1), unscharf=i in unscharf)); nr += 1
        i += 1
    cap.release()
    return man, dict(bilder_video=len(fl), fps=round(fps, 3), fluss_median_px=round(float(np.median(fl[1:] or [0])), 2), breite_fluss=W, gekappt=gekappt)


# ---------------------------------------------------------------- Hauptablauf
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("objekt"); ap.add_argument("--aus", required=True)
    ap.add_argument("--teile", help="seiten_modelle.json oder seiten.json eines frueheren Laufs (Referenz je Seiten-Teil)"); ap.add_argument("--fotos", help="Bildordner zu --teile (Sammelordner); Standard objekt.json fotos_dir")
    ap.add_argument("--min-teil-bilder", type=int, default=30); ap.add_argument("--ref-je-teil", type=int, default=8); ap.add_argument("--min-inlier", type=int, default=40)
    ap.add_argument("--raster", type=float, default=5.0); ap.add_argument("--fein", type=float, default=1.0, help="Verfeinerung um Grobtreffer (s, 0 = aus)"); ap.add_argument("--suchen", type=int, default=8); ap.add_argument("--max-clips", type=int, default=12); ap.add_argument("--max-s", type=float, default=6000)
    ap.add_argument("--nur", nargs="*", help="nur diese Clip-IDs (Pruefmaterial; die Kette sucht selbst)"); ap.add_argument("--anfragen", nargs="*")
    ap.add_argument("--max-luecke", type=float, default=30.0); ap.add_argument("--max-bogen", type=float, default=8.0); ap.add_argument("--nach-max", type=float, default=30.0)
    ap.add_argument("--ueberlapp", type=float, default=0.7, help="Mindestueberlappung benachbarter Brueckenbilder (aus dem optischen Fluss)"); ap.add_argument("--max-bilder", type=int, default=250, help="je Abschnitt")
    ap.add_argument("--min-folge", type=int, default=5, help="Abschnitte mit weniger Brueckenbildern sind keine Folge (ruhende Kamera, Modell) und werden nicht eingefuegt")
    ap.add_argument("--hoehe", type=int, default=1080); ap.add_argument("--nur-grob", action="store_true", help="nur Grobraster + Durchfahrten, nichts in voller Aufloesung laden")
    a = ap.parse_args(argv); t0 = time.time(); os.makedirs(a.aus, exist_ok=True); op = os.path.abspath(a.objekt); obj = json.load(open(op))
    root = os.path.dirname(os.path.dirname(os.path.dirname(op))); sys.path.insert(0, T); import video_suchen as VS
    fd = a.fotos or obj.get("fotos_dir") or ""; fd = fd if os.path.isabs(fd) else os.path.join(root, fd)
    # Referenz je Teil
    teile, woher = {}, ""
    if a.teile and os.path.isfile(a.teile): teile = referenz_teile(a.teile, fd, a.min_teil_bilder); woher = f"Seiten-Teile aus {a.teile}"
    if len(teile) < 2:
        eig, _, _ = VS.referenzfotos(obj, root); from netz_fotos_holen import geo; mitte = geo(obj)
        sek = gps_sektoren(eig, mitte) if mitte else {}; sek = {k: v for k, v in sek.items() if len(v) >= 6}
        if len(sek) >= 2: teile, woher = {f"gps{k}": v for k, v in sek.items()}, "GPS-Sektoren der eigenen Fotos (kein Seiten-Teil mit >= 2 Teilen)"
        elif eig: teile, woher = {"alle": eig}, "eigene Fotos ohne Teilung (Durchfahrt nur ueber den Bogen erkennbar)"
    if not teile: print("FEHLER: keine Referenzfotos (weder --teile noch eigene Fotos)"); return 2
    s = VS._sift(2048); R_teile = {}
    for k, L in teile.items():
        R = VS.sift_ref(auswahl(L, a.ref_je_teil))
        if R: R_teile[k] = R
    ref_sig = hashlib.sha1(json.dumps(sorted((str(k), [x[0] for x in R]) for k, R in R_teile.items()) + [a.min_inlier, a.raster, a.fein, RASTER_VERSION]).encode()).hexdigest()[:12]
    print(f"Referenz [{woher}]: " + ", ".join(f"Teil {k}: {len(R)} von {len(teile[k])} Fotos" for k, R in R_teile.items()) + f" (GPU {VS.DEV}, {time.time() - t0:.0f} s)", flush=True)
    # Kandidaten
    name = obj.get("name", ""); ort = obj.get("ort", ""); kand = {}
    if a.nur: kand = {c: dict(id=c, dauer=None, titel="", anfrage="--nur", rang=i) for i, c in enumerate(a.nur)}
    else:
        r = None
        for i, q in enumerate(a.anfragen or anfragen(name, ort)):
            r = subprocess.run(["yt-dlp", "--no-cache-dir", "--flat-playlist", "--print", "%(id)s|%(duration)s|%(title)s", f"ytsearch{a.suchen}:{q}"], capture_output=True, text=True, timeout=300)
            for j, ln in enumerate(r.stdout.splitlines()):
                p = ln.split("|", 2)
                if len(p) == 3 and p[0] in kand: kand[p[0]]["n_anfragen"] = kand[p[0]].get("n_anfragen", 1) + 1      # von mehreren Anfragen gefunden = passender
                if len(p) == 3 and p[0] not in kand:
                    try: du = float(p[1])
                    except ValueError: du = None
                    kand[p[0]] = dict(id=p[0], dauer=du, titel=p[2], anfrage=q, rang=i, platz=j)
        if not kand: print(f"FEHLER: Videosuche ohne Kandidaten (kein Netz?) {(r.stderr if r else '')[-200:]}"); return 3
    liste = list(kand.values()) if a.nur else kandidaten_ordnen(list(kand.values()), name, a.max_clips, a.max_s)
    print(f"{len(kand)} Kandidaten, {len(liste)} werden gerastert ({time.time() - t0:.0f} s): " + " | ".join(f"{c['id']} {c.get('dauer')} s {str(c.get('titel'))[:40]!r}" for c in liste), flush=True)
    erg = []; geprueft = {}; n_dl_fehler = 0
    for c in liste:
        rj = os.path.join(a.aus, f"raster_{c['id']}.json"); alt = json.load(open(rj)) if os.path.isfile(rj) else {}
        if alt.get("ref_sig") == ref_sig: RL, HL, info = alt["raster"], alt["hell"], alt.get("info", "")
        else:
            h = 360 if (c.get("dauer") or 0) > 600 else 480; vd = os.path.join(a.aus, "vorschau", c["id"]); v, info = laden(c["id"], vd, h)
            if not v: c["status"] = "Vorschau-Download gescheitert: " + info; c["quelle_gesperrt"] = info.startswith(GESPERRT); erg.append(c); n_dl_fehler += 1; shutil.rmtree(vd, ignore_errors=True); print(f"  {c['id']}: {c['status'][:160]}", flush=True); continue
            RL, HL = grobraster(v, R_teile, s, a.min_inlier, a.raster)            # grob (Standard 5 s), dann um Treffer im Abstand --fein verfeinern (30-min-Videos sparsam)
            fz = feinzeiten(RL, a.min_inlier, a.fein) if a.fein > 0 else []
            if fz: RL = sorted(RL + grobraster(v, R_teile, s, a.min_inlier, a.raster, zeiten=fz)[0], key=lambda r: r["t"])
            shutil.rmtree(vd, ignore_errors=True)
            json.dump(dict(ref_sig=ref_sig, id=c["id"], info=info, raster=RL, hell=HL), open(rj, "w"))
        df = durchfahrten(RL, HL, a.min_inlier, a.max_luecke, nach_max=a.nach_max, max_bogen_s=a.max_bogen)
        je = {}
        for r_ in RL:
            for k, n in r_["treffer"].items():
                if n >= a.min_inlier: je.setdefault(k, []).append(n)
        c.update(status="gerastert", vorschau=info, raster_bilder=len(RL), treffer_je_teil={k: dict(bilder=len(v), max_inlier=max(v)) for k, v in je.items()}, durchfahrten=df)
        print(f"  {c['id']} ({c.get('dauer')} s) {c.get('titel', '')[:50]!r}: Treffer je Teil {dict((k, len(v)) for k, v in je.items())}, Durchfahrten "
              + ("; ".join(f"{d['art']} {d['t0']}-{d['t1']} s Teile {d['teile']}" for d in df) or "keine") + f"  ({time.time() - t0:.0f} s)", flush=True)
        if not a.nur_grob:
            for d in df:
                ab = os.path.join(a.aus, f"{MARKE}{c['id']}_{int(d['t0']):05d}")
                man_alt = json.load(open(os.path.join(ab, "manifest.json"))) if os.path.isfile(os.path.join(ab, "manifest.json")) else {}
                if man_alt.get("abschnitt") == [d["t0"], d["t1"]] and man_alt.get("dichte_version") == DICHTE_VERSION:
                    man = json.load(open(os.path.join(ab, "manifest.json"))); d.update(ordner=ab, bilder=len(man["frames"]), wiederverwendet=True)
                else:
                    # Abschnittsvideo (<= --hoehe) wird BEHALTEN (22.11.: geloeschte Abschnitte konnten unter der Bot-Sperre nicht dichter nachgezogen werden);
                    # liegt es schon lesbar da (gleicher Abschnitt), wird nicht neu geladen
                    vd = os.path.join(a.aus, "abschnitt", f"{c['id']}_{int(d['t0'])}"); lok = [p_ for p_ in glob.glob(os.path.join(vd, "v.*")) if video_ok(p_)[0]]
                    if lok and man_alt.get("abschnitt") == [d["t0"], d["t1"]]: v, info = lok[0], man_alt.get("video", "lokal") + " (lokal)"
                    else: v, info = laden(c["id"], vd, a.hoehe, (d["t0"], d["t1"]))
                    if not v: d["fehler"] = "Abschnitt-Download gescheitert: " + info; d["quelle_gesperrt"] = info.startswith(GESPERRT); n_dl_fehler += 1; print(f"    Abschnitt {d['t0']}-{d['t1']} s: {info[:140]}", flush=True); continue
                    if os.path.isdir(ab): shutil.rmtree(ab)
                    fr, st = dicht_ablegen(v, ab, a.ueberlapp, a.max_bilder, t_versatz=d["t0"])
                    man = dict(quelle=f"https://youtu.be/{c['id']}", clip=c["id"], titel=c.get("titel"), abschnitt=[d["t0"], d["t1"]], art=d["art"], teile=d["teile"], beleg=d["beleg"],
                               video=info, video_datei=os.path.abspath(v), dichte_version=DICHTE_VERSION, ueberlapp_ziel=a.ueberlapp, lizenz=LIZENZ, zeit_hinweis="t = Abschnittsbeginn + Bildzeit (+- naechstes Schluesselbild des Downloads)", **st, frames=fr)
                    json.dump(man, open(os.path.join(ab, "manifest.json"), "w"), indent=1, ensure_ascii=False); d.update(ordner=ab, bilder=len(fr), **{k: st[k] for k in ("fluss_median_px", "gekappt") if k in st})
                    print(f"    Abschnitt {d['t0']}-{d['t1']} s: {len(fr)} Brueckenbilder ({info}, Fluss-Median {st.get('fluss_median_px')} px/Bild) -> {ab}", flush=True)
                fr_ = json.load(open(os.path.join(ab, "manifest.json")))["frames"]
                if len(fr_) < a.min_folge:        # 22.11.2026 wyzOTzUZXyU: Souvenir-Modell auf weissem Grund traf beide Teile ohne Kamerabewegung (2 Bilder) - keine Folge, keine Bruecke
                    d["verworfen"] = f"nur {len(fr_)} Bilder (< {a.min_folge}): keine Bildfolge (ruhende Kamera/Modell auf Drehteller), nicht eingefuegt"; print(f"    VERWORFEN: {d['verworfen']}", flush=True); continue
                for f in fr_:
                    geprueft[os.path.join(ab, f["file"])] = dict(inlier=a.min_inlier, foto=None, bruecke=c["id"], t=f["t"], hinweis="Brueckenbild (Bildfolge durch das Bauwerk, video_bruecke.py) - Beleg ist die Folge, nicht ein Einzeltreffer")
        erg.append(c)
        json.dump(dict(objekt=op, referenz={str(k): [x[0] for x in R] for k, R in R_teile.items()}, referenz_herkunft=woher, lizenz=LIZENZ, parameter=vars(a), clips=erg), open(os.path.join(a.aus, "video_bruecke.json"), "w"), indent=1, ensure_ascii=False)
    n_df = sum(len(c.get("durchfahrten", [])) for c in erg)
    n_sp = sum(1 for c in erg if c.get("quelle_gesperrt")) + sum(1 for c in erg for d in c.get("durchfahrten", []) if d.get("quelle_gesperrt"))
    json.dump(dict(objekt=op, referenz={str(k): [x[0] for x in R] for k, R in R_teile.items()}, referenz_herkunft=woher, lizenz=LIZENZ, parameter=vars(a), clips=erg, durchfahrten=n_df,
                   brueckenbilder=len(geprueft), quelle_gesperrt=n_sp, sekunden=round(time.time() - t0)), open(os.path.join(a.aus, "video_bruecke.json"), "w"), indent=1, ensure_ascii=False)
    json.dump(dict(objekt=op, min_inlier=a.min_inlier, lizenz=LIZENZ, quelle="tools/video_bruecke.py", treffer=len(geprueft), bilder=geprueft), open(os.path.join(a.aus, "bruecke_geprueft.json"), "w"), indent=1, ensure_ascii=False)
    print(f"ERGEBNIS video_bruecke: {len(erg)} Clips gerastert, {n_df} Durchfahrt(en), {len(geprueft)} Brueckenbilder -> {a.aus}/bruecke_geprueft.json ({time.time() - t0:.0f} s)", flush=True)
    if n_sp: print(f"WARNUNG {GESPERRT}: {n_sp} Abruf(e) von der Quelle gesperrt (Bot-Pruefung/429) - kein Befund 'kein Treffer', spaeter wiederholen (Raster/Abschnitte bleiben zwischengespeichert)")
    if erg and all(c.get("quelle_gesperrt") for c in erg): print(f"FEHLER {GESPERRT}: jeder Abruf gesperrt"); return 4
    if erg and all(str(c.get("status", "")).startswith("Vorschau-Download gescheitert") for c in erg): print("FEHLER: alle Vorschau-Downloads gescheitert"); return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
