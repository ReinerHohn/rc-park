#!/usr/bin/env python3
"""bauart_invarianten.py - BAUART-INVARIANTEN als Feld der Rueckprojektion (30.11.2026, Coordinator Runde 4; V3-Rezept B2 "Bauart-Baustein").
Warum: Pruefsatz Runde 2+3 blieb bei 9/11 - Traufe offen (1129a) und Tuermchen-Kegel statt Haube (1129a) sind an den vorhandenen Fotos ueber
Silhouette, Kruemmung und innere Kanten NICHT vom Handmodell V3 zu trennen. Was die Fotos aber belegen, ist die BAUART (Handmodell V3 aus Fotos,
modelle/PLAN_HANDMODELL_IN_KETTE.md). Eine Bauart hat Bestandteile, ohne die sie nicht vollstaendig ist - das prueft man am Modell OHNE Fotos.
Gestalt: weiterhin nur aus Fotokanten - die Invarianten bauen nichts, sie melden nur 'Bauart unvollstaendig' (Richtung fehlt) als Auftrag.

Bauarten (generisch, Masse in mm des H0-Druckmodells = STL-Einheit; Druckmass DRUCK_MM 0,8 mm):
  traufkasten  geschlossener Kasten je Seite: an der Aussenkante (Band 2 x Druckmass hinter der aeussersten Flaeche) STIRN (senkrecht, nach aussen)
               und UNTERSICHT (nach unten) ueber mindestens MEHRHEIT der Seitenlaenge. Offener Kasten = Untersicht fehlt (Schnittbild 30.11.:
               1129a links nur Dachflaeche + senkrechte Schuerze, V3 Dach -> Stirn -> Untersicht zurueck zur Wand).
  haube        Drehprofil mit Ausschwung: Radius r(z) ueber die Dachhoehe weicht in der Mitte (20-80 % der Hoehe) um mindestens das Druckmass
               von der Sehne Traufe -> Spitze ab. Reiner Kegel: Abweichung ~0 -> Verstoss.
  zeltdach_laterne  Plateau/Knick unter der Laterne: im oberen Drittel des Dachs Flaechen flacher als die Dachflanken (Neigung um >= 15 Grad kleiner)
               auf mindestens Druckmass^2 x 4 Flaeche, oder ein Knick in der Flankenneigung.
Zuordnung Zone -> Bauart: BAUART_ZONEN (Beleg je Eintrag: Bauart des Handmodells V3, aus Fotos). Unbekannte Zone -> keine Pruefung.
Aufruf: pruefen(stl_pfad, zone) -> dict(bauart, ok, verstoss [...], werte {...}) oder None.
Verwandt: tools/rueckprojektion.py (Feld bauart), tools/bauteile.py (Bauart-Bausteine traufkasten/laterne/kegeldach), tools/foto_auftrag_bauart.py, tools/kante_signiert.py (Form/Loch am Foto).
Test: tools/test_bauart_invarianten.py (synthetisch: geschlossener/offener Kasten, Kegel/Haube, Zeltdach mit/ohne Plateau).
"""
import os, sys
import numpy as np

DRUCK_MM = 0.8            # Druck-Mindestmass im H0-Modell (CLAUDE.md: Mindestmass 0,8 mm) = 0,0696 m real
MEHRHEIT = 0.75           # wie kante_signiert.MEHRHEIT: Bestandteil auf >= 3/4 der Seitenlaenge
BAND_MM = 2 * DRUCK_MM    # Stirn/Untersicht beginnen an der Aussenkante: hoechstens zwei Wandstaerken dahinter
BIN_MM = 1.0              # Abdeckung entlang der Seite in 1-mm-Schritten (= Druckmass-Groessenordnung)
TIEFE_MM = 2 * DRUCK_MM  # Kastengeometrie: geschlossen = Untersicht reicht von der Stirn mind. zwei Druckwaende (Brett + Hohlraum) nach innen
FENSTER_MM = 3 * BAND_MM  # Untersicht darf bis zu ~1,5 mm hinter der Aussenkante ansetzen (V3: Gesims-Ueberstand), gesucht im Streifen 4,8 mm
UNTEN_NZ = -0.3          # Untersicht = nicht senkrechte Flaeche (|nz| > 0,3, auch geneigt bis ~72 Grad gegen die Waagrechte)
FLACH_GRAD = 15.0         # Plateau: um mind. 15 Grad flacher als die Flanken (ANNAHME, Knick sichtbar)

# Zone (Praefix) -> Bauart. Beleg = Bauart des Handmodells V3 (aus Fotos gebaut), modelle/PLAN_HANDMODELL_IN_KETTE.md "UMSETZUNG ab 29.11."
BAUART_ZONEN = {
    "traufkasten": ("traufkasten", "V3 Traufkasten als geschlossener Kasten (tools/bauteile.traufkasten: Wandanschluss, Untersicht, Stirn); Nutzerbefund 'Traufe offen'"),
    "rund_rund0_dach": ("haube", "Treppenturm-Haube: geschweifte 12-eckige Kupferhaube (PLAN Zeile 'Treppenturm-Haube'), Profilpunkte aus 4-5 Fotos (drehprofil_punkte.punkte_haube)"),
    "dach_z370-532": ("zeltdach_laterne", "Zeltdach + Knick + Ueberstand, Laterne mit Krempe (PLAN Zeile 'Zeltdach + Knick')"),
}

# Regeln, die NICHT am Foto belegt sind: nur Hinweis (Feld 'hinweis'), Befund erst mit RCPARK_BAUART_ANNAHME=1 (Versuche).
# haube: Gegenprobe 30.11. Runde 5 (tools/versuche/haube_silhouette_1130): Fotosilhouette der Tuermchenhaube in 3 Fotos (commons_orig2__050/051,
#   eigen IMG_20261123_152810; Hoehenwinkel 16-20 Grad, alle aus Richtung Nordost) zeigt die Flanke EINGEZOGEN gegen die Sehne (-0,03..-0,05 der halben
#   Traufbreite), nicht ausgeschwungen -> 'Ausschwung nach aussen' WIDERLEGT als Merkmal; V3 +8,2 mm kommt von der Sehne bis in den Hals unter dem Knauf.
#   Was Haube und Kegel trennt (Aufschwung an der Traufe, Hals, Knauf), ist noch nicht als Regel am Foto belegt.
# zeltdach_laterne: FLACH_GRAD 15 Grad nicht am Foto belegt (alle Modelle gruen, trennt nichts).
ANNAHME = {"haube": "Fotosilhouette 30.11.: Flanke eingezogen -0,03..-0,05, nicht ausgeschwungen (Regel widerlegt)",
           "zeltdach_laterne": "Plateau-Schwelle ohne Fotobeleg"}


def bauart_der_zone(zone):
    g = zone.split("~", 1)[0]
    for p, (b, beleg) in BAUART_ZONEN.items():
        if g == p or g.startswith(p): return b, beleg
    return None, None


def _abdeckung(lo, hi, span, bin_mm=BIN_MM):
    """Anteil der Seitenlaenge [span] (1-mm-Raster), den die Intervalle [lo, hi] ueberdecken."""
    a, b = span
    if b - a < bin_mm: return 0.0
    n = int(np.ceil((b - a) / bin_mm)); m = np.zeros(n, bool)
    i0 = np.clip(((lo - a) / bin_mm).astype(int), 0, n - 1); i1 = np.clip(((hi - a) / bin_mm).astype(int), 0, n - 1)
    for x, y in zip(i0, i1): m[x:y + 1] = True
    return float(m.mean())


def traufkasten(m):
    """je Seite (4 Hauptrichtungen im Grundriss, PCA) und je 1-mm-Abschnitt entlang der Seite: liegt an der OERTLICHEN Aussenkante (aeusserste Flaeche
    dieses Abschnitts, Band BAND_MM dahinter) eine Stirn (senkrecht, nach aussen) und eine Untersicht (nach unten, ueber >= MEHRHEIT der Tiefe
    TIEFE_MM ab der Aussenkante)? Anteil der Abschnitte je Seite."""
    # Seitenrichtungen aus dem kleinsten umschreibenden Rechteck des Grundrisses (PCA ist beim quadratischen Turm unbestimmt - 45 Grad verdreht)
    import trimesh
    V = m.vertices[:, :2]; c = V.mean(0)
    TF, _ = trimesh.bounds.oriented_bounds_2D(V); W = np.asarray(TF[:2, :2])
    T = m.triangles; n = m.face_normals
    seiten = {}; verstoss = []
    for ax in (0, 1):
        for sg in (1, -1):
            e = sg * W[ax]; t = W[1 - ax]
            pu = (T[:, :, :2] - c) @ e; pt = (T[:, :, :2] - c) @ t
            pmax = float(pu.max()); kand = np.flatnonzero(pu.max(1) >= pmax - 6 * BAND_MM)   # Randstreifen dieser Seite
            if len(kand) < 3: continue
            a, b = float(pt[kand].min()), float(pt[kand].max()); nb = max(1, int(np.ceil((b - a) / BIN_MM)))
            aussen = np.full(nb, -np.inf); fs = np.zeros(nb, bool); fu = np.zeros(nb, bool)
            i0 = np.clip(((pt[kand].min(1) - a) / BIN_MM).astype(int), 0, nb - 1); i1 = np.clip(((pt[kand].max(1) - a) / BIN_MM).astype(int), 0, nb - 1)
            pk = pu[kand].max(1)
            for k, x, y in zip(range(len(kand)), i0, i1): aussen[x:y + 1] = np.maximum(aussen[x:y + 1], pk[k])
            nh = n[kand, :2] @ e; st = (np.abs(n[kand, 2]) < 0.3) & (np.abs(nh) > 0.7); un = np.abs(n[kand, 2]) > -UNTEN_NZ
            # Normalen-VORZEICHEN wird nicht verwendet: Handmodell V3 ist aus offenen Blechen gebaut, Normalen teils verdreht (Untersicht y=238 zeigt +z)
            pm = pu[kand].min(1); zmin = T[kand, :, 2].min(1); zst = np.full(nb, np.inf); zso = np.full(nb, -np.inf); zmax = T[kand, :, 2].max(1)
            nd = int(round(FENSTER_MM / 0.1)); tief = np.zeros((nb, nd), bool)
            for k, x, y in zip(range(len(kand)), i0, i1):   # Stirn: senkrecht nach aussen an der oertlichen Aussenkante; merkt ihre Unterkante
                if not st[k]: continue
                nahe = pk[k] >= aussen[x:y + 1] - BAND_MM
                fs[x:y + 1] |= nahe; zst[x:y + 1] = np.where(nahe, np.minimum(zst[x:y + 1], zmin[k]), zst[x:y + 1])
                zso[x:y + 1] = np.where(nahe, np.maximum(zso[x:y + 1], zmax[k]), zso[x:y + 1])
            for k, x, y in zip(range(len(kand)), i0, i1):   # Untersicht: nach unten, setzt an der STIRN-UNTERKANTE an (Dachplatten-Unterseite oben an der Stirn = offen)
                if not un[k]: continue
                au = aussen[x:y + 1]
                # Ebene der Untersicht bis zur Aussenkante verlaengert muss an der Stirn-Unterkante ansetzen (geneigte Untersicht steigt nach innen
                # an, V3 Seite v-); die Unterseite einer Dachplatte oben an der Stirn liegt um die Stirnhoehe darueber = offen
                z_kante = zmin[k] - (nh[k] / n[kand[k], 2]) * (au - pk[k])
                # geschlossen = Kasten hat Innenhoehe: Untersicht an der Stirn mind. ein Druckmass UNTER der Stirn-Oberkante (Dachplatte oben auf der
                # Stirn = offen) und nicht unter der Stirn-Unterkante (Mauerkrone tiefer)
                ok = (z_kante <= zso[x:y + 1] - DRUCK_MM) & (z_kante >= zst[x:y + 1] - BAND_MM)
                d0 = np.clip(((au - pk[k]) / 0.1).astype(int), 0, nd); d1 = np.clip(np.ceil((au - pm[k]) / 0.1).astype(int), 0, nd)
                for j, (u0, u1, o) in enumerate(zip(d0, d1, ok)):
                    if o and u1 > u0: tief[x + j, u0:u1] = True
            fu = tief.sum(1) * 0.1 >= TIEFE_MM - 1e-6     # reicht von der Stirn mind. TIEFE_MM nach innen (Stirnbrett-Unterkante allein: zu schmal)
            gueltig = np.isfinite(aussen)
            a_s, a_u = float(fs[gueltig].mean()), float(fu[gueltig].mean())
            nm = f"{'uv'[ax]}{'+' if sg > 0 else '-'}"
            seiten[nm] = dict(stirn=round(a_s, 3), untersicht=round(a_u, 3), laenge_mm=round(b - a, 1))
            if a_s < MEHRHEIT: verstoss.append(f"Seite {nm}: Stirn nur auf {a_s:.0%} der Laenge")
            if a_u < MEHRHEIT: verstoss.append(f"Seite {nm}: Untersicht nur auf {a_u:.0%} der Laenge (Kasten offen)")
    return dict(seiten=seiten), verstoss


def _profil(m, n_z=48):
    """Drehkoerper der Zone (Achse = Grundriss-Mitte der Zone; die Zone ist um das runde Bauteil geschnitten, schneidet aber Nachbarwaende mit):
    r(z) = aeusserer Radius der DACHFLAECHEN (Normale nach oben geneigt UND radial nach aussen, innerhalb des halben Zonenmasses) je Hoehenschicht.
    -> (profil [[z, r]], achse_xy, R)."""
    ax = m.bounds.mean(0)[:2]; R = 0.5 * float(np.ptp(m.vertices[:, :2], 0).min())
    n = m.face_normals; c = m.triangles_center; rv = c[:, :2] - ax; rn = np.linalg.norm(rv, axis=1) + 1e-9
    nh = np.linalg.norm(n[:, :2], axis=1) + 1e-9
    sel = (n[:, 2] > 0.2) & (n[:, 2] < 0.98) & (((n[:, :2] * rv).sum(1) / (nh * rn)) > 0.7) & (rn <= R)
    if sel.sum() < 10: return np.zeros((0, 2)), ax, R
    P = m.triangles[sel].reshape(-1, 3); r = np.linalg.norm(P[:, :2] - ax, axis=1)
    z0, z1 = float(P[:, 2].min()), float(P[:, 2].max()); zs = np.linspace(z0, z1, n_z + 1); out = []
    for a, b in zip(zs[:-1], zs[1:]):
        s_ = (P[:, 2] >= a) & (P[:, 2] < b)
        if s_.sum() >= 3: out.append((0.5 * (a + b), float(r[s_].max())))
    return np.array(out), ax, R


def haube(m):
    """Drehprofil: AUSSCHWUNG = groesste Abweichung des Dachflaechen-Radius von der Sehne Traufe -> Dachspitze (mittlere 20-80 % der Hoehe);
    AUFSATZ = Koerper ueber der Spitze des Kegels, den die Dachflanke (Gerade durch das Mittelstueck) erreichen wuerde. Reiner Kegel: beides ~0."""
    p, ax, R = _profil(m)
    if len(p) < 6: return dict(grund="zu wenig Dachprofil"), []
    i_tr = int(np.argmax(p[:, 1])); p = p[i_tr:]
    if len(p) < 5: return dict(grund="Traufe zu nah an der Spitze"), []
    zt, rt = p[0]; zs, rs = p[-1]
    s = (p[:, 0] - zt) / max(zs - zt, 1e-9); sehne = rt + s * (rs - rt)
    mid = (s >= 0.2) & (s <= 0.8)
    if mid.sum() < 3: return dict(grund="zu wenig Mittelbereich"), []
    dev = p[mid, 1] - sehne[mid]; aus = float(dev[np.argmax(np.abs(dev))])
    b_, a_ = np.polyfit(p[mid, 0], p[mid, 1], 1); z_kegel = -a_ / b_ if b_ < -1e-6 else zs   # wo die Flanke r = 0 erreicht
    V = m.vertices; nahe = np.linalg.norm(V[:, :2] - ax, axis=1) <= 0.25 * rt     # Aufsatz = schlanker Koerper auf der Achse
    aufsatz = float(V[nahe, 2].max() - z_kegel) if nahe.any() else 0.0
    w = dict(ausschwung_mm=round(aus, 3), aufsatz_mm=round(aufsatz, 2), traufe_r_mm=round(float(rt), 2), dachhoehe_mm=round(float(zs - zt), 2))
    # GESCHWEIFTE Haube = Flanke nach AUSSEN gewoelbt (Ausschwung +). Eingezogene Flanke (-) oder gerade = Kegel/Knick, nicht Haube.
    # ANNAHME 30.11.: Vorzeichen nach Ansicht der Schnittbilder gewaehlt (V3 +8,2 mm); Aufsatz nur als Wert (Extrapolation der Flanke unsicher: V3 +0,44 mm trotz Knauf)
    v = [] if aus >= DRUCK_MM else [f"Haube ohne Ausschwung nach aussen: Flanke {aus:+.2f} mm gegen die Sehne (< +{DRUCK_MM} mm Druckmass) = Kegel bzw. eingezogen"]
    return w, v


def zeltdach_laterne(m):
    """Plateau/Knick im oberen Drittel: Flaechen deutlich flacher als die Flanken."""
    n = m.face_normals; a = m.area_faces; zc = m.triangles_center[:, 2]; z0, z1 = float(m.bounds[0, 2]), float(m.bounds[1, 2])
    fl = (n[:, 2] > 0.2) & (n[:, 2] < 0.97)
    if not fl.any(): return dict(grund="keine Dachflanken"), []
    neig = np.degrees(np.arccos(np.clip(n[:, 2], -1, 1)))
    flanke = float(np.average(neig[fl], weights=a[fl]))
    oben = (zc >= z0 + 2 / 3 * (z1 - z0)) & (n[:, 2] > 0) & (neig <= flanke - FLACH_GRAD)
    A = float(a[oben].sum())
    w = dict(flanke_grad=round(flanke, 1), plateau_mm2=round(A, 2))
    return w, ([] if A >= 4 * DRUCK_MM ** 2 else [f"kein Plateau/Knick unter der Laterne: {A:.2f} mm2 flacher als Flanke {flanke:.0f} Grad - {FLACH_GRAD:.0f} (< {4 * DRUCK_MM ** 2:.2f} mm2)"])


PRUEF = dict(traufkasten=traufkasten, haube=haube, zeltdach_laterne=zeltdach_laterne)


def pruefen(stl, zone, mesh=None):
    """-> dict(bauart, beleg, ok, verstoss, werte) oder None (Zone ohne Bauart / STL fehlt)."""
    b, beleg = bauart_der_zone(zone)
    if b is None or "~" in zone: return None                               # Bauart gilt fuer das ganze Bauteil, nicht fuer Einzelteile
    if mesh is None:
        if not stl or not os.path.exists(stl): return None
        import trimesh; mesh = trimesh.load(stl, force="mesh")
    if len(mesh.faces) == 0: return dict(bauart=b, beleg=beleg, ok=False, verstoss=["Bauteil leer"], werte={})
    w, v = PRUEF[b](mesh)
    if b in ANNAHME and os.environ.get("RCPARK_BAUART_ANNAHME") != "1":   # Regel nicht am Foto belegt -> nur Hinweis, kein Befund
        return dict(bauart=b, beleg=beleg, ok=True, verstoss=[], hinweis=v, annahme=ANNAHME[b], werte=w)
    return dict(bauart=b, beleg=beleg, ok=not v, verstoss=v, werte=w)


if __name__ == "__main__":
    for z, p in zip(sys.argv[2::2], sys.argv[3::2]): print(z, pruefen(p, z))
