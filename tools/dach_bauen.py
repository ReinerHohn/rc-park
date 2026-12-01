"""dach_bauen.py - Baukoerper je Objekt automatisch aus LoD2-Grundriss + gemessenem Dach (dach.json aus tools/dach_vermessen.py).

Allgemein fuer jedes Objekt (Nullstart-Schritt 'dach', Generator-Vorlage aus tools/objekt_anlegen.py):
  gebaeude_aus_lod2(objekt_json) -> (Manifold im Rahmen u/v/z ueber rahmen.gelaende, belege)
Je LoD2-GroundSurface (gleiche Reihenfolge wie dach_vermessen: Teil-Index = GroundSurface-Index):
  - Prisma des Grundrisses; kleinere Teile bekommen eine Bruecke offset(teil,0,3) ^ offset(nachbarn,0,3): fuellt LoD2-Spalten < 0,6 m und ueberlappt
    (Schwabentor: Treppentuerm-Polygon beruehrt den Turm nicht -> zwei Koerper)
  29.11.2026 QUELLE ALS FELD (Tore-Audit Formverstoesse 2/3): KEIN Dach mehr aus Sichthuelle oder DOM1-Familie - nur Wand bis zur Traufe (Hoehe), Dach baut
  bauteile.dach_aus_profil aus Fotokanten; Sichthuelle/DOM1-Dach/DOM1-Spitze stehen in audit/nicht_gebaut.json. Die folgenden Punkte beschreiben den alten Weg:
  - (alt) Teil mit Dachmessung: Prisma 0..first, geschnitten mit z <= first - steigung * (ca a + cb b + d) je Ebene (Achsen mitte_uv/achse_a)
  - Teil ohne Messung (zu klein / keine Pixel): Flachdach auf LoD2-Wandoberkante der eigenen Waende; ANNAHME im Beleg
  - Teil mit belegtem Fotodach (dach.json Block 'foto' aus tools/dach_aus_fotos.py): Prisma bis Traufunterkante + Profilkoerper (Traufe, Knick, First, Aufsatz); geht vor DOM1.
    DACH_OHNE_FOTO=1 baut zum Vergleich das DOM1-Dach
  - 'spitze' (DOM1 > Dachflaeche + 2 m): schlanke Pyramide bis Zielhoehe (objekt.json hoehe_m, sonst DOM1-max); Grundseite ANNAHME sqrt(Pixel) m
Lehre Schwabentor 2026-11-14: Huelle (hull_points) auf Schaftecken erzeugt Quetschpunkte (STL in 15 Koerper zerfallen); Ebenenschnitt nicht.
"""
import sys, os, json
import numpy as np
from manifold3d import Manifold as M, CrossSection, JoinType
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gestalt_quelle as GQ   # 29.11.2026 Quelle als Feld
from lod2_gebaeude import grundflaechen

UEBERLAPP = 0.3


def entdoppeln(p, d=0.05):
    out = [p[0]]
    for q in p[1:]:
        if np.hypot(*(q - out[-1])) >= d: out.append(q)
    if len(out) > 2 and np.hypot(*(out[0] - out[-1])) < d: out.pop()
    return np.asarray(out, float)


def ccw(p):
    p = entdoppeln(np.asarray(p, float)); a = 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]); return p if a > 0 else p[::-1]


def _abstand_rand(pt, poly):
    """kleinster Abstand Punkt -> Polygonrand."""
    a, b = poly, np.roll(poly, -1, 0); ab = b - a; t = np.clip(((pt - a) * ab).sum(1) / np.maximum((ab ** 2).sum(1), 1e-12), 0, 1)
    return float(np.min(np.hypot(*(a + t[:, None] * ab - pt).T)))


def dach_schneiden(prisma, t):
    """Prisma mit allen Dachebenen von dach.json-Teil t schneiden (z <= zf - k * (ca a + cb b + d))."""
    b = t["beste"]; zf, k = float(b["first"]), float(b["steigung"])
    c = np.array(t["mitte_uv"], float); ea = np.array(t["achse_a"], float); ea /= np.linalg.norm(ea); eb = np.array([-ea[1], ea[0]])
    for ca, cb, d in b["ebenen"]:
        wxy = k * (ca * ea + cb * eb); w = np.array([wxy[0], wxy[1], 1.0]); rhs = zf - k * d + k * (ca * (c @ ea) + cb * (c @ eb))
        nw = np.linalg.norm(w); prisma = prisma.trim_by_plane((-w / nw).tolist(), float(-rhs / nw))
    return prisma


def dach_aus_profil(t):
    """Fotodach (dach.json Teil t, Block 'foto' aus tools/dach_aus_fotos.py): Koerper aus den Stuetzstellen [z, a0, a1, b0, b1] - je Hoehe ein Rechteck in den
    Grundrissachsen (mitte_uv/achse_a), dazwischen gerade verbunden. EIN geschlossenes Netz (keine Huellen: Lehre Quetschpunkte)."""
    from manifold3d import Mesh
    f = t["foto"]; c = np.array(f.get("mitte_uv", t["mitte_uv"]), float); ea = np.array(f.get("achse_a", t["achse_a"]), float); ea /= np.linalg.norm(ea); eb = np.array([-ea[1], ea[0]])
    V = []; T = []; q = [r for r in f["profil"]]
    for z, a0, a1, b0, b1 in q:
        for a_, b_ in ((a0, b0), (a1, b0), (a1, b1), (a0, b1)): V.append([c[0] + a_ * ea[0] + b_ * eb[0], c[1] + a_ * ea[1] + b_ * eb[1], z])
    for i in range(len(q) - 1):
        for j in range(4):
            l0, l1, u0, u1 = 4 * i + j, 4 * i + (j + 1) % 4, 4 * (i + 1) + j, 4 * (i + 1) + (j + 1) % 4; T += [[l0, l1, u1], [l0, u1, u0]]
    o = 4 * (len(q) - 1); T += [[0, 2, 1], [0, 3, 2], [o, o + 1, o + 2], [o, o + 2, o + 3]]
    k = M(Mesh(vert_properties=np.asarray(V, np.float32), tri_verts=np.asarray(T, np.uint32)))
    if k.is_empty() or k.volume() <= 0: raise SystemExit("Fotodach: Profilkoerper ungueltig (dach.json 'foto.profil' pruefen)")
    return k


def ueber_traufe_nur_dach(koerper, objekt_json, rand=3.0):
    """Nach dem Anbauen der Fassadenreliefs: ueber der Traufunterkante eines Fotodachs gilt NUR das Dach. Reliefreste aus dem Scan oberhalb der Wand hingen vorher
    im (steileren, breiteren) DOM1-Dach und schweben beim Fotodach frei (17.11.2026 Kettenturm: 1 Splitter 0,3 x 0,1 x 0,7 m ueber der Westtraufe -> 2 Koerper).
    Schneidet je Teil mit belegtem Fotodach den Raum ueber der Traufunterkante (Grundriss + rand) frei und setzt das Dach neu. -> (koerper, belege)."""
    od = os.path.dirname(os.path.abspath(objekt_json)); dp = os.path.join(od, "dach.json"); belege = []
    if not os.path.exists(dp) or os.environ.get("DACH_OHNE_FOTO") == "1": return koerper, belege
    for t in json.load(open(dp)).get("teile", []):
        f = t.get("foto") or {}
        if not f.get("belegt"): continue
        g = np.array(t["grundriss_uv"], float); z0 = float(f["profil"][0][0]) + 0.05; z1 = float(f["hoechster_punkt_z"]) + 5.0
        kasten = M.cube((float(np.ptp(g[:, 0])) + 2 * rand, float(np.ptp(g[:, 1])) + 2 * rand, z1 - z0)).translate((float(g[:, 0].min()) - rand, float(g[:, 1].min()) - rand, z0))
        # 29.11.2026 QUELLE ALS FELD: die Sichthuelle wird NICHT mehr aufgesetzt (nur Obergrenze); es bleibt das Freischneiden der Reliefreste ueber der Traufe (Vorgang)
        v0 = koerper.volume(); koerper = koerper - kasten; weg = v0 - koerper.volume()
        belege.append(dict(seite="dach", element=f"Teil {t['teil']}: ueber der Traufunterkante freigeschnitten (Reliefreste weg, Dach aus bauteile.dach_aus_profil)", rolle="vorgang",
                           quelle="tools/dach_bauen.ueber_traufe_nur_dach (Reliefreste ueber der Wand entfernt; Sichthuelle nur Obergrenze)", volumen_weg_m3=round(float(weg), 2)))
    return koerper, belege


def dach_hoehe(t, uv):
    b = t["beste"]; c = np.array(t["mitte_uv"], float); ea = np.array(t["achse_a"], float); ea /= np.linalg.norm(ea); eb = np.array([-ea[1], ea[0]])
    a_, b_ = (np.asarray(uv) - c) @ ea, (np.asarray(uv) - c) @ eb
    g = max([ca * a_ + cb * b_ + d for ca, cb, d in b["ebenen"]] or [0.0])
    return float(b["first"]) - float(b["steigung"]) * g


def seiten_aus_rahmen(obj):
    """+x/-x/+y/-y -> Himmelsrichtung aus rahmen.xhat_utm/yhat_utm (Lehre Schwabentor: Vorlage hatte fest '+x Sued', Audit falsch beschriftet)."""
    r = obj["rahmen"]; nm = lambda v: ["Nord", "Ost", "Sued", "West"][int(((np.degrees(np.arctan2(v[0], v[1])) + 45) % 360) // 90)]
    xh, yh = np.array(r["xhat_utm"], float), np.array(r["yhat_utm"], float)
    return {"+x": nm(xh), "-x": nm(-xh), "+y": nm(yh), "-y": nm(-yh)}


def rund_aus_fotos(koerper_auto, rand=0.1):
    """Gemessene Rundkoerper aus audit/koerper_auto.json, die der Generator baut (bauteile.drehkoerper_aus_wolkenrest): form 'rund', mass_quelle 'foto_umriss'
    (Umriss aus Fotokanten - Wolken-Rundkoerper zaehlen NICHT, KERNMETHODE), angenommen != false, Profil >= 4 Hoehen. -> [(id, x, y, r_schaft)]; r_schaft = groesster
    Schaftradius des bereinigten Profils (rund_aus_umriss.profil_bereinigen wie im Generator), ohne Traufe/Dach."""
    if not os.path.exists(koerper_auto): return []
    out = []
    for H in json.load(open(koerper_auto)).get("haufen", []):
        P = H.get("profil") or []
        if H.get("form") != "rund" or H.get("mass_quelle") != "foto_umriss" or len(P) < 4 or H.get("angenommen") is False: continue
        r0_ = (H.get("umriss") or {}).get("start_wolke", {}).get("r") or (H.get("kreis_wolke") or {}).get("r")
        if r0_:
            try:
                from rund_aus_umriss import profil_bereinigen
                P, _ = profil_bereinigen(P, r0_)
            except Exception: pass
        out.append((H.get("id", ""), float(H["kreis"]["x"]), float(H["kreis"]["y"]), float(max(p[1] for p in P))))
    return out


def lod2_deckung(poly, x, y, r, rand=0.1):
    """Anteil der LoD2-Grundflaeche poly (u/v), den der Kreis (x, y, r + rand) deckt."""
    cs = CrossSection([np.asarray(poly, float).tolist()]); a = cs.area()
    return float((cs ^ CrossSection.circle(float(r) + rand, 96).translate((float(x), float(y)))).area() / a) if a > 1e-6 else 0.0


def nebenteile_durch_rund(polys, fl, haupt, rund, deckung_min=0.8, rand=0.1, lid=""):
    """28.11.2026 (Audit Schwabentor: LoD2-Teil 1 = Prisma 2,99 x 2,65 m mit ANNAHME Flachdach 13,69 m stand ZUSAETZLICH zum Foto-Rundkoerper rund0 und verdeckte dessen
    Kegeldach): ein LoD2-NEBENteil, dessen Grundriss ein gemessener Foto-Rundkoerper zu >= deckung_min deckt, wird gar NICHT gebaut - Form aus Fotos, LoD2 nur Lage.
    Ersetzt an der Quelle das nachtraegliche Abtragen (bauteile.lod2_teil_durch_rund, Commit 243d6d2f3): dort lief es NACH Fenstern/Baendern/aushoehlen - der Hohlraum
    des Hauptkoerpers lag dann an der alten Fuge offen, Baender um das Prisma blieben als Reste. Hauptteil nie. -> (Menge der Indizes, Belege)."""
    weg, belege = set(), []
    for i, p in enumerate(polys):
        if i == haupt or fl[i] < 0.5: continue
        for rid, x, y, r in rund:
            dk = lod2_deckung(p, x, y, r, rand)
            if dk >= deckung_min:
                weg.add(i)
                belege.append(dict(seite="wand", rolle="bericht", element=f"LoD2-Teil {i} nicht gebaut: gedeckt vom Foto-Rundkoerper {rid} (Deckung {dk:.2f} >= {deckung_min})",
                                   quelle=f"dach_bauen.nebenteile_durch_rund; Rundkoerper aus audit/koerper_auto.json (tools/rund_aus_umriss.py, Fotoumriss), LoD2 {lid} GroundSurface {i}",
                                   flaeche_m2=round(float(fl[i]), 1), r_schaft=round(r, 3), foto_umriss=rid, hinweis="Form aus Fotos geht vor LoD2: Nebenteil-Prisma (ANNAHME-Dach) stand sonst als Kasten um Schaft/Dach"))
                break
    return weg, belege


def grundriss_aus_fotokanten(od, lod2_id, teil):
    """29.11.2026 (Spec H0 R3, Quellen-Waechter 'Grundriss Teil 0 - Gestalt aus LoD2 ohne Fotomass'): Grundriss des LoD2-Teils 'teil' aus den Fotokanten
    (Kettenstufe bauplan_grundkoerper, tools/grundkoerper_fotokanten.py -> audit/grundkoerper_fotokanten.json): Wandebenen (Lage + Richtung) aus dem Kanten-Sweep,
    Ecken = Schnitt der Foto-Wandebenen, nicht belegte Waende auf der LoD2-Ebene (Veto-Rueckhalt, eigener Beleg 'ohne Fotomass'). -> (uv (k, 2) ccw, belege) oder
    None (Datei fehlt/passt nicht/keine Wand aus Fotos, GRUNDKOERPER_LOD2=1 = alter Weg zum Vergleich)."""
    from grundkoerper_fotokanten import fuer_bau
    r = fuer_bau(od, lod2_id, teil)
    return None if r is None else (ccw(r[0]), r[1])


def gebaeude_aus_lod2(objekt_json, dach_json=None, zielhoehe=None):
    """Grundkoerper (Wand bis Traufe) je LoD2-Teil -> (Manifold, belege, Hauptgrundriss). Nicht gebaute Dachteile: audit/nicht_gebaut.json (Schritt gebaeude_aus_lod2).
    30.11.2026 (Nutzer "ich dachte das machen wir seit gestern"): liegt eine gueltige Turm-Massliste vor (audit/turm_massliste.json, tools/turm_vektor.py: Wandebenen
    aus Fotokanten, Ecken = Ebenenschnitt, Rezept V3), baut tools/turm_vektor.grundkoerper den Koerper und der LoD2-Weg wird NICHT aufgerufen. RCPARK_TURM_ALT=1 = alter Weg (Vergleich)."""
    import turm_vektor as TV
    od_ = os.path.dirname(os.path.abspath(objekt_json)); T_ = TV.aktiv(od_)
    if T_ is not None:
        with GQ.im_schritt("gebaeude_aus_lod2", od_): pass              # Eintraege eines frueheren LoD2-Laufs in nicht_gebaut/quellen_veto leeren (Schritt lief nicht)
        with GQ.im_schritt("turm_vektor", od_):
            return TV.grundkoerper(objekt_json, T_)
    with GQ.im_schritt("gebaeude_aus_lod2", os.path.dirname(os.path.abspath(objekt_json))):
        return _gebaeude_aus_lod2(objekt_json, dach_json, zielhoehe)


def _gebaeude_aus_lod2(objekt_json, dach_json=None, zielhoehe=None):
    obj = json.load(open(objekt_json)); od = os.path.dirname(os.path.abspath(objekt_json)); r = obj["rahmen"]
    m0 = np.array(r["mitte_utm"], float); xh = np.array(r["xhat_utm"], float); yh = np.array(r["yhat_utm"], float); g0 = float(r["gelaende"])
    meta, gr, wa = grundflaechen(obj, obj["lod2"]["gml"])
    if meta is None: raise SystemExit(f"LoD2 {obj['lod2']['id']} nicht in {obj['lod2']['gml']}")
    dp = dach_json or os.path.join(od, "dach.json")
    dach = {t["teil"]: t for t in json.load(open(dp))["teile"]} if os.path.exists(dp) else {}
    zielhoehe = zielhoehe if zielhoehe is not None else obj.get("hoehe_m")
    polys = [ccw(np.c_[(p[:, :2] - m0) @ xh, (p[:, :2] - m0) @ yh]) for p in gr]
    fl = [0.5 * abs(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])) for p in polys]
    haupt = int(np.argmax(fl)); lid = obj["lod2"]["id"]
    belege = []; teile = []
    gk_ = grundriss_aus_fotokanten(od, lid, haupt)                                 # 29.11.2026 R3: Hauptteil-Grundriss aus Fotokanten (LoD2 nur Veto/Zuordnung)
    if gk_ is not None: polys[haupt] = gk_[0]; fl[haupt] = 0.5 * abs(np.sum(gk_[0][:, 0] * np.roll(gk_[0][:, 1], -1) - np.roll(gk_[0][:, 0], -1) * gk_[0][:, 1]))
    ersetzt, bel_r = (set(), []) if os.environ.get("LOD2_NEBENTEIL_IMMER") == "1" else nebenteile_durch_rund(polys, fl, haupt, rund_aus_fotos(os.path.join(od, "audit", "koerper_auto.json")), lid=lid)
    belege += bel_r
    for i, uv in enumerate(polys):
        if fl[i] < 0.5 or i in ersetzt: continue
        cs = CrossSection([uv.tolist()])
        if i != haupt:                                                                  # nur in Nachbarteile hineinwachsen, aussen unveraendert
            andere = [CrossSection([q.tolist()]) for j, q in enumerate(polys) if j != i and fl[j] >= 0.5 and j not in ersetzt]
            if not andere: andere = [CrossSection([polys[haupt].tolist()])]
            nb = andere[0]
            for q in andere[1:]: nb = nb + q
            cs = cs + (cs.offset(UEBERLAPP, JoinType.Miter) ^ nb.offset(UEBERLAPP, JoinType.Miter))   # Bruecke: LoD2-Teile haben oft Spalt (Schwabentor ~5 cm)
        t = dach.get(i)
        # 29.11.2026 QUELLE ALS FELD (Tore-Audit Formverstoesse 2 + 3, Nutzer 21:45 "Methode verbessern"): das Dach dieses Bausteins war entweder die SICHTHUELLE der
        # Himmelskante (dach_aus_fotos: Huelle >= Koerper, gebaut trotz WIDERSPRUCH +1,85 m) oder die DOM1-Dachfamilie per BIC (dach_vermessen: Laser waehlt die Form).
        # Beides ist keine Foto-Messung der Gestalt: die Sichthuelle ist nur OBERGRENZE, DOM1 nur Hoehe/Gegenprobe. Gebaut wird hier nur noch die WAND bis zur Traufe
        # (Hoehe: Traufe der Sichthuelle bzw. LoD2-Wandoberkante = Rolle Hoehe); das Dach selbst baut bauteile.dach_aus_profil aus Foto-Dachflaeche + Fototraufe -
        # fehlt sie, fehlt das Dach (audit/nicht_gebaut.json mit Fotoauftrag).
        f = (t or {}).get("foto") or {}
        eig = [w for w in wa if len(w) >= 3 and _abstand_rand(np.r_[(w[:, :2].mean(0) - m0) @ xh, (w[:, :2].mean(0) - m0) @ yh], uv) < 0.3
               and all(_abstand_rand(np.r_[(w[:, :2].mean(0) - m0) @ xh, (w[:, :2].mean(0) - m0) @ yh], q) > 0.5 for j, q in enumerate(polys) if j != i)]
        if f.get("belegt") and f.get("profil"): h = float(f["profil"][0][0]) + 0.05; q = f"Traufunterkante der Sichthuelle (tools/dach_aus_fotos.py, nur Hoehe/Obergrenze)"
        elif eig: h = float(max(w[:, 2].max() for w in eig) - g0); q = f"LoD2 {lid} Wandoberkante ({len(eig)} eigene Waende)"
        else:
            hs = meta.get("heights") or []; h = float(hs[i]) if i < len(hs) else float(max(w[:, 2].max() for w in wa) - g0); q = f"LoD2 {lid} heights"
        k = M.extrude(cs, h)
        belege.append(dict(seite="wand", element=f"Teil {i}: Wand bis z {h:.2f} m (Dach separat aus Fotos)", quelle=q, hoehe=round(h, 2), rolle="basis",
                           hinweis="Hoehe = erlaubte Rolle der Laser-/Huellenquelle; Gestalt der Wand = Grundkoerper (LoD2-Grundriss, rot im Quellen-Waechter bis Fotokanten-Grundriss)"))
        if t:
            versucht = (f"Sichthuelle aus {f.get('fotos_abgestimmt')} Fotos (nur Obergrenze)" + ("; WIDERSPRUCH " + "; ".join(f.get("widerspruch", [])) if f.get("widerspruch") else "")
                        if f.get("belegt") else f"DOM1-Dachfamilie {((t.get('beste') or {}).get('form'))} per BIC (tools/dach_vermessen.py)")
            belege.append(GQ.nicht_bauen(f"Dach Teil {i} (Sichthuelle/DOM1)", "Sichthuelle ist nur Obergrenze, DOM1-Familie nur Gegenprobe - Dachgestalt kommt aus bauteile.dach_aus_profil (Foto-Dachflaeche)",
                                         seite="dach", versucht=versucht, wo=f"Dach Teil {i}"))
            if t.get("spitze"): belege.append(GQ.nicht_bauen(f"Spitze Teil {i} (DOM1-Pixel)", "Spitze aus DOM1-Pixelzahl = keine Foto-Messung", seite="dach", versucht="DOM1", wo="Spitze/Knauf"))
        teile.append(k)
        su, sv = np.ptp(uv[:, 0]), np.ptp(uv[:, 1])
        if i == haupt and gk_ is not None: belege += gk_[1]; continue
        belege.append(dict(seite="wand", element=f"Grundriss Teil {i}", quelle=f"LoD2 {lid} GroundSurface {i}", breite_u=round(su, 2), tiefe_v=round(sv, 2), rolle="basis",
                           flaeche_m2=round(fl[i], 1)))
    k = teile[0]
    for t in teile[1:]: k = k + t
    return k, belege, polys[haupt]


if __name__ == "__main__":
    k, bl, _ = gebaeude_aus_lod2(sys.argv[1])
    mesh = k.to_mesh(); V = np.asarray(mesh.vert_properties)[:, :3]
    print(f"Koerper {k.decompose().__len__()}, Volumen {k.volume():.0f} m3, z max {V[:, 2].max():.2f}")
    for b in bl: print(" ", b["element"], "|", b["quelle"][:80], "|", {x: y for x, y in b.items() if x in ("first", "hoehe", "neigung_grad")})
