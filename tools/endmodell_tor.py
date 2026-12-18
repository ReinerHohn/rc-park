#!/usr/bin/env python3
"""endmodell_tor.py - FOTO-TOR AM FERTIGEN MODELL je automatisch abgeleiteter Bauteilzone (28.11.2026).
Anlass (Audit 28.11.): das Foto-Tor der Kette (Stufe fototor: foto_diff/foto_tor_bezug) laeuft VOR der Stufe bauplan, in der Wolkendach, Wolkenkoerper,
Baender und kasten0 entstehen; das Bestand-Tor kennt nur die Zonen aus neben_details (Vorbau, Uhr, Fenster, Bogen) - Hauptdach, Traufe, Kaesten, Treppenturm
hatten KEINE Zone. Folge: das Dach als glatte Pyramide mit Wolkenscheiben blieb unentdeckt ('gleich').
Verwandt: tools/bestand_tor.py (Messung/Urteil/Zuschnitt wiederverwendet), tools/vorbau_fototor.py (Sollwert Praezision 0,5), tools/quellen_waechter.py (Quelle je Element).
Vorlaeufer: tools/bestand_tor.py (Zonen nur aus neben_details), Stufe fototor (ganzes Modell, vor dem Bauplan).

ZONEN AUTOMATISCH AUS DEM MODELL (nie von Hand ergaenzen):
  audit/koerper_auto.json  jeder angenommene Haufen: rund mit Kreis -> Rundzone (Treppenturm), kasten mit Rahmen o/d/n -> Kastenzone, sonst Achsenkasten 'kasten'.
  elemente.json            jedes Element mit Hoehenbereich: Schluessel z0/z1, z_unten/z_oben, umgang_z0/z1, eck_z0/z1, traufe..hoehe (Dach), Text 'z A..B' / 'z A-B'
                           / 'ab z A' (bis Modelloberkante). Mit Fassaden-Id fNN (fassaden.json Rahmen) -> Wandzone (u-Bereich aus u0/u1 oder der Fassade),
                           sonst waagerechte Scheibe ueber den ganzen Modellgrundriss (Dachflaeche, Traufe, Umgang, Band ohne Wand).
  Name = Art + Lage (gerundet), damit dieselbe Stelle im naechsten Lauf dieselbe Zone ist; Zone + Fotosatz werden im Bestand eingefroren (wie bestand_tor).
MESSUNG: tools/teil_fotoform.py (GPU) je Zone und Foto, Zuschnitt aus dem FERTIGEN STL (konvergenz.teile_schreiben).
URTEIL je Zone (rot = eine der Bedingungen):
  NICHT BELEGT  Median-Praezision < --praez_min (Standard 0,5 = Sollwert tools/vorbau_fototor.py: mehr als die Haelfte der gebauten Kanten liegt auf Fotokanten)
  RUECKSCHRITT  gepaarte Foto-F1 gegen den eigenen Bestand modelle/<objekt>/bestand/endmodell_tor.json (bestand_tor.urteil, Rauschen statt fester Schwelle)
  < --min_fotos beurteilbare Fotos = 'kein Urteil' (gelb, nicht rot).
  29.11.2026 RECHNUNG = tools/rueckprojektion.py (DIE EINE Rueckprojektion): nur gute Fotos (nah+scharf, >= 3 Blickrichtungen), je Foto fehlt/erfunden,
  Toleranz aus der Foto-Streuung, Befunde je Zone (fehlt/erfunden/zu klein/zu gross/verschlechtert). Feld 'verschlechtert' = NUR gepaarter Rueckschritt gegen
  den Bestand -> tools/merge_sperre.sh sperrt darauf STRENG (unabhaengig vom Modus); absolute Befunde -> audit/naechste_runde.json (abdeckung_bauteile).
  Bestand speichert seit 29.11. auch praez/recall je Foto ('pr') -> Feld bestand_richtung (+ = mehr fehlt / mehr erfunden als im Bestand).
MODUS: melden (Standard; rc 0, Zeilen 'ENDMODELL ROT: ...') | streng (rc 5 bei Rot) - Standard aus RCPARK_ENDTOR_MODUS; 'streng' erst nach Nutzerfreigabe.
Bestand fortschreiben nur, wenn keine Zone rot und alle beurteilten >= Bestand.
Aufruf (GPU, venv-seg): endmodell_tor.py modelle/<objekt>/objekt.json [--daten D] [--stl S] [--messung M.json (Tests, statt GPU)] [--nur_zonen (Zonenliste, ohne Messung)]
rc: 0 = gruen / melden, 2 = kein Urteil (keine Zone oder keine Messung), 5 = rot im Modus streng, 1 = Absturz.
"""
import os as _os
if __name__ == "__main__": _os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # 04.12.2026 (Thread-Ueberbuchung, wie 03.12. LZ1/KET37): OpenBLAS startet sonst 28 spinnende Faeden je Prozess; Kinder erben. Vor numpy setzen.
import sys, os, re, json, argparse, tempfile, time
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(HIER); sys.path.insert(0, HIER)
import bestand_tor as BT

RC_ROT = 5
RX_BEREICH = re.compile(r"\bz\s*(-?\d+(?:[.,]\d+)?)\s*(?:\.\.|-|bis)\s*(-?\d+(?:[.,]\d+)?)")
RX_AB = re.compile(r"\bab z\s*(-?\d+(?:[.,]\d+)?)")
RX_Z_TEXT = re.compile(r"\bz\s*(-?\d+(?:[.,]\d+)?)")   # jede Hoehenangabe 'z 48.41' im Elementtext (Teilhoehen eines Sammelelements)
Z_TEXT_RAND = 0.1        # m: Teilhoehe zaehlt erst, wenn sie den ersten Bereich um > 0,1 m verlaesst (Rundung '3.78' gegen Schluessel 3.783 = gleich; wie U_RAND)
RX_U = re.compile(r"\bu\s*(-?\d+(?:[.,]\d+)?)\s*(?:\.\.|-|bis)\s*(-?\d+(?:[.,]\d+)?)")   # 05.12.2026 (TOR88): 'u 0.93..1.14' im Elementtext
U_RAND = 0.1     # m um den u-Bereich aus dem Elementtext (Gewaende-/Laibungskante im Bild, Kamerafehler ~1 dm; gleicher Rand wie FENSTER_RAND)
RX_FASSADE = re.compile(r"\b(f\d\d)\b")
Z_PAARE = (("z0", "z1"), ("z_unten", "z_oben"), ("umgang_z0", "umgang_z1"), ("eck_z0", "eck_z1"), ("traufe", "hoehe"))


def _f(x): return float(str(x).replace(",", "."))


def _dm(z): return f"{round(z * 10):d}"                                    # Dezimeter im Zonennamen (kein Punkt: Name = STL-Dateiname)


def _art(text):
    w = re.sub(r"[^a-z0-9]+", "_", (text or "teil").split(":")[0].split("(")[0].strip().lower()).strip("_")
    return w.split("_")[0] or "teil"


def scheibe(bbox, z0, z1, rand=0.5):
    """Waagerechte Scheibe ueber den ganzen Grundriss (bbox = (xmin, ymin, xmax, ymax)) als Kastengeometrie im Format von konvergenz/neben_details."""
    x0, y0, x1, y1 = bbox
    return dict(art="fassade", o=[x0 - rand, y0 - rand], d=[1.0, 0.0], n=[0.0, 1.0], u0=0.0, u1=x1 - x0 + 2 * rand, w0=0.0, w1=y1 - y0 + 2 * rand, z0=float(z0), z1=float(z1))


def achsenkasten(k, rand=0.2):
    x0, y0, z0, x1, y1, z1 = map(float, k)
    return dict(art="fassade", o=[x0 - rand, y0 - rand], d=[1.0, 0.0], n=[0.0, 1.0], u0=0.0, u1=x1 - x0 + 2 * rand, w0=0.0, w1=y1 - y0 + 2 * rand, z0=z0 - rand, z1=z1 + rand)


def element_bereich(e, ztop):
    """Hoehenbereich eines elemente.json-Eintrags (Schluessel vor Text) -> (z0, z1) oder None."""
    for a, b in Z_PAARE:
        if isinstance(e.get(a), (int, float)) and isinstance(e.get(b), (int, float)) and e[b] > e[a]: return float(e[a]), float(e[b])
    t = str(e.get("element") or "")
    m = RX_BEREICH.search(t)
    if m and _f(m.group(2)) > _f(m.group(1)):
        # 17.12.2026 P-W (Finder-Luecke Laterne): ein SAMMELELEMENT nennt mehrere Teilhoehen ('Pfosten z 46.01..47.91, Krempe z 48.41, ... Nadel bis z 52.81') - der
        # erste Bereich allein liess Krempe/Haube/Knauf/Nadel ohne Messzone (still gruen, Abdeckung 'laterne_z460-479'); ebenso Kegeldach 'Traufe z 11.90 ... z 14.0-15.2'.
        # Bereich = alle z-Angaben des Textes (min..max); Rundungsabweichung <= Z_TEXT_RAND bleibt beim ersten Bereich (Name/Zone unveraendert).
        z0, z1 = _f(m.group(1)), _f(m.group(2)); zz = [_f(x) for x in RX_Z_TEXT.findall(t)]
        if zz and (min(zz) < z0 - Z_TEXT_RAND or max(zz) > z1 + Z_TEXT_RAND): return min(zz + [z0]), max(zz + [z1])
        return z0, z1
    m = RX_AB.search(t)
    if m and ztop > _f(m.group(1)): return _f(m.group(1)), float(ztop)
    return element_z_teile(e)


Z_GROESSE = ("d_aussen", "durchmesser", "hoehe")   # Groesse um mitte_z (Kreis-/Scheibenbauteile); 'hoehe' nur hier, als Paar mit 'traufe' in Z_PAARE


def element_z_teile(e):
    """16.12.2026 (KET196, Kurzkette kurz_20261216_004625: Uhr f00/f01 und Tordurchfahrt f01 im Finder 'ungeprueft', weil weder Schluesselpaar noch
    'z a-b' im Text - die Erzeuger schreiben die Hoehe als BAUTEILGRENZEN in ihre eigenen Masse). Wie element_u_teile fuer u: Hoehenbereich aus den
    Massen, mit denen das Bauteil GEBAUT wird (keine neue Quelle, nur gelesen):
      - mitte_z +- halbe Groesse (d_aussen | durchmesser | hoehe)    - Zifferblatt/Scheibe (uhr_punkte -> bauteile.zifferblatt_*)
      - kreis {mitte [x, y, z], r}: mitte z +- r                       - Kreisbauteil im Modellrahmen
      - scheitel (+ unten, sonst 0 wie bauteile.oeffnungen: x.get('unten', 0.0)) - Bogen-/Toroeffnung (oeffnungen_bogen)
    Vereinigung aller Treffer. -> (z0, z1) oder None (dann bleibt das Element UNGEPRUEFT ROT 'kein Hoehenbereich')."""
    I = []
    d_ = next((float(e[k]) for k in Z_GROESSE if _zahl(e.get(k)) and e[k] > 0), 0.0)
    if _zahl(e.get("mitte_z")) and d_ > 0: I.append((e["mitte_z"] - d_ / 2, e["mitte_z"] + d_ / 2))
    kr = e.get("kreis")
    if isinstance(kr, dict) and isinstance(kr.get("mitte"), list) and len(kr["mitte"]) == 3 and _zahl(kr["mitte"][2]) and _zahl(kr.get("r")) and kr["r"] > 0:
        I.append((kr["mitte"][2] - kr["r"], kr["mitte"][2] + kr["r"]))
    if _zahl(e.get("scheitel")):
        un = float(e["unten"]) if _zahl(e.get("unten")) else 0.0
        if e["scheitel"] > un: I.append((un, float(e["scheitel"])))
    if not I: return None
    return float(min(a for a, _ in I)), float(max(b for _, b in I))


FENSTER_RAND = 0.1     # m um den Fensterkasten (Gewaende-/Laibungskante im Bild, Kamerafehler ~1 dm wie abdeckung_bauteile RAND_R/3)
FENSTER_W = (-0.15, 0.3)  # m: Laibung bis Tiefe + 0,15 m hinter der Wandebene, Sohlbank/Gewaende bis 0,3 m davor


def fenster_teile(od, rand=FENSTER_RAND):
    """SEHEN FUER JEDES FEATURE (30.11.2026, Befund 1130a: Fenster/Schlitze hatten keine Messzone, der Bestandsschutz in schlitze_wandbild landete bei 'kein Urteil'):
    jedes GEBAUTE Fenster der Kette (audit/fenster_bau.json, <fid>.fenster[] mit u0/u1/z0/z1 im Wandrahmen o/d/n) -> Wandkasten-Zone.
    -> [dict(name, geo, fassade, kasten {u0,u1,z0,z1} = Fensterkasten ohne Rand, herkunft)]. Gleiche Liste fuer endmodell_tor (Zone) und abdeckung_bauteile (Bauteil)."""
    p = os.path.join(od, "audit", "fenster_bau.json")
    try: J = json.load(open(p))
    except Exception: return []
    out = []
    for fid, F in sorted((J or {}).items()):
        if not isinstance(F, dict) or not all(k in F for k in ("o", "d", "n")): continue
        for i, e in enumerate(F.get("fenster") or []):
            try: u0, u1, z0, z1 = (float(e[k]) for k in ("u0", "u1", "z0", "z1"))
            except (KeyError, TypeError, ValueError): continue
            if u1 <= u0 or z1 <= z0: continue
            t = float(e.get("tiefe") or 0.12) if isinstance(e.get("tiefe"), (int, float)) else 0.12
            geo = dict(art="fassade", o=list(map(float, F["o"][:2])), d=list(map(float, F["d"][:2])), n=list(map(float, F["n"][:2])), u0=u0 - rand, u1=u1 + rand,
                       w0=FENSTER_W[0] - t, w1=FENSTER_W[1], z0=z0 - rand, z1=z1 + rand)
            out.append(dict(name=f"fenster_{fid}_u{_dm((u0 + u1) / 2)}_z{_dm(z0)}-{_dm(z1)}", geo=geo, fassade=fid, kasten=dict(u0=u0, u1=u1, z0=z0, z1=z1),
                            herkunft=f"fenster_bau.json {fid}#{i}: {str(e.get('quelle') or '')[:60]}"))
    return out


RUND_ZELLE = 0.1        # m Raster der Achsen-Stimmen (Achse auf 1 dm, wie die Zonennamen)
RUND_TOL = 0.08         # Anteil von r: Schnittpunkt gilt als Kreispunkt, wenn |Abstand zur Achse - r| < max(RUND_TOL_MIN, RUND_TOL x r)
RUND_TOL_MIN = 0.05     # m (Facetten eines 8-Ecks r 1,2: Sehnenmitte 0,09 r innen -> mit 0,08 r + Stimmenraster noch Kreis)
RUND_BOGEN_MIN = 0.5    # Anteil der 36 Winkelsektoren mit Kreispunkten: freistehend 1,0, Ecktuermchen an der Wand 0,58-0,94 (Martinstor), ebene Wand < 0,2
RUND_HOEHEN = (0.25, 0.5, 0.75)   # Schnitthoehen im Band (Anteil von z0..z1); eine Hoehe mit Kreis reicht (Gesims/Arkade nur in einem Teil des Bands)


def rund_achsen(T, z0, z1, r, zelle=RUND_ZELLE, bogen_min=RUND_BOGEN_MIN):
    """03.12.2026 (Befund Nachtlauf: Martinstor/Kaufhaus 0 Zonen, Rueckfall auf elemente.json): ACHSEN eines Rundbauteils mit bekanntem Radius r im
    Hoehenbereich z0..z1 aus dem GEBAUTEN STL (T = Dreiecke in m, (n,3,3)) - elemente.json nennt Radius und Hoehe ('Ecktuermchen Band gesims r 1,17'),
    aber keine Lage. Waagrechte Schnitte (RUND_HOEHEN), jeder Schnittpunkt stimmt mit seiner Flaechennormale fuer eine Achse r nach innen
    (Hough mit festem Radius); Kandidaten = staerkste Rasterzellen, Kreis nur, wenn die Kreispunkte >= bogen_min der Winkelsektoren belegen (ebene Wand
    stimmt fuer eine Gerade von Achsen, belegt aber nur wenige Sektoren). Nur Messzonen, keine Gestalt. -> [(x, y, bogen)], Abstand untereinander > r."""
    T = np.asarray(T, float); out = {}
    if not len(T) or r <= 0: return []
    N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); N2 = N[:, :2]; nn = np.linalg.norm(N2, axis=1); L_ = np.linalg.norm(N, axis=1) + 1e-12
    steil = nn / L_ > 0.3                                                       # Flaeche mit waagrechter Normale (Mantel), keine Deckel
    for f in RUND_HOEHEN:
        z = z0 + f * (z1 - z0); zt = T[:, :, 2]
        s = steil & (zt.min(1) < z) & (zt.max(1) > z)
        if not s.any(): continue
        P_ = []; Nn = []
        for t, n2 in zip(T[s], N2[s] / nn[s, None]):                                # Schnittstrecke Dreieck/Ebene z -> Punkte alle 5 cm
            q = []
            for i in range(3):
                a, b = t[i], t[(i + 1) % 3]
                if (a[2] - z) * (b[2] - z) < 0: q.append(a[:2] + (b[:2] - a[:2]) * (z - a[2]) / (b[2] - a[2]))
            if len(q) < 2: continue
            k = max(1, int(np.ceil(np.linalg.norm(q[1] - q[0]) / 0.05)))
            for u in (np.arange(k) + 0.5) / k: P_.append(q[0] + u * (q[1] - q[0])); Nn.append(n2)
        if len(P_) < 10: continue
        P = np.array(P_); Nn = np.array(Nn)
        ij = np.round((P - Nn * r) / zelle).astype(int); keys, cnt = np.unique(ij, axis=0, return_counts=True)
        tol = max(RUND_TOL_MIN, RUND_TOL * r)
        for c in keys[np.argsort(-cnt)[:60]] * zelle:
            d = np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]); m = np.abs(d - r) < tol
            if m.sum() < 10: continue
            w = np.arctan2(P[m, 1] - c[1], P[m, 0] - c[0]); bogen = len(np.unique(np.floor((w + np.pi) / (2 * np.pi) * 36).astype(int) % 36)) / 36.0
            if bogen >= bogen_min:
                k_ = (round(float(c[0]), 1), round(float(c[1]), 1)); out[k_] = max(out.get(k_, 0.0), bogen)
    acc = []
    for c, b in sorted(out.items(), key=lambda kv: (-kv[1], kv[0])):                 # staerkster Bogen zuerst, Nachbarn innerhalb r = derselbe Kreis
        if all(np.hypot(c[0] - x, c[1] - y) > r for x, y, _ in acc): acc.append((c[0], c[1], round(b, 2)))
    return acc


RX_XY = re.compile(r"\bx\s*(-?\d+(?:[.,]\d+)?)\s*y\s*(-?\d+(?:[.,]\d+)?)")   # 'bei x 1.48 y 22.81' im Elementtext (wie abdeckung_bauteile.RX_XY)
LAGE_SCHEIBE = "grundriss_scheibe"   # Zone ohne Lage im Grundriss (ganzer Modellgrundriss im z-Band) - Verwender reihen sie hinter verortete Zonen


def koerper_bezug(e, kreise):
    """06.12.2026 (AF-KEGELDACH, Lauf main1206d Fleck #3: Kegeldach-Element bekam eine Grundriss-Scheibe, der Finder beschriftete einen Fleck 9 m daneben
    an der Suedwand damit): beschreibt ein elemente.json-Eintrag einen gezonten Koerper? kreise = {id: geo-oder-None} der angenommenen koerper_auto-Haufen.
    Reihenfolge: Koerper-Id im Elementtext -> gestalt_quelle.haufen -> 'x X y Y' im Text liegt im Kreis (r) eines Rundkoerpers. -> Koerper-Id oder None."""
    t = str(e.get("element") or "")
    ids = set(re.findall(r"\b([a-z]+\d+)\b", t)) & set(kreise)
    if ids: return sorted(ids)[0]
    gq = e.get("gestalt_quelle") if isinstance(e.get("gestalt_quelle"), dict) else {}
    if str(gq.get("haufen") or "") in kreise: return str(gq["haufen"])
    m = RX_XY.search(t)
    if m:
        x, y = _f(m.group(1)), _f(m.group(2))
        for kid, g in kreise.items():
            if g and g.get("art") == "rund" and np.hypot(x - g["achse"][0], y - g["achse"][1]) <= g["r"]: return kid
    return None


U_FALLBACK = "fassade_ganz"       # Zone = ganzes Wandband (11,8 m am Schwabentor f03), nicht der Teil, den das Element meint - sichtbar im Bericht (u_quelle)


def element_u_bereich(e, F):
    """05.12.2026 (TOR88: Fenster-Schlitz 'f03 u 0.93..1.14 z 28.79..31.04' wurde als ganzes Wandband f03 (u -5,1..6,7 = 11,8 m) gemessen, das Urteil haengte an einem von 4 Fotos;
    endmodell_tor las den u-Bereich nur aus den Feldern u0/u1, nicht aus dem Elementtext). Reihenfolge: Felder u0/u1 -> Text 'u A..B' (+ U_RAND) -> Fallback ganze Fassade.
    -> (u0, u1, quelle) mit quelle 'feld' | 'text' | U_FALLBACK; der Fallback wird im Bericht gemeldet (nie still)."""
    if isinstance(e.get("u0"), (int, float)) and isinstance(e.get("u1"), (int, float)) and e["u1"] > e["u0"]: return float(e["u0"]), float(e["u1"]), "feld"
    m = RX_U.search(str(e.get("element") or ""))
    if m and _f(m.group(2)) > _f(m.group(1)): return _f(m.group(1)) - U_RAND, _f(m.group(2)) + U_RAND, "text"
    t_ = element_u_teile(e, F)                                                # 09.12.2026 G5: Lage der Teile vor dem Ganzwand-Fallback
    if t_: return t_[0], t_[1], "teile"
    u = F.get("u") or [-50, 50]; return float(u[0]), float(u[1]), U_FALLBACK


def _zahl(x): return isinstance(x, (int, float)) and not isinstance(x, bool) and np.isfinite(x)


def element_u_teile(e, F):
    """09.12.2026 (Planschritt G5, Kurzkette kurz_20261209_213122): u-Bereich aus der LAGE DER TEILE, die der Erzeuger ins Element schreibt - sonst fiel jedes Element
    ohne Felder u0/u1 / Text 'u A..B' auf die ganze Fassadenbreite (alle 13 Ortstein-Kanten, Uhr, Vorbau, Sohlbank, Balkenkopf); die Eckstreifen-Zone deckte so die
    ganze Wand und stahl im Finder die Beschriftung (Georgsbild-Malerei, Uhr, Fensternische als 'ortsteine_*'). Gelesen wird (Vereinigung aller Treffer, + U_RAND):
      - Teile mit u0/u1 (Feld ist dict oder Liste von dicts: kasten, masse ...),
      - Eckteile mit u_ecke + b: Streifen von der Ecke zur Wandmitte (Richtung aus fassaden.json u), um die Ecke um vorsprung_m verlaengert,
      - mitte_u +- halber Durchmesser/Breite (d_aussen | durchmesser | breite),
      - Reihe: Liste u + Liste teilung (Positionen = erstes u + Summe der Teilungen), +- halbe breite.
    -> (u0, u1) oder None (keine Teil-Lage: Aufrufer meldet den Fallback)."""
    I = []; mitte = 0.5 * sum(F.get("u") or [0.0, 0.0])
    vor = float(e["vorsprung_m"]) if _zahl(e.get("vorsprung_m")) else 0.0
    for v in e.values():
        for p in ([v] if isinstance(v, dict) else [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []):
            if _zahl(p.get("u0")) and _zahl(p.get("u1")) and p["u1"] > p["u0"]: I.append((float(p["u0"]), float(p["u1"])))
            elif _zahl(p.get("u_ecke")) and _zahl(p.get("b")) and p["b"] > 0:
                r = 1.0 if mitte >= p["u_ecke"] else -1.0; a, b = p["u_ecke"] - r * vor, p["u_ecke"] + r * p["b"]; I.append((min(a, b), max(a, b)))
    d_ = next((float(e[k]) for k in ("d_aussen", "durchmesser", "breite") if _zahl(e.get(k)) and e[k] > 0), 0.0)
    if _zahl(e.get("mitte_u")): I.append((e["mitte_u"] - d_ / 2, e["mitte_u"] + d_ / 2))
    U = e.get("u") if isinstance(e.get("u"), list) else []
    if U and all(_zahl(x) for x in U):
        T = [x for x in (e.get("teilung") or []) if _zahl(x)] if isinstance(e.get("teilung"), list) else []
        P = list(U) + list(U[0] + np.cumsum(T)) if T else list(U); I.append((min(P) - d_ / 2, max(P) + d_ / 2))
    if not I: return None
    return min(a for a, _ in I) - U_RAND, max(b for _, b in I) + U_RAND


def zonen_ableiten(od, daten, bbox, ztop, min_hoehe=0.1, max_anteil=0.5, stl_dreiecke=None, luecken=None):
    """-> {zone: dict(geo, fassade, herkunft)} aus koerper_auto.json + elemente.json (siehe Kopf). bbox/ztop = Grundriss/Oberkante des fertigen Modells.
    Nicht als Zone: Bereiche hoeher als max_anteil x Modellhoehe (ganze Wand/ganzes Gebaeude = Stufe fototor) und Elemente, die einen schon gezonten
    Koerper (band0, kasten0, rund0 ...) nur beschreiben (der Koerperkasten ist genauer).
    03.12.2026 stl_dreiecke (Dreiecke des gebauten STL in m; Standard None = Verhalten wie bisher): Element ohne Fassade mit Radius (r bzw. durchmesser/2)
    -> je im STL gefundener Achse (rund_achsen) eine Rundzone statt der Grundriss-Scheibe (Ecktuermchen-Band: Kante am Bauteil statt Schnitt durch den Turm);
    keine Achse gefunden -> Scheibe wie bisher.
    05.12.2026 luecken (Liste oder None): jeder nicht verworfene elemente.json-Eintrag, der KEINE eigene Zone bekommt und keinen gezonten Koerper beschreibt,
    wird als dict(index, element, eintrag, grund) angehaengt (kein Hoehenbereich, zu niedrig/zu hoch, Zonenname schon vergeben) - Verwender
    (abweichungsfinder.abdeckung) fuehren ihn als UNGEPRUEFT ROT statt still zu verlieren (Lauf abw_neu: Uhr ohne z-Schluessel fehlte)."""
    out = {}; koerper_ids = {}
    FA = {}
    fj = os.path.join(daten or "", "fassade", "fassaden.json")
    if daten and os.path.exists(fj):
        for F in json.load(open(fj)).get("fassaden") or []:
            if F.get("id") and all(k in F for k in ("o", "d", "n")): FA[F["id"]] = F
    def dazu(nm, geo, fas, herkunft, kasten=None, u_quelle=None):
        """-> None (Zone angelegt) oder Grund, warum nicht."""
        h_ = geo["z1"] - geo["z0"]
        if h_ < min_hoehe: return f"Hoehe {h_:.2f} m < min_hoehe {min_hoehe} m"
        if h_ > max_anteil * max(ztop, 1e-6): return f"Hoehe {h_:.1f} m > {max_anteil:.0%} der Modellhoehe {ztop:.1f} m (ganze Wand = Stufe fototor)"
        nm = re.sub(r"[^a-z0-9_-]+", "_", nm.lower())
        if nm in out: return f"Zonenname {nm} schon vergeben ({out[nm]['herkunft']})"
        out[nm] = dict(geo=geo, fassade=fas, herkunft=herkunft, **({"kasten": kasten} if kasten else {}), **({"u_quelle": u_quelle} if u_quelle else {}))
        return None
    def luecke(i, e, grund):
        if luecken is not None: luecken.append(dict(index=i, element=str(e.get("element") or ""), eintrag=e, grund=grund))
    kp = os.path.join(od, "audit", "koerper_auto.json")
    if os.path.exists(kp):
        for h in json.load(open(kp)).get("haufen") or []:
            if not h.get("angenommen") or not h.get("kasten"): continue
            k = h["kasten"]; fo = h.get("form") or "koerper"; kr = h.get("kreis") or {}; ma = h.get("mass") or {}
            if kr.get("r"):
                geo = dict(art="rund", achse=[float(kr["x"]), float(kr["y"])], r=float(kr["r"]), z0=float(k[2]), z1=float(k[5]))
            elif all(q in ma for q in ("o", "d", "n", "u0", "u1", "w0", "w1", "z0", "z1")):
                geo = dict(art="fassade", **{q: (list(map(float, ma[q])) if isinstance(ma[q], list) else float(ma[q])) for q in ("o", "d", "n", "u0", "u1", "w0", "w1", "z0", "z1")})
            else: geo = achsenkasten(k)
            c = [(k[0] + k[3]) / 2, (k[1] + k[4]) / 2]
            dazu(f"{fo}_x{c[0]:.0f}y{c[1]:.0f}z{k[2]:.0f}", geo, None, f"koerper_auto {h.get('id')}"); koerper_ids[str(h.get("id"))] = geo if geo.get("art") == "rund" else None
            # 29.11.2026 (Nutzer: Tuermchen-Kegel 1129a unentdeckt): die Koerperzone oben ist der WOLKENKASTEN (z bis 10,94), das gebaute Dach/die Haube des Koerpers
            # (Block 'dach': Traufe..Spitze/Aufsatz, z 12,0..14,1) lag in KEINER Zone und das Kegeldach-Element wurde als 'beschreibt rund0' uebersprungen.
            # Eigene Zone aus der GEBAUTEN Geometrie (abdeckung_bauteile.koerper_teile), Messung getrennt vom Schaft (kleines Teil ertrinkt sonst in der Schaftzone).
            for t_ in __import__("abdeckung_bauteile").koerper_teile(h):
                if t_["teil"] != "schaft": dazu(t_["name"], t_["geo"], None, f"koerper_auto {h.get('id')} {t_['teil']} (gebaute Geometrie)")
    ep = os.path.join(od, "elemente.json")
    if os.path.exists(ep):
        for i, e in enumerate(json.load(open(ep)) or []):
            if not isinstance(e, dict) or e.get("verworfen") is True: continue
            if koerper_bezug(e, koerper_ids): continue      # beschreibt gezonten Koerper (Id im Text, gestalt_quelle.haufen oder 'x y' im Kreis)
            zb = element_bereich(e, ztop)
            if not zb: luecke(i, e, "kein Hoehenbereich (weder Schluesselpaar " + "/".join(a + "-" + b for a, b in Z_PAARE) + " noch 'z a-b m' im Text noch Bauteilgrenzen mitte_z+d/kreis/scheitel)"); continue
            m = RX_FASSADE.search(str(e.get("element") or "")); F = FA.get(m.group(1)) if m else None
            art = _art(e.get("element"))
            if F:
                u0, u1, uq = element_u_bereich(e, F)
                aus = float(e.get("ausladung") or 0) if isinstance(e.get("ausladung"), (int, float)) else 0.0; w = float(e.get("wand_w") or 0) if isinstance(e.get("wand_w"), (int, float)) else 0.0
                geo = dict(art="fassade", o=list(map(float, F["o"][:2])), d=list(map(float, F["d"][:2])), n=list(map(float, F["n"][:2])), u0=u0, u1=u1,
                           w0=w - 0.5, w1=w + max(1.0, aus + 0.5), z0=zb[0], z1=zb[1])
                g_ = dazu(f"{art}_{F['id']}_z{_dm(zb[0])}-{_dm(zb[1])}", geo, F["id"], f"elemente.json#{i}", u_quelle=uq)
                if g_ and g_.startswith("Zonenname") and uq != U_FALLBACK:   # 17.12.2026 P-W Feinrelief: mehrere Reliefwaende (w01..w03) auf EINER Fassade f00 -
                    g_ = dazu(f"{art}_{F['id']}_u{_dm(0.5 * (u0 + u1))}_z{_dm(zb[0])}-{_dm(zb[1])}", geo, F["id"], f"elemente.json#{i}", u_quelle=uq)   # eigener u-Bereich = eigene Zone (wie fenster_f00_u23_*)
                if g_: luecke(i, e, g_)
            else:
                r_ = e.get("r") if isinstance(e.get("r"), (int, float)) else (e["durchmesser"] / 2.0 if isinstance(e.get("durchmesser"), (int, float)) else None)
                A_ = rund_achsen(stl_dreiecke, zb[0], zb[1], float(r_)) if stl_dreiecke is not None and r_ else []
                gr_ = [dazu(f"{art}_x{_dm(x_)}y{_dm(y_)}_z{_dm(zb[0])}-{_dm(zb[1])}", dict(art="rund", achse=[float(x_), float(y_)], r=float(r_), z0=zb[0], z1=zb[1]),
                            None, f"elemente.json#{i} Achse aus dem gebauten STL (Bogen {b_:.2f})") for x_, y_, b_ in A_]
                if not A_:
                    gr_ = [dazu(f"{art}_z{_dm(zb[0])}-{_dm(zb[1])}", scheibe(bbox, zb[0], zb[1]), None, f"elemente.json#{i}")]
                    if gr_[0] is None: out[re.sub(r"[^a-z0-9_-]+", "_", f"{art}_z{_dm(zb[0])}-{_dm(zb[1])}".lower())]["lage"] = LAGE_SCHEIBE
                if all(gr_): luecke(i, e, "; ".join(dict.fromkeys(gr_)))
    for t_ in fenster_teile(od): dazu(t_["name"], t_["geo"], t_["fassade"], t_["herkunft"], t_["kasten"])   # 30.11.2026: je gebautem Fenster eine Zone
    return out


EINZEL_MAX = 16        # hoechstens 16 Einzelteile je Zone (groesste zuerst) - Messaufwand teil_fotoform waechst linear mit der Teilzahl
EINZEL_DECKUNG = 0.8   # Komponente, die >= 80 % der Zone in BEIDEN waagrechten Richtungen ueberdeckt, ist der Traeger (Wand, Zifferblatt, Dachring) - keine Einzelzone
EINZEL_RAND = 0.03     # m Rand um den Kasten der Komponente (Kantenpixel der Silhouette liegen im Teil)


SEITE_MIN_U = 3.0      # m: Hauptfassade (Treppenturm-Facetten f04..f07 < 1,6 m sind keine Seite einer Ringzone); Ringzone = mind. 2 x 3 m in beiden Richtungen
SEITE_U_RAND = 2.0     # m ueber die Fassadenkanten hinaus (Traufkasten-Ueberstand bis 1,84 m, elemente.json Traufkasten -d)
SEITE_W = (-1.0, 2.5)  # m: von 1 m hinter der Wandebene bis 2,5 m davor (Ueberstand 1,84 m + Rand)


def einzelteil_zonen(stls, obj, Z, td, n_max=EINZEL_MAX, min_m=None, deckung=EINZEL_DECKUNG, rand=EINZEL_RAND, FA=None):
    """29.11.2026 ZONEN JE EINZELTEIL (Coordinator nach dem Befund-Pruefsatz: Ziffer/Zeiger, Konsole, Traufkasten je Seite statt Gruppenzonen; Ursache der
    verfehlten Befunde = ein Teil ertrinkt in den Kanten seiner Gruppe). Aus der GEOMETRIE, nicht von Hand: jede Zone in jedem STL ausschneiden
    (konvergenz.teile_schreiben), in zusammenhaengende Komponenten zerlegen, Traeger (deckt die Zone in beiden Richtungen) und Teile unter dem Druckmass
    (rueckprojektion.DRUCK_MIN_M) weglassen, Kaesten mehrerer STL (Kette + Bezug) bei Ueberlappung > 50 % vereinigen -> {zone~uUwWzZ: dict(geo, fotos, herkunft, eltern)}.
    Kasten im Rahmen der Elternzone (Fassade o/d/n bzw. Achsenrahmen bei Rundzonen), Name aus der Lage in dm (dieselbe Stelle = derselbe Name)."""
    import trimesh, konvergenz as KV, rueckprojektion as RP
    min_m = RP.DRUCK_MIN_M if min_m is None else min_m
    fk = float(obj.get("stl_massstab", 87)) / 1000.0 if obj.get("stl_einheit_mm", True) else 1.0
    K = {z: [] for z in Z}
    for i, stl in enumerate(stls):
        d_ = os.path.join(td, f"s{i}"); os.makedirs(d_, exist_ok=True); KV.teile_schreiben(stl, obj, {z: dict(geo=e["geo"]) for z, e in Z.items()}, d_)
        for z, e in Z.items():
            p = os.path.join(d_, z + ".stl")
            if not os.path.exists(p): continue
            g = e["geo"]
            if g.get("art") == "rund": o, dd, nn = np.zeros(2), np.array([1.0, 0.0]), np.array([0.0, 1.0]); ur = (g["achse"][0] - g["r"], g["achse"][0] + g["r"]); wr = (g["achse"][1] - g["r"], g["achse"][1] + g["r"])
            else: o, dd, nn = (np.asarray(g[k][:2], float) for k in ("o", "d", "n")); ur, wr = (g["u0"], g["u1"]), (g["w0"], g["w1"])
            m = trimesh.load(p, force="mesh"); m.merge_vertices(); m.apply_scale(fk)
            for c in m.split(only_watertight=False):
                X = np.asarray(c.vertices); u = (X[:, :2] - o) @ dd; w = (X[:, :2] - o) @ nn
                b = np.array([u.min(), u.max(), w.min(), w.max(), X[:, 2].min(), X[:, 2].max()])
                if max(b[1] - b[0], b[3] - b[2], b[5] - b[4]) < min_m: continue
                if (b[1] - b[0]) >= deckung * (ur[1] - ur[0]) and (b[3] - b[2]) >= deckung * (wr[1] - wr[0]): continue
                K[z].append((b, o, dd, nn))
    out = {}
    def _vol(b): return max(b[1] - b[0], 1e-3) * max(b[3] - b[2], 1e-3) * max(b[5] - b[4], 1e-3)
    for z, L in K.items():
        V = []
        for b, o, dd, nn in sorted(L, key=lambda t: -_vol(t[0])):
            for j, (c, *_r) in enumerate(V):
                ix = [max(0.0, min(b[k + 1], c[k + 1]) - max(b[k], c[k])) for k in (0, 2, 4)]; inter = ix[0] * ix[1] * ix[2]
                if inter > 0.5 * (_vol(b) + _vol(c) - inter):   # IoU > 0,5: dasselbe Teil in zwei STL (kleines Teil im Kasten eines grossen bleibt eigenes Teil)
                    V[j] = (np.array([min(b[0], c[0]), max(b[1], c[1]), min(b[2], c[2]), max(b[3], c[3]), min(b[4], c[4]), max(b[5], c[5])]), *_r); break
            else: V.append((b, o, dd, nn))
        for b, o, dd, nn in sorted(V, key=lambda t: -_vol(t[0]))[:n_max]:
            nm = f"{z}~u{_dm((b[0] + b[1]) / 2)}w{_dm((b[2] + b[3]) / 2)}z{_dm((b[4] + b[5]) / 2)}"
            out[nm] = dict(geo=dict(art="fassade", o=o.tolist(), d=dd.tolist(), n=nn.tolist(), u0=float(b[0] - rand), u1=float(b[1] + rand), w0=float(b[2] - rand),
                                    w1=float(b[3] + rand), z0=float(b[4] - rand), z1=float(b[5] + rand)),
                           fotos=list(Z[z].get("fotos") or []), herkunft=f"Einzelteil (Komponente) von {z}", eltern=z)
    # JE SEITE: waagrechte Scheiben ueber den ganzen Grundriss (Traufe, Traufkasten, Gesimsring, Dachflaeche) haengen als EINE Komponente zusammen -
    # je Hauptfassade (u-Laenge >= SEITE_MIN_U) eine Seitenzone im Fassadenrahmen: u +- SEITE_U_RAND (Ecke/Ueberstand), w SEITE_W (Wand innen .. Ueberstand aussen)
    for z, e in Z.items():
        g = e["geo"]; ganz = (g.get("art") == "rund" and g.get("r", 0) >= SEITE_MIN_U) or (g.get("art") != "rund" and g["u1"] - g["u0"] >= 2 * SEITE_MIN_U and g["w1"] - g["w0"] >= 2 * SEITE_MIN_U)
        if not ganz or e.get("fassade"): continue
        for F in FA or []:
            if not all(k in F for k in ("o", "d", "n", "u")) or F["u"][1] - F["u"][0] < SEITE_MIN_U: continue
            out[f"{z}~{F['id']}"] = dict(geo=dict(art="fassade", o=list(map(float, F["o"][:2])), d=list(map(float, F["d"][:2])), n=list(map(float, F["n"][:2])),
                                                  u0=float(F["u"][0]) - SEITE_U_RAND, u1=float(F["u"][1]) + SEITE_U_RAND, w0=SEITE_W[0], w1=SEITE_W[1], z0=float(g["z0"]), z1=float(g["z1"])),
                                         fotos=list(e.get("fotos") or []), herkunft=f"Seite {F['id']} von {z}", eltern=z)
    return out


def fotos_vorrat(od, daten, zonen, n=8):
    """GEOMETRISCHER VORRAT je Zone (bis 03.12.2026 die Fotowahl selbst, 'fotos_waehlen'): Fotos mit Messkamera (messprotokoll/K-<foto>.json): Wandzone ->
    Fotos dieser Fassade (meiste Zellen zuerst); Kasten/Rund/Scheibe -> Fassade, vor der der Zonenmittelpunkt liegt, sonst reihum die besten Fotos aller
    Fassaden (Rundum-Sicht fuer Dach/Traufe/Turm). Die Entscheidung je Zone trifft tools/fotowahl.py (fotos_je_zone)."""
    fj = os.path.join(daten or "", "fassade", "fassaden.json"); FA = json.load(open(fj)).get("fassaden") or [] if daten and os.path.exists(fj) else []
    hat_k = lambda f: os.path.exists(os.path.join(od, "messprotokoll", "K-" + f + ".json"))
    FF = {F.get("id"): [f for f, _ in sorted((F.get("fotos") or {}).items(), key=lambda kv: -kv[1].get("zellen", 0)) if hat_k(f)] for F in FA}
    reihum = []
    for r in range(n):
        for F in FA:
            l_ = FF.get(F.get("id")) or []
            if r < len(l_) and l_[r] not in reihum: reihum.append(l_[r])
    if not reihum:
        # 03.12.2026 (Befund Nachtlauf Martinstor: keine fassade/fassaden.json -> JEDE Zone ohne Fotos, still): Rueckfall auf alle Fotos mit Messkamera,
        # gleichmaessig ueber die sortierte Liste verteilt (Namen tragen Quelle/Standpunkt). Mit fassaden.json unveraendert.
        md = os.path.join(od, "messprotokoll"); kk = []
        for f in sorted(os.listdir(md) if os.path.isdir(md) else []):
            if not (f.startswith("K-") and f.endswith(".json")): continue
            try: ok_ = "kamera" in json.load(open(os.path.join(md, f)))          # Martinstor: 10 von 16 K-Dateien sind nur Pick-Protokolle ohne Kamera (teil_fotoform KeyError)
            except (OSError, ValueError): ok_ = False
            if ok_: kk.append(f[2:-5])
        if kk:
            reihum = [kk[i] for i in sorted(set(np.linspace(0, len(kk) - 1, min(n, len(kk))).round().astype(int).tolist()))]
            print(f"  HINWEIS fotos_vorrat: keine fassade/fassaden.json in {daten} -> Rueckfall {len(reihum)} von {len(kk)} Fotos mit Messkamera (gleich verteilt)", file=sys.stderr, flush=True)
    def vor_fassade(geo):
        # 29.11.2026: Rundzone (Tuermchen/Haube) -> Fassade, vor der ihre ACHSE liegt (Abstand bis 3 m + Radius); vorher reihum alle Fassaden (Fotos von der
        # Gegenseite sehen ein Tuermchen an der Westwand nicht -> < 3 gewertete Fotos). Turmdach/Laterne um die Hauptachse liegen vor keiner Fassade -> reihum wie bisher.
        if geo["art"] == "rund": c = np.asarray(geo["achse"][:2], float); w_max = 3.0 + float(geo["r"])
        else:
            o, d, nn = (np.asarray(geo[k], float) for k in ("o", "d", "n"))
            c = o + d * (geo["u0"] + geo["u1"]) / 2 + nn * (geo["w0"] + geo["w1"]) / 2; w_max = 3.0
        best = None
        for F in FA:
            if not all(k in F for k in ("o", "d", "n")): continue
            rel = c - np.asarray(F["o"][:2], float); w = float(rel @ np.asarray(F["n"][:2], float)); u = float(rel @ np.asarray(F["d"][:2], float)); ur = F.get("u") or [-1e9, 1e9]
            if -1.0 <= w <= w_max and ur[0] - 1 <= u <= ur[1] + 1 and (best is None or abs(w) < best[0]): best = (abs(w), F["id"])
        return best[1] if best else None
    out = {}
    for z, e in zonen.items():
        fas = e.get("fassade") or (vor_fassade(e["geo"]) if e["geo"]["art"] == "rund" or e["geo"]["u1"] - e["geo"]["u0"] < 8 else None)
        ff = (FF.get(fas) or [])[:n] if fas else []
        out[z] = ff if len(ff) >= 3 else reihum[:n]
    return out


# 03.12.2026 EINE FOTOWAHL (tools/fotowahl.py, Waechter tools/test_eine_fotowahl.py): bis dahin bekam JEDE Zone einer Fassade dieselben 8 Fotos (meiste
# Zellen der ganzen Wand) - ob die Zone darin lag, scharf und nah genug war, entschied niemand (Schwabentor: Fenster z 34 m und Band z 5 m mit denselben Fotos).
# Jetzt: Vorrat VORRAT_FAKTOR x n aus fotos_vorrat, fotowahl.vorrat_waehlen entscheidet je Zone (Grund je Foto im Bericht), Fehler laut -> alter Weg.
VORRAT_FAKTOR = 3
FOTOWAHL_AN = os.environ.get("RCPARK_ENDTOR_FOTOWAHL", "1") != "0"


def zone_fotowahl(e):
    """Zone der Kette -> Zone der Fotowahl. Wandzone (Fassaden-Id, Rahmen o/d/n, n nach aussen) -> Flaechenzone auf der Wandebene (w 0, sonst Mitte);
    alles ohne Wand (Koerperkasten, Grundriss-Scheibe, Rundkoerper) -> Volumenzone aus den Kastenecken."""
    import fotowahl as FW
    g = e["geo"]
    if g.get("art") == "rund":
        (x, y), r = g["achse"], float(g["r"])
        return FW.zone_volumen([[x + sx * r, y + sy * r, zz] for sx in (-1, 1) for sy in (-1, 1) for zz in (g["z0"], g["z1"])])
    o, d, nn = (np.asarray(g[k][:2], float) for k in ("o", "d", "n"))
    if e.get("fassade"):
        w_ref = 0.0 if g["w0"] <= 0.0 <= g["w1"] else 0.5 * (g["w0"] + g["w1"])
        return FW.zone_fassade(o, d, nn, g["u0"], g["u1"], g["z0"], g["z1"], g["w0"], g["w1"], w_ref)
    return FW.zone_volumen([[*(o + u * d + w * nn), zz] for u in (g["u0"], g["u1"]) for w in (g["w0"], g["w1"]) for zz in (g["z0"], g["z1"])])


def fotos_je_zone(op, od, daten, zonen, n=8, info=None):
    """Fotos je Zone: Vorrat (fotos_vorrat, VORRAT_FAKTOR x n) -> tools/fotowahl.py entscheidet (n beste). info {zone: {foto: Grund}} sammelt die Gruende.
    Ohne Kameras (kein kam.json) oder Schalter RCPARK_ENDTOR_FOTOWAHL=0: laut, alter Weg (fotos_vorrat mit n)."""
    import fotowahl as FW, rueckprojektion as RP
    if not FOTOWAHL_AN: return fotos_vorrat(od, daten, zonen, n)
    try: kams, bl, ml = FW.kameras_kdateien(op)                               # Messkameras der K-Dateien = die Kameras, mit denen teil_fotoform misst
    except Exception as ex: kams, ex_ = {}, ex
    else: ex_ = "keine K-Datei mit Messkamera (rvec)"
    if not kams:
        print(f"  WARNUNG Fotowahl endmodell_tor: keine Kameras ({ex_}) - alter Weg (Fotos der Fassade, ohne Pruefung je Zone)", file=sys.stderr, flush=True)
        return fotos_vorrat(od, daten, zonen, n)
    V = fotos_vorrat(od, daten, zonen, VORRAT_FAKTOR * n); out = {}
    for z, e in zonen.items():
        r = FW.vorrat_waehlen(V.get(z) or [], kams, zone_fotowahl(e), bl, ml, n=n, quelle=f"endmodell_tor {z}", richtungen_min=RP.MIN_RICHTUNGEN)
        out[z] = r["fotos"]
        if info is not None: info[z] = dict(aus=r["aus"], fehler=r["fehler"], vorrat=len(V.get(z) or []))
        print(f"  Fotowahl {z}: {len(r['fotos'])} von {len(V.get(z) or [])} (" + "; ".join(f"{f}: {g}" for f, g in list(r["aus"].items())[:3]) + (" ..." if len(r["aus"]) > 3 else "") + ")", file=sys.stderr, flush=True)
    return out


def urteilen(neu_m, bestand, praez_min=0.5, min_fotos=3, k=2.0):
    """REINE Urteilslogik (ohne GPU). neu_m = teil_fotoform-Bericht {'teile': {zone: {foto: {praez, recall, groesse, blick}}}}, bestand = endmodell_tor.json oder None.
    29.11.2026: Rechnung = tools/rueckprojektion (DIE EINE Rueckprojektion): je Zone nur GUTE Fotos (nah+scharf, >= 3 Richtungen), je Foto fehlt/erfunden,
    Toleranz aus der Foto-Streuung, Befunde fehlt/erfunden/zu klein/zu gross; gegen den Bestand GEPAART (rueckprojektion.gepaart ueber bestand_tor.urteil).
    -> dict(zonen={zone: dict(urteil, praez, f1, fehlt, erfunden, befunde, n, ...)}, rot=[...], verschlechtert=[...] (nur gepaart -> merge_sperre), alle_mindestens)."""
    import rueckprojektion as RP
    erg = {}; rot = []
    NULL = RP.nullniveau(neu_m.get("teile") or {})   # Nullkontrolle der Richtung je Foto (Mess-/Rahmenversatz ueber alle Zonen)
    FAM = RP.familie(list(neu_m.get("teile") or {}))   # 30.11.: Einzelteil-Zonen 'gruppe~teil' = m gleichzeitige Tests (rueckprojektion.k_familie)
    for z, je in (neu_m.get("teile") or {}).items():
        R = RP.bauteil(je, null=NULL, m=FAM[z])
        if R["urteil"] == "kein Urteil": erg[z] = dict(urteil="kein Urteil", n=R["n"], n_gut=R["n_gut"], richtungen=R["richtungen"], grund=R["grund"], befunde=[]); continue
        pm = R["praez"]; erg[z] = dict(R, urteil="BELEGT" if pm >= praez_min and "erfunden" not in R["befunde"] else "NICHT BELEGT")
        erg[z].pop("je_foto", None); erg[z].pop("konstanten", None)
        if erg[z]["urteil"] == "NICHT BELEGT":
            rot.append(f"{z} NICHT BELEGT: Praezision {pm:.3f} < {praez_min} ({R['n_gut']} gute Fotos, Toleranz {R['toleranz']['erfunden']:.3f}) - gebaute Kanten liegen nicht auf Fotokanten")
    schw = RP.ausreisser({z: e for z, e in erg.items() if e.get("fehlt") is not None and "~" not in z})   # Ausreisser nur unter Gruppen-Zonen
    alle = True; vs = []
    if bestand:
        U = BT.urteil(bestand, BT.zonen_f1(neu_m), k=k, min_fotos=min_fotos); alle = U["alle_mindestens"]
        for z, u in U["zonen"].items():
            if z in erg:
                erg[z]["bestand"] = u.get("urteil"); erg[z].update({f"bestand_{q}": u[q] for q in ("alt", "d", "schwelle") if q in u})
                if u.get("urteil") == "RUECKSCHRITT": erg[z].setdefault("befunde", []).append("verschlechtert")
                if u.get("urteil") == "NICHT GEMESSEN": erg[z].setdefault("befunde", []).append("nicht gemessen")   # 04.12.2026 Klasse NaN
                pr = ((bestand.get("zonen") or {}).get(z) or {}).get("pr")   # Bestand mit praez/recall je Foto (seit 29.11.): RICHTUNG der Aenderung
                if pr:
                    G = RP.gepaart({f: dict(praez=v[0], recall=v[1]) for f, v in pr.items()}, (neu_m.get("teile") or {}).get(z) or {}, k=k, min_fotos=min_fotos)
                    if G.get("richtung"): erg[z]["bestand_richtung"] = G["richtung"]   # + = mehr fehlt / mehr erfunden als im Bestand
        vs = [r if " NICHT GEMESSEN (" in r else f"{r} RUECKSCHRITT gegen Bestand" for r in U["rueckschritt"]]; rot += vs
    return dict(zonen=erg, rot=rot, verschlechtert=vs, alle_mindestens=alle and not rot, schwellen_ausreisser=schw, metrik="rueckprojektion_v1")


U_NEU_TOL = 0.25   # m: u0/u1 der abgeleiteten Zone weicht so viel vom eingefrorenen Kasten ab = Zuschnitt der Zone hat sich geaendert (nicht Rauschen)


def zonen_neu_zugeschnitten(B, Z_, tol=U_NEU_TOL):
    """05.12.2026 (TOR88): eingefrorene Bestandszonen haben Vorrang (gleicher Kasten, gleicher Fotosatz) - auch wenn der Kasten aus einer FALSCHEN Ableitung stammt
    (Fenster-Schlitz als ganzes Wandband eingefroren). Hat die Ableitung dieses Laufs den u-Bereich aus dem Element selbst (u_quelle feld/text) und weicht er um mehr als
    tol vom eingefrorenen Kasten ab, gilt der alte Kasten samt Vergleichswerten nicht mehr: Zone wird neu eingefroren (kein RUECKSCHRITT gegen einen Kasten, der etwas
    anderes gemessen hat). Andere Zonen (Dach-Scheibe, Rundachse ...) bleiben eingefroren. -> (B ohne diese Zonen, [dict(zone, u_alt, u_neu, quelle)]) - Meldung im Bericht."""
    if not B or not (B.get("zonen") or {}): return B, []
    weg = []
    for z, e in B["zonen"].items():
        g0 = (e or {}).get("geo") or {}; g1 = ((Z_.get(z) or {}).get("geo")) or {}
        if (Z_.get(z) or {}).get("u_quelle") in ("feld", "text", "teile") and all(k in g0 and k in g1 for k in ("u0", "u1")) and (abs(g0["u0"] - g1["u0"]) > tol or abs(g0["u1"] - g1["u1"]) > tol):
            weg.append(dict(zone=z, u_alt=[round(g0["u0"], 2), round(g0["u1"], 2)], u_neu=[round(g1["u0"], 2), round(g1["u1"], 2)], quelle=Z_[z]["u_quelle"]))
    if not weg: return B, []
    B2 = dict(B); B2["zonen"] = {z: e for z, e in B["zonen"].items() if z not in {w["zone"] for w in weg}}
    return B2, weg


RAHMEN_TOL_O = 0.01   # m: Ursprung zweier Fassadenrahmen gleich (Rahmen kommen aus derselben fassaden.json; Rundung der JSON-Ablage << 1 cm)
RAHMEN_TOL_D = 0.001  # Richtungsvektor gleich (0,001 = 0,06 Grad; zwei Fassaden eines Gebaeudes unterscheiden sich um >= 5 Grad)


def _kasten_iou(g0, g1):
    """IoU zweier Wandkaesten (u/z) im GLEICHEN Fassadenrahmen (o/d gleich bis RAHMEN_TOL_O / RAHMEN_TOL_D); anderer Rahmen, Rundzone oder fehlende Felder -> 0."""
    if (g0 or {}).get("art") != "fassade" or (g1 or {}).get("art") != "fassade": return 0.0
    if not all(k in g for g in (g0, g1) for k in ("o", "d", "u0", "u1", "z0", "z1")): return 0.0
    if max(abs(float(a) - float(b)) for a, b in zip(g0["o"], g1["o"])) > RAHMEN_TOL_O or max(abs(float(a) - float(b)) for a, b in zip(g0["d"], g1["d"])) > RAHMEN_TOL_D: return 0.0
    iu = max(0.0, min(g0["u1"], g1["u1"]) - max(g0["u0"], g1["u0"])); iz = max(0.0, min(g0["z1"], g1["z1"]) - max(g0["z0"], g1["z0"]))
    a0 = (g0["u1"] - g0["u0"]) * (g0["z1"] - g0["z0"]); a1 = (g1["u1"] - g1["u0"]) * (g1["z1"] - g1["z0"]); s = iu * iz
    return s / (a0 + a1 - s) if a0 + a1 - s > 0 else 0.0


def verwaiste_zonen(B, Z_abgeleitet, iou_min=None):
    """06.12.2026 (Lauf main1206a, TOR63/TOR60: 'RUECKSCHRITT gegen Bestand' an Zonen, die KEIN Element dieses Laufs mehr ableitet - die eingefrorene Zone wird
    trotzdem gemessen, weil Bestandszonen Vorrang haben). Zwei Faelle, bisher nur per Handsuche (Wandbild, Logs, Bisect) erkennbar:
      nachfolger  dasselbe Bauteil wurde NEU VERMESSEN (anderer Kasten -> anderer Zonenname, z. B. Fenster f03 #0 z 22,83-24,21 -> 22,67-24,40 aus
                  oeffnung_bauart): der Bestandswert stammt vom alten Kasten/der alten Gestalt; der Nachfolger steht daneben (eigenes Urteil).
      ohne        kein Element deckt den Kasten (Bauteil in diesem Lauf verworfen, z. B. Balkenkopf per Parallaxe-Veto) -> Verwurf pruefen.
    Nur Bericht: das Urteil (rot/verschlechtert) bleibt UNVERAENDERT - ob der Bestand veraltet ist, entscheiden Foto + Nutzer (Bestand-Regel).
    Zuordnung wie bauteil_bestand_waechter (gleiche Familie = Namensteil vor dem ersten '_', Kasten-IoU >= IOU_MIN 0,39 im gleichen Fassadenrahmen, groesste IoU).
    -> {zone: dict(art='nachfolger'|'ohne', nachfolger, iou, kasten_alt, kasten_neu)}"""
    if iou_min is None: iou_min = __import__("bauteil_bestand_waechter").IOU_MIN
    out = {}
    for z, e in ((B or {}).get("zonen") or {}).items():
        g0 = (e or {}).get("geo") or {}
        if z in Z_abgeleitet or not g0 or not e.get("fotos"): continue
        fam = z.split("_")[0]                                                     # gleiche Familie (fenster/ortsteine/...), wie bauteil_bestand_waechter
        kand = sorted(((_kasten_iou(g0, (z1 or {}).get("geo") or {}), n1) for n1, z1 in Z_abgeleitet.items() if n1.split("_")[0] == fam), reverse=True)
        ka = {k: round(float(g0[k]), 3) for k in ("u0", "u1", "z0", "z1") if k in g0}
        if kand and kand[0][0] >= iou_min:
            g1 = Z_abgeleitet[kand[0][1]]["geo"]
            out[z] = dict(art="nachfolger", nachfolger=kand[0][1], iou=round(kand[0][0], 2), kasten_alt=ka, kasten_neu={k: round(float(g1[k]), 3) for k in ("u0", "u1", "z0", "z1")})
        else: out[z] = dict(art="ohne", nachfolger=None, iou=round(kand[0][0], 2) if kand else 0.0, kasten_alt=ka)
    return out


def verwaist_zeile(z, v, urteil_nachfolger=None):
    """Meldezeile zu verwaiste_zonen (Log 'ENDMODELL VERWAIST: ...', lauf-auswerten Schritt 3: Rueckschritte sortieren)."""
    if v["art"] == "nachfolger":
        return (f"{z}: kein Element dieses Laufs leitet die Zone ab - Bauteil NEU VERMESSEN als {v['nachfolger']} (IoU {v['iou']}, Kasten {v['kasten_alt']} -> {v['kasten_neu']}, "
                f"Nachfolger: {urteil_nachfolger or '?'}); Bestandswert gilt der alten Gestalt -> am Foto pruefen, ob der Bestand veraltet ist (Neu-Einfrieren nur mit Nutzerfreigabe)")
    return f"{z}: kein Element dieses Laufs deckt den Kasten {v['kasten_alt']} (beste IoU {v['iou']}) - Bauteil verworfen? Verwurf am Foto pruefen (Phantom im Bestand oder echter Verlust)"


def wahl_anhaengen(zonen, pfad):
    """16.12.2026 P-N: ABNEHMER der Zonen-Wahlen (abweichung_wahl.zonen_pruefauftraege in audit/abweichung_wahl.json): je Auftrag die gleichnamige Messzone
    -> e['wahl'] = Auftrag (Pruefungen, Bauteil-ids, Klickfotos). Zone hier BELEGT, Nutzer sagt fehlt/form/lage/... = WIDERSPRUCH (Tor sieht den Fehler nicht ->
    fehlersucher-luecke); Auftrag ohne Zone dieses Laufs = 'ohne_zone' (laut, Zone umbenannt/verschwunden). Aendert keine Urteile (keine neue Annahme)."""
    out = dict(quelle=pfad, angehaengt=[], widerspruch=[], ohne_zone=[], zeilen=[])
    try: A = (json.load(open(pfad)) or {}).get("zonen_pruefauftraege") or []
    except (OSError, ValueError): return out
    for a_ in A:
        z = a_.get("zone"); e = zonen.get(z)
        if e is None:
            out["ohne_zone"].append(z); out["zeilen"].append(f"{z}: Pruefauftrag {[p_['art'] for p_ in a_.get('pruefungen') or []]} OHNE Messzone in diesem Lauf (Zone umbenannt/verschwunden?)"); continue
        e["wahl"] = a_; out["angehaengt"].append(z)
        if e.get("urteil") == "BELEGT":
            out["widerspruch"].append(z); e["wahl_widerspruch"] = f"Tor BELEGT, Nutzer-Wahl {a_.get('klassen')} - Luecke im Tor (Skill fehlersucher-luecke)"
        out["zeilen"].append(f"{z}: {', '.join(p_['art'] for p_ in a_.get('pruefungen') or [])} (Bauteil-Befunde {a_.get('bauteil_ids')}, Urteil {e.get('urteil')})"
                             + (" - WIDERSPRUCH" if z in out["widerspruch"] else ""))
    return out


def modell_rahmen(stl, obj):
    import neben_details as ND
    fk = float(obj.get("stl_massstab", 87)) / 1000.0 if obj.get("stl_einheit_mm", True) else 1.0
    T = ND.stl_laden(stl, fk).reshape(-1, 3); lo, hi = T.min(0), T.max(0)
    return (float(lo[0]), float(lo[1]), float(hi[0]), float(hi[1])), float(hi[2])


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--stl"); ap.add_argument("--daten"); ap.add_argument("--aus"); ap.add_argument("--bestand")
    ap.add_argument("--messung", help="teil_fotoform-Bericht statt GPU-Messung (Tests)"); ap.add_argument("--teile_dir", help="Zonen-STL zur --messung (Bauart-Invarianten; sonst aus dem Zuschnitt)"); ap.add_argument("--nur_zonen", action="store_true", help="nur Zonen + Fotos ableiten und ausgeben")
    ap.add_argument("--modus", choices=["melden", "streng"], default=os.environ.get("RCPARK_ENDTOR_MODUS", "melden"))
    ap.add_argument("--praez_min", type=float, default=0.5); ap.add_argument("--min_fotos", type=int, default=3); ap.add_argument("--fotos", type=int, default=8)
    ap.add_argument("--bbox", help="xmin,ymin,xmax,ymax,ztop statt aus dem STL (Tests)")
    a = ap.parse_args(argv)
    op = os.path.abspath(a.objekt); od = os.path.dirname(op); objekt = os.path.basename(od); obj = json.load(open(op))
    stl = a.stl or os.path.join(R0, obj.get("stl") or f"modelle/stl/{objekt}_1-87.stl")
    daten = a.daten or os.path.join("/media/oem/scan/rc-park_daten", objekt)
    bp = a.bestand or os.path.join(od, "bestand", "endmodell_tor.json"); aus = a.aus or os.path.join(od, "audit", "endmodell_tor.json")
    if a.bbox: v = [float(x) for x in a.bbox.split(",")]; bbox, ztop = tuple(v[:4]), v[4]
    else: bbox, ztop = modell_rahmen(stl, obj)
    Z_ = zonen_ableiten(od, daten, bbox, ztop); B_voll = BT.bestand_lesen(bp); FWI = {}
    B, NEU_ZU = zonen_neu_zugeschnitten(B_voll, Z_)   # 05.12.2026 TOR88: Zone mit neuem u-Zuschnitt = neue Zone (Bestand ohne den alten Kasten)
    for w_ in NEU_ZU: print(f"ENDMODELL ZONE NEU ZUGESCHNITTEN: {w_['zone']} u {w_['u_alt']} -> {w_['u_neu']} (u aus {w_['quelle']}); alter Kasten + Vergleichswerte verworfen, neu eingefroren", flush=True)
    VW = verwaiste_zonen(B, Z_)                       # 06.12.2026 TOR63/TOR60: Bestandszonen ohne ableitendes Element (vor dem Einmischen der eingefrorenen Zonen)
    FB_ = sorted(z for z, e in Z_.items() if e.get("u_quelle") == U_FALLBACK)
    if FB_: print(f"ENDMODELL u-FALLBACK: {len(FB_)} Wandzonen ohne u-Bereich im Element (weder Felder u0/u1 noch Text 'u A..B' noch Teil-Lage) = ganze Fassadenbreite: " + ", ".join(FB_), flush=True)
    eingefroren = {z for z, e in ((B or {}).get("zonen") or {}).items() if e.get("geo") and e.get("fotos")}
    fotos_z = fotos_je_zone(op, od, daten, {z: e for z, e in Z_.items() if z not in eingefroren}, a.fotos, FWI)
    for z, e in ((B or {}).get("zonen") or {}).items():                          # eingefrorene Zonen/Fotos des Bestands haben Vorrang
        if e.get("geo") and e.get("fotos"): Z_[z] = dict(Z_.get(z) or {}, geo=e["geo"]); fotos_z[z] = e["fotos"]
    print(f"Zonen aus dem Modell: {len(Z_)} (" + ", ".join(sorted(Z_)) + ")")
    if a.nur_zonen:
        json.dump(dict(zonen={z: dict(e, fotos=fotos_z.get(z), fotowahl=FWI.get(z)) for z, e in Z_.items()}), sys.stdout, indent=1, ensure_ascii=False); return 0
    import rueckprojektion as RP
    BA = {}   # 30.11. Runde 5: Bauart-Invarianten je Zone aus den Zonen-STL DES LAUFS (tools/bauart_invarianten.py), Befund 'bauart unvollstaendig'
    if a.messung:
        M = json.load(open(a.messung))
        if a.teile_dir: BA = RP.bauart_ergebnisse(list(M.get("teile") or {}), a.teile_dir)
    else:
        import teil_fotoform as TF
        with __import__("pfade").arbeitsordner("endmodell_zonen_") as td:   # 29.11.2026: Datenplatte + immer aufraeumen (vorher /tmp, 2,45 GB je Abbruch liegengeblieben)
            nt = BT.teile_ausschneiden(stl, obj, Z_, td); print(f"im fertigen Modell ausgeschnitten: {nt} Zonen")
            gruppen = {}
            for z, ff in fotos_z.items():
                if ff and os.path.exists(os.path.join(td, z + ".stl")): gruppen.setdefault(tuple(ff), []).append(z)
            M = dict(teile={})
            if BT.TEILFOTOS_AN and len(gruppen) > 1:
                # 04.12.2026 LAUFZEIT: EIN teil_fotoform-Aufruf (Vereinigung der Fotos, je Zone nur ihre Fotos per --teil_fotos) statt einem je Fotosatz-Gruppe
                # (Gesamtmodell je Foto einmal gerastert/geladen statt je Gruppe). Je Zone in der Fotoreihenfolge IHRER Gruppe (wie bisher) zurueckgelegt.
                zz_ = [z for zz in gruppen.values() for z in zz]; fz_ = {z: list(ff) for ff, zz in gruppen.items() for z in zz}; alle_ = []
                for ff in gruppen: alle_ += [f for f in ff if f not in alle_]
                arg_ = [op, "--teile_dir", td, "--nur", ",".join(zz_), "--fotos", ",".join(alle_), "--stl", stl] + BT.teil_fotos_arg(td, fz_)
                try: T_ = (TF.main(arg_) or {}).get("teile") or {}
                finally: BT.teil_fotos_weg(arg_)
                for z in zz_:
                    if z in T_: M["teile"][z] = {f: T_[z][f] for f in fz_[z] if f in T_[z]}
                    if z in T_ and "_gesamt" in T_[z]: M["teile"][z]["_gesamt"] = T_[z]["_gesamt"]
            else:
              for ff, zz in gruppen.items():
                M["teile"].update((TF.main([op, "--teile_dir", td, "--nur", ",".join(zz), "--fotos", ",".join(ff), "--stl", stl]) or {}).get("teile") or {})
            for z in Z_:
                if z not in M["teile"]: M["teile"][z] = {}                            # Zone ohne Dreiecke/Fotos = kein Urteil, aber sichtbar im Bericht
            BA = RP.bauart_ergebnisse(list(M["teile"]), td)
    U = urteilen(M, B, a.praez_min, a.min_fotos)
    U["bauart"] = RP.bauart_anwenden(U["zonen"], BA)   # nicht in 'rot' (kein Bestand-/Merge-Eingriff), aber Auftrag fuer bauteil_schleife
    for r in U["bauart"]: print("ENDMODELL BAUART: " + r, flush=True)
    if BA:
        nb = RP.naechste_runde_bauart(os.path.join(os.path.dirname(aus), "naechste_runde.json"), U["zonen"], quelle=aus)
        print(f"NAECHSTE RUNDE (Bauart): {nb} Zonen 'bauart unvollstaendig' -> {os.path.join(os.path.dirname(aus), 'naechste_runde.json')}")
    for z, e in U["zonen"].items():
        e["herkunft"] = (Z_.get(z) or {}).get("herkunft")
        for q_ in ("fassade", "kasten"):                                          # 30.11.2026: Wandkasten im Bericht - schlitze_wandbild (Bestandsschutz) ordnet Fenster zu
            if (Z_.get(z) or {}).get(q_): e[q_] = Z_[z][q_]
    for z, e in U["zonen"].items():
        if (Z_.get(z) or {}).get("u_quelle"): e["u_quelle"] = Z_[z]["u_quelle"]
    rot_z = {r.split(" ")[0] for r in U["rot"]}
    for z, v in sorted(VW.items()):
        if z in U["zonen"]: U["zonen"][z]["verwaist"] = v
        if z in rot_z: print("ENDMODELL VERWAIST: " + verwaist_zeile(z, v, (U["zonen"].get(v.get("nachfolger")) or {}).get("urteil")), flush=True)   # nur an roten Zonen (Sortierhilfe)
    if VW: print(f"ENDMODELL verwaiste Bestandszonen: {len(VW)} (davon rot {len(rot_z & set(VW))}) - Feld 'verwaist' im Bericht", flush=True)
    WA = wahl_anhaengen(U["zonen"], os.path.join(od, "audit", "abweichung_wahl.json"))
    for r in WA["zeilen"]: print("ENDMODELL WAHL: " + r, flush=True)
    U["wahl_pruefauftraege"] = {k: v for k, v in WA.items() if k != "zeilen"}
    bericht = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), zonen_neu_zugeschnitten=NEU_ZU, verwaist=VW, u_fallback=FB_, stl=stl, modus=a.modus, praez_min=a.praez_min, sollwert_quelle="tools/vorbau_fototor.py praez_min 0,5", **U,
                   fotowahl=dict(quelle="tools/fotowahl.py (vorrat_waehlen je Zone, eingefrorene Bestandszonen behalten ihre Fotos)", zonen=FWI))
    for z, e in sorted(U["zonen"].items()):
        print(f"  {z}: {e['urteil']}" + (f"  Praez {e['praez']:.3f} F1 {e['f1']:.3f} ({e['n']} Fotos)" if "praez" in e else f"  {e.get('grund', '')}") + (f"  Bestand {e['bestand']}" if e.get("bestand") else ""))
    for r in U["rot"]: print("ENDMODELL ROT: " + r, flush=True)
    beurteilt = {z: v for z, v in BT.zonen_f1(M).items() if U["zonen"].get(z, {}).get("urteil") in ("BELEGT", "NICHT BELEGT")}
    if beurteilt and not U["rot"] and U["alle_mindestens"]:
        B2 = dict(B_voll or {}); B2.setdefault("zonen", {})
        for z, v in beurteilt.items(): B2["zonen"][z] = dict(f1=v, pr={f: [e["praez"], e["recall"]] for f, e in (M["teile"].get(z) or {}).items() if f in v and isinstance(e, dict)}, fotos=fotos_z.get(z) or sorted(v), geo=(Z_.get(z) or {}).get("geo"), seit=time.strftime("%Y-%m-%d_%H%M"))
        B2.update(objekt=objekt, zeit=time.strftime("%Y-%m-%d_%H%M"), stl_sha=BT.sha(stl) if os.path.exists(stl) else None)
        os.makedirs(os.path.dirname(bp), exist_ok=True); json.dump(B2, open(bp, "w"), indent=1, ensure_ascii=False); bericht["fortgeschrieben"] = True
        print("ENDMODELL-Bestand " + ("fortgeschrieben" if B else "angelegt") + f": {len(beurteilt)} Zonen -> {bp}")
    os.makedirs(os.path.dirname(aus), exist_ok=True); json.dump(bericht, open(aus, "w"), indent=1, ensure_ascii=False); print("->", aus)
    if U["rot"] and a.modus == "streng": return RC_ROT
    if U["rot"]: print(f"ENDMODELL-TOR: {len(U['rot'])} Zonen ROT - Modus 'melden' (rc 0); 'streng' erst nach Nutzerfreigabe (RCPARK_ENDTOR_MODUS=streng)")
    return 0 if beurteilt else 2


if __name__ == "__main__":
    try: sys.exit(main())
    except SystemExit: raise
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
