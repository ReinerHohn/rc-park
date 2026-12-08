#!/usr/bin/env python3
"""schlitze_wandbild.py - KLEINE OEFFNUNGEN OHNE ERKENNERKASTEN (Schlitze, Luken) aus dem Wandbild + Mehrfoto-Kanten (24.11.2026, Kettenstufe 'bauplan'
nach nischen_fenster.py, vor loch_gewaende.py). Grundsatz WANDBILD = BAUPLAN, Erkennen = nur Zone; nichts von Hand, kein Objektwissen.

ANLASS (Kettenlauf 1122w, Schwabentor West f03, audit/neben_detail_fenster_f03*.jpg, Offen-Punkt Doku/projekt/wolke-wandbild.md 24.11.): der schmale Lichtschlitz
oben (~0,12 x 1 m, z ~31-33) und die Luke unter der Traufe fehlen im Modell. Zwei Ursachen:
  1. Der Erkenner (OWLv2, fassade_parsing auf dem 5-cm-Wandbild) liefert fuer einen 2-3 Zellen breiten Schlitz ohne Gewaende keinen Kasten - die drei
     Fenster darunter fand er nur ueber ihre Sandstein-Felder. Alles nach dem Erkenner (fenster_aus_parsing, nischen_fenster, loch_gewaende) misst nur IN Kaesten.
  2. Das feine Wandbild (fassade_ortho 1 cm, --max-mpp 0,02) ist ueber z 27,5 leer: die Strassenfotos sehen den oberen Turm mit 2,4-3 cm/px (ueber 30 m hatte
     ein einziges Foto feine Zellen). Das grobe Wandbild (5 cm, <= 6 cm/px) zeigt die Zone in 15 Fotos, Schlitz und Luke deutlich.
METHODE (je Fassade):
  arbeitsbild()     feines Mosaik (Stufe 2 = 2 cm), wo leer: grobes Mosaik (ortho_<fid>.png des Fassadenordners) aufs Arbeitsraster abgetastet und per Verschiebung
                    aufs feine ausgerichtet (ortsteine.ausrichten); Aufloesungskarte je Zelle (fein / grob).
  kandidaten()      dunkle Zellen gegen den OERTLICHEN Hintergrund (60-%-Wert der Helligkeit L im 1-m-Fenster; L <= dunkel x Hintergrund, wie loch_gewaende),
                    zusammenhaengend (Schliessen 4 cm). Gueltig nur: kleinere Seite >= max(Druckmindestmass, 2 Zellen der oertlichen Aufloesung), Kastenflaeche <= max_flaeche
                    (groessere Oeffnungen kommen ueber Erkenner + loch_gewaende), Fuellung >= 50 % (Rechteck/Schlitz, kein Schattenfleck), Abstand zu Zellen ohne Foto
                    (angeschnitten = keine Aussage), innerhalb des Fassadenpolygons, nicht in schon bekannten Fenstern/Tueren/Boegen/Uhren (Fensterliste + Erkennerkaesten).
  bestaetigen()     MEHRFOTO-KANTEN: jedes Einzelfoto (fein, sonst grob - ortsteine.einzeln_vereinen, je Foto einmal) im Kastenumfeld: eigene dunkle Komponente nahe der Mitte
                    mit eigener Hintergrundhelligkeit -> Kanten links/rechts/unten/oben. Ein Foto bestaetigt, wenn es die Zone sieht und Breite/Hoehe zur Mosaikkomponente passen
                    (+-35 % bzw. 2 Zellen seiner Aufloesung). Formfamilie: >= min_fotos (3) bestaetigende Fotos UND Mehrheit (>= 60 %) der Fotos, die die Zone sehen
                    - ein Loch ist aus jedem Blick dunkel, ein dunkler Stein/Schatten nur bei passendem Licht (Schwabentor West: Schlitz 15 von 16, Luke 4 von 6,
                    dunkle Eckquader 4-12 von 14-30 = hoechstens 43 %); sonst verworfen (Grund im Bericht).
                    Masse = Median der Einzelfoto-Kanten (Streuung im Eintrag), Lage im Mosaikrahmen (Fotos aufs Mosaik ausgerichtet).
                    UNSCHAERFE-TOR (24.11.2026, 1122zb fenster_f04 am Sockel): nur Fotos, die die Stelle scharf zeigen (Laplace-Varianz >= SCHAERFE_MIN x 80-%-Wert
                    der sehenden Fotos), stimmen mit; verwaschene Videobilder verschmelzen Schatten zwischen Steinen zu einem 'Loch' (--schaerfe 0 = aus).
                    NUR BEI SCHWACHEM KONTRAST (Loch-L > KONTRAST_STARK x Ring-L, 24.11.2026 abends): Unschaerfe senkt Kontrast, ein Schlitz in hellem Putz (L/Ring 0,2-0,3)
                    entsteht nicht aus Schattenfugen; dort zaehlen auch unscharfe (entfernte) Fotos - sonst fielen die f00-Schlitze z 34 (8 von 14 scharfen) weg.
  BESTANDSSCHUTZ (30.11.2026, Kette 1130a: f00 z 34,5 '50 % Steinfarbe', f01 z 34,3 '3 von 6 < 60 %' still verworfen, Bestand 1129a hatte sie; Tauschtest: gleicher
                    Code, nur das Wandbild geaendert): WEICHE_REGELN (steinfarbe, ring_stein, mehrheit = Farbe/Mehrheit ohne Formmessung) verwerfen kein Fenster des
                    besten Stands (<objekt>/bestand/bauteile.json, Zuordnung IoU >= BESTAND_IOU). Verwurf dann nur, wenn die EINE Rueckprojektion am Bestandsmodell
                    (endmodell_tor.json im Bestands-Audit, Zone mit Wandkasten) 'erfunden' meldet; sonst gebaut aus den Mehrfoto-Kanten DIESES Laufs, Formfamilie
                    >= min_fotos bleibt hart; Grund im Eintrag ('bestand_schutz') und im Bericht ('bestand_geschuetzt'). Test tests/test_schlitze_bestandsschutz.py.
  LOKALE NACHAUSRICHTUNG (01.12.2026, TOR42 Kette 1201c: Schlitz f01 Sued z 34,3 verworfen, 'Formfamilie 1 von 5'): das Mosaik (Homographie aufs Bezugsfoto,
                    grobes Mosaik nur global ausgerichtet) liegt oertlich bis ~0,3 m neben den Einzelfotos; scheitert bestaetigen() am Mosaikkasten, sucht
                    lokaler_versatz() je Foto die formgleiche dunkle Komponente im Umkreis LOKAL_SUCHE_M (nur bei EINDEUTIGEM Umkreis: genau eine dunkle Komponente),
                    Konsens >= 2 Fotos -> bestaetigen() am verschobenen Kasten (Formfamilie/Mehrheit unveraendert). Test tests/test_schlitze_lokal_versatz.py.
  Tiefe: Ebenen-Sweep im Loch gegen den Wandring (loch_gewaende.sweep_werte, Plausibilitaet dort), sonst ANNAHME wie nischen_fenster (0,12 m; Bau >= Druckmindestmass).
Ausgabe: Eintraege in der Fensterliste (fenster_auto.json; Eingang als fenster_auto_vor_schlitze.json daneben) mit 'loch' (loch_gewaende misst sie nicht nochmal),
  bogen gerade, form_quelle 'n von m Einzelfotos', quelle, aufloesung_m; Bericht schlitze_wandbild.json, Bild schlitze_<fid>.jpg (ANSEHEN: gruen = gebaut, rot = verworfen
  mit Grund, grau = bekannte Kaesten, orange = verworfene Erkennerkaesten). ERKENNERKASTEN-PRUEFUNG (24.11.2026, 1122zb f04): 'tuer'-Kaesten sperren nur,
  wenn erkennerkasten_pruefen.pruefen eine Oeffnung belegt (dunkel/Rahmen/Tiefe + Boden/Schwelle); sonst Grund in 'erkennerkaesten_verworfen'. Gebaut von bauteile.fenster_aus_json (Loch-Umriss mit Laibungstiefe).
Aufruf:  schlitze_wandbild.py <fenster_auto.json> <fassade-ordner (grob, elemente.json, tiefe_fNN.npz)> <fassade_fein-ordner> [--nur f03] [--aus ordner]
rc 0 = mindestens eine Oeffnung eingetragen, 3 = nichts gefunden/geaendert.
"""
import sys, os, json, argparse, shutil, glob
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import ortsteine as O
import erkennerkasten_pruefen as EK
import bestandsschutz as BS

DUNKEL = 0.6          # Loch-Helligkeit hoechstens so viel x Hintergrund (wie loch_gewaende --dunkel)
HINTERGRUND_M = 1.0   # Fenster fuer die oertliche Hintergrundhelligkeit (m)
MAX_FLAECHE = 1.0     # Kastenflaeche (m2): groessere Oeffnungen liefert der Erkenner (OWLv2) mit Kasten -> loch_gewaende
FUELL_MIN = 0.5       # Anteil dunkler Zellen im Kasten (Rechteck/Schlitz statt Schattenfleck/Fuge)
TOL_FORM = 0.35       # Breite/Hoehe je Einzelfoto gegen das Mosaik
MEHRHEIT = 0.6        # Anteil der sehenden Fotos, die das Loch bestaetigen muessen (Loch dunkel aus jedem Blick; Stein/Schatten lichtabhaengig)
SCHAERFE_MIN = 0.4     # Unschaerfe-Tor: Foto stimmt nur mit, wenn seine Laplace-Varianz an der Stelle >= so viel x Bezug (ANNAHME; 1122zb Sockel f04: 5 von 7 Videobildern + 3 Fotos 10-40 %; Urteil 'verworfen' gleich fuer 0,15..0,4, echte Schlitze f03 bleiben 5/5, 14/15, 13/17)
KONTRAST_STARK = 0.35   # Unschaerfe-Tor nur bei SCHWACHEM Kontrast (Loch-L > so viel x Ring-L im Mosaik): Unschaerfe mittelt Loch und Umgebung, sie SENKT den Kontrast -
                        # ein Loch, das im Mosaik >= ~3x dunkler ist als sein Ring (Schlitz in hellem Putz), kann sie nicht aus Schattenfugen erzeugen; dort sind unscharfe
                        # (meist nur entfernte, niedrig aufgeloeste) Fotos gueltige Belege. Schwach (dunkel in dunkel, Sockelschatten zwischen Bossen 0,48) -> Tor an.
                        # ANNAHME 0,35 = Mitte zwischen Schlitz in Putz (1122zb f00 z 34: 0,22/0,26) und DUNKEL-Grenze 0,6. 24.11.2026 abends (Regression merge-probe-30)
SCHAERFE_Q = 80        # Bezug = 80-%-Wert der sehenden Fotos (robust gegen ein einzelnes ueberscharfes/verrauschtes Foto)
RING_STEIN_MAX = 0.4   # Ring 0,1-0,3 m um den Kandidaten hoechstens so viel Steinfarbe: im Quader-/Eckquaderwerk sind dunkle Steine und Schattenfugen nicht vom Loch zu trennen
STEIN_MAX = 0.5        # Kandidat hoechstens so viel Steinfarbe (ortsteine.stein_putz_karte). ANNAHME ohne Messbeleg (Mehrheitsdefinition 'ueberwiegend Stein'); 1130a f00 z 34,5
                       # lag GENAU auf 0,50 (1129a: gebaut) - deshalb nur WEICHE Regel: ein Bestandsbauteil ueberstimmt sie (bestand_schutz), Verwurf dann nur per Rueckprojektion
WEICHE_REGELN = ("steinfarbe", "ring_stein", "mehrheit")   # Farb-/Mehrheitsregeln ohne Formmessung: kippen an Licht/Fotosatz (Tauschtest 30.11.2026), Bestandsschutz darf sie uebergehen
LOKAL_SUCHE_M = 0.5    # lokale Nachausrichtung (lokaler_versatz): Mosaikkasten bis 0,5 m gegen die Einzelfotos versetzt. Beleg 01.12.2026 Kette 1201c f01 Sued z 34:
                       # Mosaik 0,3-0,4 m ueber den Einzelfotos (Schlitze u -3,1/+2,7 und Zifferblatt gleich verschoben; fein.json Eckversatz 0,73-0,98 m); ANNAHME Obergrenze
                       # (groesser faengt Nachbarloecher gleicher Form ein); dazu nur EINDEUTIGER Umkreis (genau eine dunkle Komponente je Foto)
BESTAND_IOU = 0.39     # Zuordnung Kandidat <-> Bestandsbauteil und Bestandsbauteil <-> Rueckprojektionszone: IOU_MIN aus tools/bauteil_bestand_waechter.py (Herleitung dort)


def _L(rgb):
    """Helligkeit L (0..100) aus RGB uint8 (CIE-L* ueber die Luminanz, ohne cv2)."""
    a = np.asarray(rgb, np.float32) / 255.0
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4); Y = lin @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    return np.where(Y > 0.008856, 116.0 * np.cbrt(Y) - 16.0, 903.3 * Y)


def hintergrund(L, bel, c, fenster_m=HINTERGRUND_M, q=60):
    """Oertliche Hintergrundhelligkeit: q-%-Wert von L der belegten Zellen im Fenster (auf 0,1-m-Bloecken gerechnet, Luecken vom naechsten Block gefuellt)."""
    from scipy import ndimage as ndi
    k = max(1, int(round(0.1 / c))); H, W = L.shape; h, w = -(-H // k), -(-W // k)
    Lp = np.zeros((h * k, w * k), np.float32); Lp[:H, :W] = np.where(bel, L, 0); Bp = np.zeros((h * k, w * k), np.float32); Bp[:H, :W] = bel
    s = Lp.reshape(h, k, w, k).sum((1, 3)); n = Bp.reshape(h, k, w, k).sum((1, 3)); ok = n >= 0.3 * k * k
    if not ok.any(): return np.zeros_like(L)
    m = np.where(ok, s / np.maximum(n, 1), np.nan)
    idx = ndi.distance_transform_edt(~ok, return_distances=False, return_indices=True); m = m[tuple(idx)]
    b = ndi.percentile_filter(m, q, size=max(3, int(round(fenster_m / 0.1)) | 1))
    return np.repeat(np.repeat(b, k, 0), k, 1)[:H, :W]


def _komponenten(dk, c):
    from scipy import ndimage as ndi
    r = max(1, int(round(0.02 / c))); st = np.ones((2 * r + 1, 2 * r + 1), bool)
    dk = ndi.binary_closing(dk, st) & ndi.binary_dilation(dk, st)      # Schliessen 4 cm (Gitterstaebe), nicht ueber den Rand hinaus wachsen
    lab, n = ndi.label(dk, np.ones((3, 3), bool))
    return lab, n, ndi.find_objects(lab)


def _kasten(m, i0, j0, u0, z1, c):
    """Kasten (u0, u1, z0, z1) einer Maske (2-/98-%-Werte der Zellen, halbe Zelle Rand)."""
    ii, jj = np.nonzero(m); U = u0 + (j0 + jj + 0.5) * c; Z = z1 - (i0 + ii + 0.5) * c
    a, b = np.percentile(U, (2, 98)); e, f = np.percentile(Z, (2, 98))
    return float(a - c / 2), float(b + c / 2), float(e - c / 2), float(f + c / 2)


def arbeitsbild(fein, grob, fid, stufe=2):
    """(rgb, bel, aufl, R) - feines Mosaik + grobes, wo das feine leer ist. R = dict(u0, z1, c, F)."""
    kl, hell, rgb, daten, _ = O.mosaik_karte(fein, fid, stufe)
    if kl is None: return None
    FF = {F["id"]: F for F in json.load(open(os.path.join(fein, "fassaden.json")))["fassaden"]}; F = FF[fid]; rs = F["raster"]; c = float(rs["zelle"]) * stufe
    aufl = np.where(daten, float(rs["zelle"]), np.nan).astype(np.float32); rgb = rgb.copy(); bel = daten.copy(); info = dict(grob=None); cg = None
    if grob and os.path.exists(os.path.join(grob, f"ortho_{fid}.png")):
        g = O.grob_auf_raster(os.path.join(grob, f"ortho_{fid}.png"), grob, fid, kl.shape, float(rs["u0"]), float(rs["z1"]), c)
        if g is not None:
            r = O.ausrichten(kl, O.klassen(g), c)
            if r and r["einig"] >= 0.8:
                g = O.verschieben(g, r["dy"], r["dx"]); gm = (g.astype(np.int32).sum(2) > 30) & ~daten
                rgb[gm] = g[gm]; bel |= gm
                try: cg = float({x["id"]: x for x in json.load(open(os.path.join(grob, "fassaden.json")))["fassaden"]}[fid]["raster"]["zelle"])
                except Exception: cg = 0.05
                aufl[gm] = cg; info["grob"] = dict(versatz_m=[round(-r["dy"] * c, 2), round(r["dx"] * c, 2)], einig=r["einig"], zellen_m2=round(float(gm.sum()) * c * c, 1))
            else: info["grob"] = dict(verworfen=f"grobes Mosaik nicht aufs feine ausgerichtet ({r})")
    return rgb, bel, aufl, dict(u0=float(rs["u0"]), z1=float(rs["z1"]), c=c, F=F, stufe=stufe, info=info, form=kl.shape, kl=kl, grob_zelle=cg)


def _im_polygon(F, u, z):
    """Punkt im Fassadenpolygon (polys_uz) - sonst im u/z-Rahmen."""
    P = F.get("polys_uz")
    if not P: return F["u"][0] <= u <= F["u"][1] and F["z"][0] <= z <= F["z"][1]
    for poly in P:
        p = np.asarray(poly, float); x, y = p[:, 0], p[:, 1]; inn = False
        for k in range(len(p)):
            a, b = k, (k + 1) % len(p)
            if (y[a] > z) != (y[b] > z) and u < x[a] + (z - y[a]) * (x[b] - x[a]) / (y[b] - y[a]): inn = not inn
        if inn: return True
    return False


def kandidaten(rgb, bel, aufl, R, bekannt, druck=None, dunkel=DUNKEL, max_flaeche=MAX_FLAECHE, fuell_min=FUELL_MIN, ring_stein_max=RING_STEIN_MAX):
    """Dunkle kleine Komponenten des Arbeitsbilds. bekannt = [(u0, u1, z0, z1)] schon erfasste Oeffnungen. Liefert (kandidaten, verworfen) als Listen von dict."""
    from scipy import ndimage as ndi
    c = R["c"]; druck = druck if druck is not None else O.druck_m(1.0)
    L = _L(rgb); bg = hintergrund(L, bel, c)
    a = rgb.astype(np.float32); blau = ((a[..., 2] - a[..., 0]) / (a.sum(2) + 1.0) > 0.03) & (a[..., 2] - a[..., 0] > 12)   # Himmel/blaue Flaechen sind kein Loch; dunkle Zellen haben keinen verlaesslichen Farbton (Rauschen) - nur deutlich blau zaehlt
    dk = bel & ~blau & (L <= dunkel * bg) & (bg > 0)
    lab, n, sl = _komponenten(dk, c)
    leer = ndi.binary_dilation(~bel, np.ones((5, 5), bool))
    stein, _ = O.stein_putz_karte(rgb)                                                               # Sandstein (rot/braun) bleibt auch im Schatten farbig - ein Loch nicht
    nr0, nr1 = max(1, int(round(0.10 / c))), max(2, int(round(0.30 / c)))
    out, weg = [], []
    for q, s in enumerate(sl, 1):
        if s is None: continue
        m = lab[s] == q; nz = int(m.sum())
        if nz * c * c < druck * druck: continue                                                      # Rauschen unter dem Druckmass: nicht einmal berichten
        u0, u1, z0, z1 = _kasten(m, s[0].start, s[1].start, R["u0"], R["z1"], c); b, h = u1 - u0, z1 - z0
        au = float(np.nanmedian(aufl[s][m])) if np.isfinite(aufl[s][m]).any() else 0.05
        k = dict(u0=round(u0, 3), u1=round(u1, 3), z0=round(z0, 3), z1=round(z1, 3), aufloesung_m=round(au, 3), L=round(float(np.median(L[s][m])), 1), hintergrund_L=round(float(np.median(bg[s][m])), 1))
        fuell = nz * c * c / max(b * h, 1e-9); k["fuellung"] = round(fuell, 2)
        min_s = max(druck, 2 * au)
        # Ring 0,10-0,30 m um die Komponente: das Loch muss auch gegen seine UNMITTELBARE Umgebung dunkel sein (dunkler Stein neben dunklem Stein ist keins)
        i0_, i1_ = max(0, s[0].start - nr1), min(L.shape[0], s[0].stop + nr1); j0_, j1_ = max(0, s[1].start - nr1), min(L.shape[1], s[1].stop + nr1)
        M = lab[i0_:i1_, j0_:j1_] == q; dist = ndi.distance_transform_edt(~M); rg = (dist >= nr0) & (dist <= nr1) & bel[i0_:i1_, j0_:j1_]
        L_ring = float(np.median(L[i0_:i1_, j0_:j1_][rg])) if rg.sum() >= 10 else float("nan"); k["ring_L"] = round(L_ring, 1)
        st_ant = float(stein[s][m].mean()); k["stein_anteil"] = round(st_ant, 2)
        st_ring = float(stein[i0_:i1_, j0_:j1_][rg].mean()) if rg.sum() >= 10 else 1.0; k["ring_stein"] = round(st_ring, 2)
        # 30.11.2026 (Kette 1130a, Bestand-Tor rc 5): ALLE Gruende je Regel sammeln (nicht nur den ersten) - der Bestandsschutz (bestand_schutz) darf nur eine
        # WEICHE Regel (Farbe/Mehrheit, WEICHE_REGELN) uebergehen; die harten danach (angeschnitten, Polygon, bekannte Oeffnung, Ring nicht dunkel) muessen ausgewertet sein.
        gr = []
        if min(b, h) < min_s: gr.append(("zu_schmal", f"zu schmal ({min(b, h):.2f} m < {min_s:.2f} m = max(Druckmass, 2 Zellen bei {au * 100:.0f} cm))"))
        if b * h > max_flaeche: gr.append(("zu_gross", f"zu gross ({b * h:.2f} m2 > {max_flaeche} m2: Fall des Erkenners)"))
        if fuell < fuell_min: gr.append(("fuellung", f"fuellt den Kasten nur zu {fuell * 100:.0f} % (Schatten/Fuge, kein Loch)"))
        if st_ant >= STEIN_MAX: gr.append(("steinfarbe", f"fuellt zu {st_ant * 100:.0f} % Steinfarbe (dunkler Sandstein/Fuge, kein Loch)"))
        if st_ring >= ring_stein_max: gr.append(("ring_stein", f"liegt im Mauerwerk (Ring zu {st_ring * 100:.0f} % Stein): dunkler Stein/Schatten dort nicht vom Loch zu trennen - Fall des Erkenners (Gewaende)"))
        if not (k["L"] <= dunkel * L_ring): gr.append(("ring_hell", f"gegen den Ring 0,1-0,3 m nicht dunkel (L {k['L']:.0f} gegen {L_ring:.0f})"))
        if (leer[s] & m).any(): gr.append(("angeschnitten", "beruehrt Zellen ohne Foto (angeschnitten)"))
        if not _im_polygon(R["F"], (u0 + u1) / 2, (z0 + z1) / 2): gr.append(("polygon", "ausserhalb des Fassadenpolygons"))
        if any(min(u1, x[1]) > max(u0, x[0]) and min(z1, x[3]) > max(z0, x[2]) for x in bekannt): gr.append(("bekannt", "in bekannter Oeffnung (Fensterliste/Erkennerkasten)"))
        if gr: weg.append(dict(k, grund=gr[0][1], regeln=[g[0] for g in gr]))
        else: out.append(k)
    return out, weg


def _iou(a, b):
    """IoU zweier Kaesten (u0, u1, z0, z1) - tools/bestandsschutz.iou (wie bauteil_bestand_waechter.iou)."""
    return BS.iou(a, b)


def bestand_laden(pfad):
    """Bestandsbauteile (modelle/<objekt>/bestand/bauteile.json) der Familie fenster -> (liste, audit-ordner des Bestands); generisch tools/bestandsschutz.py."""
    return BS.bestand_laden(pfad, "fenster")


def rueckprojektion_laden(pfad):
    """Urteile der EINEN Rueckprojektion am BESTANDSMODELL -> Zonen mit Wandkasten (tools/bestandsschutz.rueckprojektion_laden). Fenster brauchen den Kasten:
    Zonen nur mit Namen (ohne u) fallen hier weg."""
    return [z for z in BS.rueckprojektion_laden(pfad) if z["u0"] is not None]


def bestand_schutz(k, fid, bestand, rp, iou_min=BESTAND_IOU):
    """BESTANDSSCHUTZ (30.11.2026, Spec Invariante 7 'eine Rueckprojektion entscheidet'): ein Kandidat, den nur eine WEICHE Regel (WEICHE_REGELN: Farbe/Mehrheit)
    verwirft und der ein Fenster des besten Stands deckt (gleiche Fassade, IoU >= iou_min), wird NICHT still verworfen. Verwurf nur, wenn die Rueckprojektion
    des Bestandsmodells fuer dieses Bauteil 'erfunden' meldet. Mechanik generisch in tools/bestandsschutz.schutz (auch linien_bauteile)."""
    return BS.schutz(k, fid, bestand, rp, iou_min, rp_min=iou_min)


def kanten_im_foto(rgb, i0, i1, j0, j1, R, k, dunkel=DUNKEL, ring=(0.15, 0.45)):
    """Dunkle Komponente nahe der Mitte des Kastens k im Ausschnitt eines Einzelfotos -> (u0, u1, z0, z1) oder None. Hintergrund = Median des Rings um den Kasten."""
    from scipy import ndimage as ndi
    c = R["c"]; A = rgb[i0:i1, j0:j1]; bel = A.astype(np.int32).sum(2) > 30
    II, JJ = np.mgrid[i0:i1, j0:j1]; U = R["u0"] + (JJ + 0.5) * c; Z = R["z1"] - (II + 0.5) * c
    du = np.maximum(np.maximum(k["u0"] - U, U - k["u1"]), 0); dz = np.maximum(np.maximum(k["z0"] - Z, Z - k["z1"]), 0); d = np.hypot(du, dz)
    inn = d == 0; rg = (d >= ring[0]) & (d <= ring[1])
    if (bel & inn).mean() < 0.9 * inn.mean() or (bel & rg).sum() < 0.5 * rg.sum(): return None                 # sieht die Zone / ihren Ring nicht
    L = _L(A); Lr = float(np.median(L[bel & rg]))
    lab, n, sl = _komponenten(bel & (L <= dunkel * Lr) & (d <= max(k["u1"] - k["u0"], k["z1"] - k["z0"]) * 0.25 + 2 * c), c)
    mu, mz = (k["u0"] + k["u1"]) / 2, (k["z0"] + k["z1"]) / 2; best = None
    for q, s in enumerate(sl, 1):
        if s is None: continue
        m = lab == q
        if m.sum() < 4: continue
        cu, cz = float(U[m].mean()), float(Z[m].mean())
        if not (k["u0"] <= cu <= k["u1"] and k["z0"] <= cz <= k["z1"]): continue
        w = float(m.sum()) / (1.0 + np.hypot(cu - mu, cz - mz))
        if best is None or w > best[0]: best = (w, m)
    if best is None: return "dunkel_fehlt"
    return _kasten(best[1], i0, j0, R["u0"], R["z1"], c)


def schaerfe(rgb, maske=None):
    """Oertliche Bildschaerfe eines Ausschnitts: Varianz des Laplace-Bilds der Helligkeit L auf belegten Zellen (2 Zellen vom Rand weg). None = zu wenig Zellen."""
    from scipy import ndimage as ndi
    L = _L(rgb); bel = (np.asarray(rgb).astype(np.int32).sum(2) > 30) if maske is None else maske
    er = ndi.binary_erosion(bel, np.ones((5, 5), bool))
    if er.sum() < 20: return None
    return float(ndi.laplace(L)[er].var())


def scharfe_auswahl(werte, anteil=SCHAERFE_MIN, q=SCHAERFE_Q):
    """UNSCHAERFE-TOR fuer Formbelege (24.11.2026): werte = Schaerfe je Foto (None = unbekannt -> zaehlt). Bezug = q-%-Wert der bekannten Werte (die scharfen
    Fotos dieser Stelle), unscharf = unter anteil x Bezug. Liefert (Liste True = scharf, Bezug)."""
    v = [x for x in werte if x is not None]
    if len(v) < 2: return [True] * len(werte), None
    ref = float(np.percentile(v, q))
    return [x is None or ref <= 0 or x >= anteil * ref for x in werte], ref


def tor_schaerfe(k, schaerfe_min=SCHAERFE_MIN, kontrast_stark=KONTRAST_STARK):
    """(schaerfe_min fuer bestaetigen, Text): Unschaerfe-Tor nur, wenn der Kandidat im Mosaik SCHWACHEN Kontrast hat (L > kontrast_stark x Ring-L).
    Unschaerfe mittelt Loch und Umgebung und senkt den Kontrast - sie macht aus Schattenfugen zwischen dunklen Steinen ein 'Loch' (Sockel f04, 0,48), aber
    kein Loch, das ~3x dunkler ist als heller Putz ringsum (Schlitze f00 z 34, 0,22/0,26). Ring-L unbekannt -> Tor an."""
    if schaerfe_min <= 0: return 0.0, "aus (--schaerfe 0)"
    rl = k.get("ring_L"); kontrast = k["L"] / rl if rl and np.isfinite(rl) and rl > 0 else 1.0
    if kontrast > kontrast_stark: return schaerfe_min, f"an (Kontrast Loch/Ring {kontrast:.2f} > {kontrast_stark})"
    return 0.0, f"aus (Kontrast Loch/Ring {kontrast:.2f} <= {kontrast_stark}: Unschaerfe erzeugt kein so dunkles Loch, unscharfe Fotos zaehlen)"


def mosaik_parallaxe(k, andere, min_fotos=3, tol=TOL_FORM):
    """08.12.2026 KLASSEN-MELDER 'Mosaik weicht von der Einzelfoto-Formfamilie ab' (Kurzkette 220518, West-Fix Messflaeche = Koerper): Schlitz f03 u 4,17-4,46
    z 19,74-19,90 (Bestand, Vorlauf 17 von 18 Einzelfotos) verschwand - das Wandbild zeigte ihn verschmiert (0,28 x 0,10 m), 7 scharfe Einzelfotos sahen
    einig 0,28-0,32 x 0,16-0,18 m ('andere Form'), Formfamilie 0 von 18 -> still verworfen. Gleiches Muster Rahmenband bogen_gewaende f00 8 -> 6 von 16,
    f01 14 -> 6 von 28. Ursache-Klasse: liegt die Messflaeche nicht auf der Wand, verschiebt jedes Foto das Merkmal um dw x tan(Blick) anders - das
    Mosaik mittelt die Lagen zu einem kleineren/helleren Fleck, die Einzelfotos bleiben scharf und unter sich einig. Das ist kein Beleg gegen das Loch,
    sondern ein Messflaechen-/Parallaxen-Befund. Hier NUR Meldung (kein Bau, kein Tor gelockert): andere = [(b, h)] der scharfen Fotos mit 'andere Form'.
    -> dict(n, b, h, mosaik_b, mosaik_h) wenn >= min_fotos davon untereinander einig sind (je +-tol um ihren Median, wie die Formfamilie), sonst None."""
    if len(andere) < min_fotos: return None
    A = np.array(andere, float); mb, mh = np.median(A[:, 0]), np.median(A[:, 1])
    ein = [(b, h) for b, h in andere if abs(b - mb) <= tol * mb and abs(h - mh) <= tol * mh]
    if len(ein) < min_fotos: return None
    return dict(n=len(ein), b=round(float(mb), 3), h=round(float(mh), 3), mosaik_b=round(k["u1"] - k["u0"], 3), mosaik_h=round(k["z1"] - k["z0"], 3))


def bestaetigen(k, fotos, R, min_fotos=3, tol=TOL_FORM, schaerfe_min=SCHAERFE_MIN, andere=None):
    """Mehrfoto-Kanten: je Einzelfoto (im Mosaikrahmen, ortsteine.einzeln_vereinen) Kanten der dunklen Komponente. Liefert (anzahl, gesehen, kanten-Median, streuung, je_foto).
    UNSCHAERFE-TOR (24.11.2026, Befund 1122zb fenster_f04: 'Fenster' 0,39 x 0,26 m am Sockel zwischen Bossenquadern, 11 von 18 Fotos - davon 7 von 8 Videobildern,
    aber nur 5 von 10 scharfen Fotos; das Detailbild zeigte ein verwaschenes Videobild): ein Foto, das die Stelle deutlich unschaerfer zeigt als die scharfen
    (Laplace-Varianz < schaerfe_min x q-%-Wert der sehenden Fotos), stimmt NICHT mit - weder als Beleg noch als 'gesehen'. Bewegungs-/Fokusunschaerfe verschmilzt
    Schatten zwischen Steinen zu einem dunklen 'Loch'. schaerfe_min=0 schaltet das Tor ab."""
    c = R["c"]; ru = max(0.5, 0.5 * (k["u1"] - k["u0"])); rz = max(0.5, 0.5 * (k["z1"] - k["z0"])); H, W = R["form"]
    i0 = max(0, int((R["z1"] - k["z1"] - rz) / c)); i1 = min(H, int((R["z1"] - k["z0"] + rz) / c) + 1)
    j0 = max(0, int((k["u0"] - ru - R["u0"]) / c)); j1 = min(W, int((k["u1"] + ru - R["u0"]) / c) + 1)
    b, h = k["u1"] - k["u0"], k["z1"] - k["z0"]; ja, je = [], {}; gesehen = 0
    roh = []
    for e in fotos:
        a = e["rgb"] if not (e.get("dy") or e.get("dx")) else O.verschieben(e["rgb"], e["dy"], e["dx"])
        fm = e.get("fein_maske"); ci, cj = (i0 + i1) // 2, (j0 + j1) // 2
        au = c if (fm is not None and fm[ci, cj]) else max(c, R.get("grob_zelle") or c)     # Aufloesung dieses Fotos am Kasten (fein = Arbeitszelle, sonst grobe Zelle)
        r = kanten_im_foto(a, i0, i1, j0, j1, R, k)
        nm = os.path.splitext(os.path.basename(e["datei"]))[0]
        if r is None: continue
        roh.append((nm, r, au, schaerfe(a[i0:i1, j0:j1]) if schaerfe_min > 0 else None))
    scharf, ref = scharfe_auswahl([x[3] for x in roh], schaerfe_min) if schaerfe_min > 0 else ([True] * len(roh), None)
    for (nm, r, au, s_), sch in zip(roh, scharf):
        if not sch: je[nm] = f"unscharf (Schaerfe {s_ / ref * 100:.0f} % der scharfen Fotos) - stimmt nicht mit"; continue
        gesehen += 1
        if r == "dunkel_fehlt": je[nm] = "sieht die Zone, kein dunkles Loch"; continue
        tb, th = max(tol * b, 2 * au), max(tol * h, 2 * au); bb, hh = r[1] - r[0], r[3] - r[2]
        if abs(bb - b) <= tb and abs(hh - h) <= th: ja.append(r); je[nm] = "bestaetigt"
        else:
            je[nm] = f"andere Form {bb:.2f} x {hh:.2f} m"
            if andere is not None: andere.append((bb, hh))                    # 08.12.2026 mosaik_parallaxe (Meldung)
    if not ja: return 0, gesehen, None, None, je
    A = np.array(ja); med = np.median(A, 0); st = A.std(0) if len(A) > 1 else np.zeros(4)
    return len(ja), gesehen, [round(float(x), 3) for x in med], [round(float(x), 3) for x in st], je


def lokaler_versatz(k, fotos, R, such_m=LOKAL_SUCHE_M, tol=TOL_FORM, dunkel=DUNKEL, min_fotos=2):
    """LOKALE NACHAUSRICHTUNG des Mosaikkastens an den Einzelfotos (01.12.2026, Befund TOR42 Kette 1201c: Schlitz f01 Sued u -3,05 z 34,3 'fehlt gegenueber
    Bestand'). Das feine Mosaik ortho_<fid>_fein.png ist eine Homographie aufs Bezugsfoto (fein.json f01: Eckversatz 0,73-0,98 m); die Einzelfotos werden nur
    GLOBAL darauf verschoben (ortsteine.ausrichten). Oben am Turm lag das Mosaik 0,3-0,4 m hoeher als alle Einzelfotos - der Kandidatenkasten verfehlte das
    Loch, bestaetigen() fand den Schwerpunkt nicht im Kasten ('kein dunkles Loch', 1 von 5) und die Formfamilie verwarf ein echtes Fenster.
    Hier: je Foto dunkle Komponenten GLEICHER FORM (Breite/Hoehe wie bestaetigen, +-tol) im Umkreis such_m des Kastens -> Versatz; Konsens = der Versatz, den die
    meisten Fotos (>= min_fotos) innerhalb r_t teilen. Liefert dict(du, dz, fotos) oder None (kein Konsens / Versatz unter 2 Zellen). Das Urteil faellt danach
    unveraendert in bestaetigen() am verschobenen Kasten (Formfamilie >= 3, Mehrheit) - ein Stein/Schatten, den nur das Licht dunkel macht, bleibt verworfen."""
    from scipy import ndimage as ndi  # noqa: F401  (Komponenten ueber _komponenten)
    c = R["c"]; H, W = R["form"]; b, h = k["u1"] - k["u0"], k["z1"] - k["z0"]; mu, mz = (k["u0"] + k["u1"]) / 2, (k["z0"] + k["z1"]) / 2
    rand = such_m + 0.45
    i0 = max(0, int((R["z1"] - k["z1"] - rand) / c)); i1 = min(H, int((R["z1"] - k["z0"] + rand) / c) + 1)
    j0 = max(0, int((k["u0"] - rand - R["u0"]) / c)); j1 = min(W, int((k["u1"] + rand - R["u0"]) / c) + 1)
    if i1 - i0 < 3 or j1 - j0 < 3: return None
    je = []
    for e in fotos:
        a = e["rgb"] if not (e.get("dy") or e.get("dx")) else O.verschieben(e["rgb"], e["dy"], e["dx"])
        A = a[i0:i1, j0:j1]; bel = A.astype(np.int32).sum(2) > 30
        if bel.mean() < 0.5: continue                                                                  # sieht den Umkreis nicht
        fm = e.get("fein_maske"); ci, cj = (i0 + i1) // 2, (j0 + j1) // 2
        au = c if (fm is not None and fm[ci, cj]) else max(c, R.get("grob_zelle") or c)
        L = _L(A); Lr = float(np.median(L[bel]))
        lab, n, sl = _komponenten(bel & (L <= dunkel * Lr), c); cand = []; dunkle = 0
        for q, s in enumerate(sl, 1):
            if s is None: continue
            m = lab == q
            if m.sum() < 4: continue
            u0_, u1_, z0_, z1_ = _kasten(m, i0, j0, R["u0"], R["z1"], c)
            du, dz = (u0_ + u1_) / 2 - mu, (z0_ + z1_) / 2 - mz
            if np.hypot(du, dz) > such_m: continue
            dunkle += 1
            if abs((u1_ - u0_) - b) > max(tol * b, 2 * au) or abs((z1_ - z0_) - h) > max(tol * h, 2 * au): continue
            cand.append((du, dz))
        # EINDEUTIG: nur ein Foto mit GENAU EINER dunklen Komponente im Suchumkreis zaehlt - im Mauerwerk (dunkle Steine, Schattenfugen; 1201c f01 Ecke z 28:
        # 2-4 Komponenten je Foto) ist der Versatz nicht bestimmbar und die Suche wuerde einen Nachbarschatten gleicher Form einfangen
        if dunkle == 1 and cand: je.append(cand)
    if len(je) < min_fotos: return None
    r_t = max(2 * c, 0.25 * min(b, h)); best = None
    for cand in je:
        for o in cand:
            sup = [min(cs, key=lambda p: np.hypot(p[0] - o[0], p[1] - o[1])) for cs in je]
            sup = [p for p in sup if np.hypot(p[0] - o[0], p[1] - o[1]) <= r_t]
            sc = (len(sup), -float(np.hypot(*o)))
            if best is None or sc > best[0]: best = (sc, sup)
    if best is None or best[0][0] < min_fotos: return None
    du, dz = float(np.median([p[0] for p in best[1]])), float(np.median([p[1] for p in best[1]]))
    if np.hypot(du, dz) < 2 * c: return None
    return dict(du=round(du, 3), dz=round(dz, 3), fotos=len(best[1]))


def eintrag(k, n, gesehen, kanten, streuung, npz, fenster_tiefe=0.12):
    u0, u1, z0, z1 = kanten
    e = dict(u0=u0, u1=u1, z0=z0, z1=z1, teiler=[], kaempfer=None, scheiben=1, stimmen_min=int(n), sprossen=[], bogen=dict(form="gerade", kaempfer=z1, scheitel=z1),
             klein=True, aufloesung_m=k["aufloesung_m"], form_quelle=f"{n} von {gesehen} Einzelfotos (Mehrfoto-Kanten, Streuung u0/u1/z0/z1 {streuung} m)" + (f"; {k['fotos_unscharf']} unscharfe Fotos zaehlen nicht" if k.get("fotos_unscharf") else "")
             + (f"; Mosaikkasten lokal an den Einzelfotos nachausgerichtet (du {k['lokal_versatz']['du']:+.2f} dz {k['lokal_versatz']['dz']:+.2f} m, Konsens {k['lokal_versatz']['fotos']} Fotos)" if k.get("mosaik_kasten") else ""),
             quelle="schlitze_wandbild: dunkle kleine Komponente im Wandbild (fein, sonst grob) ohne Erkennerkasten, Kanten = Median der Einzelfoto-Kanten",
             loch=dict(u0=u0, u1=u1, z0=z0, z1=z1, L=k["L"], wand_L=k["hintergrund_L"], fuellung=k["fuellung"], quelle="schlitze_wandbild: Mehrfoto-Kanten der dunklen Komponente"),
             # 01.12.2026 BAUWEISE (Befund 1130d: 'Loch/Gewaende nachgezogen' ungemessen): Lochkasten = Median der Kanten aus n bestaetigenden Einzelfotos -> Foto-Messung als Feld
             gestalt_quelle=__import__("gestalt_quelle").messung("schlitze_wandbild", n_fotos=int(n), fotos_gesehen=int(gesehen), streuung_m=streuung))
    t = None
    try:
        import loch_gewaende as LG
        _, t = LG.sweep_werte(npz, None, e)
    except Exception: t = None
    s_ = None
    if t is not None:                                                   # 30.11.2026 (Blindpruefung Befund 11, Fenster Sued z 23,6: 0,050 m = EINE Sweep-Stufe -> Strich statt Fenster)
        import sweep_aufloesung as SA
        s_ = SA.stufe(npz["w"], npz["gut"])
        if not SA.aufgeloest(t, s_): e["tiefe_unaufgeloest"] = dict(wert=t, stufe=s_, faktor=SA.AUFLOESUNG_FAKTOR); t = None
    if t is not None: e["tiefe"] = t; e["tiefe_quelle"] = "Ebenen-Sweep: Loch gegen den Wandring (loch_gewaende.sweep_werte)"
    elif e.get("tiefe_unaufgeloest"):
        e["tiefe"] = fenster_tiefe; e["tiefe_quelle"] = (f"ANNAHME {fenster_tiefe} m: Sweep-Lochtiefe {e['tiefe_unaufgeloest']['wert']} m liegt unter der Aufloesung "
                                                          f"({SA.AUFLOESUNG_FAKTOR} x Stufe {s_} m, tools/sweep_aufloesung.py); Bau mindestens Druckmindestmass")
    else: e["tiefe"] = fenster_tiefe; e["tiefe_quelle"] = f"ANNAHME {fenster_tiefe} m (Sweep im Loch nicht messbar); Bau mindestens Druckmindestmass"
    return e


def bekannte_kaesten(F, E, fid, pruef=None, verworfen=None):
    """Schon erfasste Oeffnungen: Fensterliste (Eintrag, Zone vorher, Nische) + Erkennerkaesten tuer/bogen/uhr (Bau ueber andere Stufen).
    pruef(x) -> dict(gilt, grund) (erkennerkasten_pruefen.pruefen): 'tuer'-Kaesten ohne Oeffnungsbeleg im Wandbild sperren nichts (24.11.2026, 1122zb f04:
    zwei falsche Tuerkaesten 1,6 x 5,9 m auf weissem Putz sperrten drei echte Schlitze); sie landen mit Grund in 'verworfen' (Liste) und im Bericht."""
    out = []
    for e in (F or {}).get("fenster", []):
        out.append((e["u0"], e["u1"], e["z0"], e["z1"]))
        for key in ("zone_vorher",):
            z = (e.get("loch") or {}).get(key)
            if z: out.append((z["u0"], z["u1"], z["z0"], z["z1"]))
        N = e.get("nische")
        if isinstance(N, dict) and all(x in N for x in ("u0", "u1", "z0", "z1")): out.append((N["u0"], N["u1"], N["z0"], N["z1"]))
    for x in ((E or {}).get(fid) or {}).get("elemente", []):
        if x.get("klasse") in ("tuer", "bogen", "uhr") and x.get("stimmen", 3) >= 3:
            if pruef is not None and x.get("klasse") == "tuer":
                r = pruef(x)
                if not r.get("gilt", True):
                    if verworfen is not None: verworfen.append(dict(klasse=x["klasse"], kasten=[round(x[k], 3) for k in ("u0", "u1", "z0", "z1")], stimmen=x.get("stimmen"), grund=r.get("grund")))
                    continue
            out.append((x["u0"], x["u1"], x["z0"], x["z1"]))
    return out


def fotos_laden(fein, grob, fid, R, max_versatz=1.5, min_einig=0.8):
    """Einzelfotos im Mosaikrahmen (fein ausgerichtet; grob je Foto darunter), je Foto einmal."""
    kl = R["kl"]; c = R["c"]
    fs = sorted(glob.glob(os.path.join(fein, f"ortho_{fid}_einzeln", "*.png")))
    gut = []
    for e in O.einzeln_laden(fs, kl.shape, R["stufe"]):
        r = O.ausrichten(kl, e["kl"], c, max_m=max_versatz)
        if r and r["einig"] >= min_einig: e.update(r); gut.append(e)
    gr = O.grob_einzeln_laden(grob, fid, kl.shape, R["u0"], R["z1"], c) if grob else []
    return O.einzeln_vereinen(gut, gr, kl, c, max_m=max_versatz, min_einig=min_einig) if gr else \
        [dict(e, fein_maske=O.verschieben(e["rgb"], e["dy"], e["dx"]).astype(np.int32).sum(2) > 30) for e in gut]


def kontrollbild(rgb, R, neu, weg, bekannt, pfad, max_px=1400, kasten_weg=()):
    from PIL import Image, ImageDraw
    im = Image.fromarray(rgb); d = ImageDraw.Draw(im); c = R["c"]
    P = lambda u, z: ((u - R["u0"]) / c, (R["z1"] - z) / c)
    for x in bekannt: d.rectangle([P(x[0], x[3]), P(x[1], x[2])], outline=(150, 150, 150), width=2)
    for x in kasten_weg:                                                  # verworfene Erkennerkaesten (orange): Flaeche freigegeben
        k = x["kasten"]; d.rectangle([P(k[0], k[3]), P(k[1], k[2])], outline=(255, 150, 0), width=2); d.text(P(k[0], k[3]), "Erkennerkasten verworfen", fill=(255, 150, 0))
    for x in weg:
        if x.get("grund", "").startswith(("zu schmal", "zu gross", "fuellt")): continue      # Massenfunde (Fugen, Schatten) nicht zeichnen
        d.rectangle([P(x["u0"] - 0.05, x["z1"] + 0.05), P(x["u1"] + 0.05, x["z0"] - 0.05)], outline=(255, 0, 0), width=2)
    for x in neu:
        d.rectangle([P(x["u0"] - 0.08, x["z1"] + 0.08), P(x["u1"] + 0.08, x["z0"] - 0.08)], outline=(0, 230, 0), width=4)
        d.text(P(x["u1"] + 0.15, x["z1"]), f"{x['u1'] - x['u0']:.2f}x{x['z1'] - x['z0']:.2f} m {x['stimmen_min']} Fotos", fill=(0, 160, 0))
    s = max_px / max(im.size)
    if s < 1: im = im.resize((int(im.size[0] * s), int(im.size[1] * s)))
    im.convert("RGB").save(pfad, quality=88)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("fenster"); ap.add_argument("ordner"); ap.add_argument("fein"); ap.add_argument("--nur", nargs="*"); ap.add_argument("--aus")
    ap.add_argument("--min_fotos", type=int, default=3, help="Formfamilie: so viele Einzelfotos muessen die Form bestaetigen")
    ap.add_argument("--mehrheit", type=float, default=MEHRHEIT, help="Anteil der sehenden Fotos, die bestaetigen muessen")
    ap.add_argument("--fenster_tiefe", type=float, default=0.12, help="ANNAHME wie nischen_fenster/loch_gewaende")
    ap.add_argument("--schaerfe", type=float, default=SCHAERFE_MIN, help="Unschaerfe-Tor: Foto stimmt nur ab so viel x Bezugsschaerfe mit (0 = aus)")
    ap.add_argument("--kontrast_stark", type=float, default=KONTRAST_STARK, help="Unschaerfe-Tor nur, wenn Loch-L > so viel x Ring-L (schwacher Kontrast); 0 = Tor immer (Stand merge-probe-30)")
    ap.add_argument("--ohne_kastenpruefung", action="store_true", help="Erkennerkaesten ungeprueft als bekannt nehmen (Stand vor 24.11.2026, nur Vergleich)")
    ap.add_argument("--bestand", default=None, help="Bestandsbauteile (bauteile.json) fuer den Bestandsschutz; Standard: <objekt>/bestand/bauteile.json, wenn die Fensterliste in <objekt>/audit liegt; '' = aus")
    ap.add_argument("--rueckprojektion", default=None, help="Urteile der Rueckprojektion AM BESTANDSMODELL (endmodell_tor.json-Form); Standard: endmodell_tor.json im 'audit'-Ordner des Bestands")
    a = ap.parse_args(argv)
    aus = a.aus or os.path.dirname(os.path.abspath(a.fenster)); os.makedirs(aus, exist_ok=True)
    bp = a.bestand
    if bp is None:
        d_ = os.path.dirname(os.path.abspath(a.fenster)); bp = os.path.join(os.path.dirname(d_), "bestand", "bauteile.json") if os.path.basename(d_) == "audit" else ""
    bestand, b_audit = bestand_laden(bp)
    rpp = a.rueckprojektion if a.rueckprojektion is not None else (os.path.join(b_audit, "endmodell_tor.json") if b_audit else "")
    rp = rueckprojektion_laden(rpp)
    print(f"BESTANDSSCHUTZ: {len(bestand)} Bestandsfenster aus {bp or '-'}; Rueckprojektion am Bestand: {len(rp)} Zonen mit Wandkasten aus {rpp or '-'}")
    J = json.load(open(a.fenster)) if os.path.exists(a.fenster) else {}
    try: E = json.load(open(os.path.join(a.ordner, "elemente.json")))["fassaden"]
    except Exception: E = {}
    FF = json.load(open(os.path.join(a.fein, "fassaden.json")))["fassaden"]
    bericht = {}; n_neu = 0
    for Fd in FF:
        fid = Fd["id"]
        if a.nur and fid not in a.nur: continue
        ab = arbeitsbild(a.fein, a.ordner, fid)
        if ab is None: bericht[fid] = dict(grund="kein feines Wandbild"); continue
        rgb, bel, aufl, R = ab
        nz = os.path.join(a.ordner, f"tiefe_{fid}.npz"); npz = dict(np.load(nz)) if os.path.exists(nz) else None
        ek_weg = []     # 24.11.2026: Erkennerkaesten erst pruefen (erkennerkasten_pruefen), falsche geben ihre Flaeche frei
        pruef = None if a.ohne_kastenpruefung else (lambda x: EK.pruefen(rgb, bel, R["u0"], R["z1"], R["c"], (x["u0"], x["u1"], x["z0"], x["z1"]), x["klasse"], npz, R["F"]))
        bek = bekannte_kaesten(J.get(fid), E, fid, pruef, ek_weg)
        for x in ek_weg: print(f"{fid} Erkennerkasten {x['klasse']} u {x['kasten'][0]:.2f}-{x['kasten'][1]:.2f} z {x['kasten'][2]:.2f}-{x['kasten'][3]:.2f} VERWORFEN (gibt Flaeche frei): {x['grund'][:160]}")
        kand, weg = kandidaten(rgb, bel, aufl, R, bek)
        # BESTANDSSCHUTZ: Kandidaten, die NUR weiche Regeln verwerfen und ein Bestandsfenster decken, laufen trotzdem durch die Mehrfoto-Kanten (Formfamilie bleibt hart)
        schutz = []
        for k in list(weg):
            if k.get("regeln") and all(r in WEICHE_REGELN for r in k["regeln"]):
                bs = bestand_schutz(k, fid, bestand, rp)
                if bs: weg.remove(k); k["bestand_schutz"] = bs; schutz.append(k)
        neu = []; geschuetzt = []
        if kand or schutz:
            fotos = fotos_laden(a.fein, a.ordner, fid, R)
            for k in kand + schutz:
                tor, k["unschaerfe_tor"] = tor_schaerfe(k, a.schaerfe, a.kontrast_stark)   # Unschaerfe-Tor nur fuer schwachen Kontrast (siehe KONTRAST_STARK)
                andere_ = []
                n, ges, kanten, st, je = bestaetigen(k, fotos, R, a.min_fotos, schaerfe_min=tor, andere=andere_)
                if n < a.min_fotos or n < a.mehrheit * ges:
                    # 01.12.2026 TOR42: Mosaik oertlich gegen die Einzelfotos versetzt -> Kasten an den Einzelfotos nachausrichten, Urteil dann unveraendert
                    lv = lokaler_versatz(k, fotos, R)
                    if lv:
                        k2 = dict(k, u0=round(k["u0"] + lv["du"], 3), u1=round(k["u1"] + lv["du"], 3), z0=round(k["z0"] + lv["dz"], 3), z1=round(k["z1"] + lv["dz"], 3))
                        r2 = bestaetigen(k2, fotos, R, a.min_fotos, schaerfe_min=tor)
                        k["lokal_versatz"] = dict(lv, fotos_bestaetigt_vorher=n, fotos_bestaetigt_nachher=r2[0])
                        # 07.12.2026 (Sammel-Kurzkette 1207a, Sued f01 u 2,5-2,9 z 33,8-34,7 'fehlt'): auch bei GLEICHER Bestaetigung gilt die Lage der Einzelfotos
                        # (Konsens >= 2 Fotos) statt der Mosaiklage - sonst blieb der Kasten 0,25 m zu tief, der Bestandsschutz (IoU) griff nicht. Test (e) in
                        # tests/test_schlitze_lokal_versatz.py. Weniger Bestaetigung am verschobenen Kasten -> Mosaiklage bleibt.
                        if r2[0] >= n and r2[0] > 0:
                            k["mosaik_kasten"] = [k["u0"], k["u1"], k["z0"], k["z1"]]
                            k.update({x: k2[x] for x in ("u0", "u1", "z0", "z1")}); n, ges, kanten, st, je = r2
                k.update(fotos_bestaetigt=n, fotos_gesehen=ges, je_foto=je, fotos_unscharf=sum(1 for v in je.values() if v.startswith("unscharf")))
                if n < a.min_fotos:
                    k["grund"] = f"Formfamilie nur in {n} von {ges} Einzelfotos bestaetigt (< {a.min_fotos})" + (" [Bestandsschutz greift nicht: Formfamilie ist hart]" if k.get("bestand_schutz") else "")
                    mp_ = mosaik_parallaxe(k, andere_, a.min_fotos)
                    if mp_:   # 08.12.2026: Klassen-Meldung, kein Bau (Grund + Zeile 'SCHLITZ MOSAIK-PARALLAXE' fuer lauf-auswerten/Befunde)
                        k["mosaik_parallaxe"] = mp_
                        k["grund"] += (f" | MOSAIK WEICHT AB: {mp_['n']} scharfe Einzelfotos einig {mp_['b']:.2f} x {mp_['h']:.2f} m gegen Mosaik "
                                       f"{mp_['mosaik_b']:.2f} x {mp_['mosaik_h']:.2f} m - Wandbild verschmiert (Messflaeche neben der Wand? Parallaxe), Loch nicht widerlegt")
                        print(f"SCHLITZ MOSAIK-PARALLAXE {fid} u {k['u0']:.2f}-{k['u1']:.2f} z {k['z0']:.2f}-{k['z1']:.2f}: {mp_['n']} Einzelfotos einig "
                              f"{mp_['b']:.2f} x {mp_['h']:.2f} m, Mosaik {mp_['mosaik_b']:.2f} x {mp_['mosaik_h']:.2f} m", flush=True)
                    weg.append(k); continue
                if n < a.mehrheit * ges:
                    k.setdefault("regeln", []).append("mehrheit"); g_m = f"nur {n} von {ges} sehenden Fotos zeigen das Loch (< {a.mehrheit * 100:.0f} %: lichtabhaengig dunkel = Stein/Schatten)"
                    if not k.get("bestand_schutz") and all(r in WEICHE_REGELN for r in k["regeln"]): k["bestand_schutz"] = bestand_schutz(k, fid, bestand, rp)
                    if not k.get("bestand_schutz"): k["grund"] = g_m; weg.append(k); continue
                    k["grund_detektor"] = (k.get("grund") + "; " if k.get("grund") else "") + g_m
                bs = k.get("bestand_schutz")
                if bs:
                    k.setdefault("grund_detektor", k.get("grund"))
                    if bs["erfunden"]:
                        k["grund"] = f"{k['grund_detektor']} - Bestandsbauteil, aber die Rueckprojektion meldet ERFUNDEN ({bs['rueckprojektion']})"; weg.append(k); continue
                e = eintrag(k, n, ges, kanten, st, npz, a.fenster_tiefe)
                if bs:
                    e["bestand_schutz"] = dict(bs, uebergangen=k["grund_detektor"], regeln=k.get("regeln"))
                    e["form_quelle"] += f"; BESTANDSSCHUTZ: Detektor verwarf ({k['grund_detektor']}), Bestand hat das Bauteil, Rueckprojektion {bs['rueckprojektion']}"
                    geschuetzt.append(dict(u0=e["u0"], u1=e["u1"], z0=e["z0"], z1=e["z1"], grund_detektor=k["grund_detektor"], regeln=k.get("regeln"), **{x: bs[x] for x in ("bestand", "iou", "rueckprojektion")}))
                neu.append(e)
            if neu:
                if fid not in J: J[fid] = dict(o=Fd["o"], d=Fd["d"], n=Fd["n"], fenster=[])
                J[fid].setdefault("fenster", []).extend(neu); n_neu += len(neu)
        bericht[fid] = dict(arbeitsbild=R["info"], neu=[{x: e[x] for x in ("u0", "u1", "z0", "z1", "stimmen_min", "form_quelle", "tiefe", "tiefe_quelle", "aufloesung_m")} for e in neu],
                            bestand_geschuetzt=geschuetzt,
                            # Bestandsbauteile (bestand_schutz geprueft) nie als Massenfund verstecken - sie stehen immer mit Grund in 'verworfen'
                            verworfen=[x for x in weg if x.get("bestand_schutz") or not x.get("grund", "").startswith(("zu schmal", "zu gross", "fuellt"))],
                            verworfen_masse=len([x for x in weg if not x.get("bestand_schutz") and x.get("grund", "").startswith(("zu schmal", "zu gross", "fuellt"))]), erkennerkaesten_verworfen=ek_weg,
                            # 29.11.2026 (Kette 1129b: Schlitz f00 u -2,88..-2,54 z 34,26 'fuellt zu 50 % Steinfarbe' bei Schwelle >= 0,5 - nur mitgezaehlt, still weg):
                            # Massenfunde ab Druckmass knapp gelistet (Kasten + Grund + Werte), damit der Bauteil-Waechter den Verwurf eines Bestandsbauteils nennen kann
                            verworfen_masse_liste=[{x_: k_[x_] for x_ in ("u0", "u1", "z0", "z1", "grund", "fuellung", "stein_anteil") if x_ in k_}
                                                   for k_ in weg if not k_.get("bestand_schutz") and k_.get("grund", "").startswith(("fuellt", "zu gross"))])
        if neu or kand: kontrollbild(rgb, R, neu, weg, bek, os.path.join(aus, f"schlitze_{fid}.jpg"), kasten_weg=ek_weg)
        for e in neu: print(f"{fid} NEU {e['u1'] - e['u0']:.2f} x {e['z1'] - e['z0']:.2f} m bei u {e['u0']:.2f} z {e['z0']:.2f}-{e['z1']:.2f}: {e['form_quelle']}; Tiefe {e['tiefe']} ({e['tiefe_quelle'][:30]})")
        for x in geschuetzt: print(f"{fid} BESTANDSSCHUTZ u {x['u0']:.2f}-{x['u1']:.2f} z {x['z0']:.2f}-{x['z1']:.2f}: Detektor verwarf ({x['grund_detektor']}), Bestand hat es (IoU {x['iou']}), Rueckprojektion {x['rueckprojektion']} -> gebaut aus Mehrfoto-Kanten")
        for x in bericht[fid]["verworfen"]: print(f"{fid} verworfen u {x['u0']:.2f}-{x['u1']:.2f} z {x['z0']:.2f}-{x['z1']:.2f}: {x['grund']}")
    json.dump(bericht, open(os.path.join(aus, "schlitze_wandbild.json"), "w"), indent=1, ensure_ascii=False)
    if not n_neu: print("keine kleine Oeffnung ohne Erkennerkasten gefunden - Fensterliste unveraendert"); return 3
    ziel = os.path.join(aus, os.path.basename(a.fenster))
    if os.path.abspath(ziel) == os.path.abspath(a.fenster) and os.path.exists(a.fenster): shutil.copy(a.fenster, a.fenster[:-5] + "_vor_schlitze.json")
    json.dump(J, open(ziel, "w"), indent=1, ensure_ascii=False)
    print(f"-> {ziel}: {n_neu} kleine Oeffnung(en) eingetragen"); return 0


if __name__ == "__main__": sys.exit(main())
