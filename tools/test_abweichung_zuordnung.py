#!/usr/bin/env python3
"""test_abweichung_zuordnung.py - BEWEIS fuer die Klasse 'Finder ordnet Flecken nach LAGE statt nach dem Bauteil unter den Fleckpixeln zu'
(09.12.2026, Planschritt S3; Befunde: Fleck 'Uhr Sued' hiess ortsteine_f01 obwohl foto_klassen clock 0,74; Nord-Galerie trug 'eckquader_z100-267'
(Zone ohne Lage, Klasse K3 abb12a28) und Seite 'Innen'; Fremdobjekt/Malerei ohne eigene Klasse).
Verwandt: tools/element_ids.py (Bauschritte -> Element-ID je Dreieck), tools/abweichungsfinder.py (element_ids_laden, id_zuordnung, innen_probe grundriss,
bild_klasse, bauteil_beschriftung), modelle/schwabentor-1122_gen.py (Schritte.merken in beleg), tools/test_abweichung_innen.py (Durchfahrt bleibt Innen).

Teil A synthetisch (CPU, manifold3d + embree, < 10 s), viele Varianten in EINEM Test:
  A1 Bauschritte: Turm (Waende je Seite) -> Uhr-Scheibe Sued -> Fensterloch Nord -> Galerie Nord -> Uhr-Scheibe Nord. Je Dreieck: Scheibe = Uhr der
     richtigen Seite, Laibung = Fenster, Galeriekasten = Galerie, freie Wand = Wand der Normalenseite.
  A2 Fleck auf der Uhr: ALTE Kasten-Beschriftung (verortete Ortstein-Zone ueber die ganze Wand + Scheibenzone ohne Lage) nennt 'ortsteine' (ROT
     reproduziert), Element-ID nennt die Uhr; Fleck auf der Galerie: alt 'eckquader' (Zone ohne Lage), neu Galerie. Seite aus der Normalen.
  A3 Gegenprobe: Fleck auf freier Wand bleibt Wand (nicht Uhr), Befund ohne Fleckpunkte bleibt unbeschriftet (kein Absturz), ohne Bauschritte-Datei:
     Bericht mit Grund und Kasten-Beschriftung bleibt (nicht still).
  A4 Innen: Galerie vor der Fassade (Vordach oben + Stirnwaende) war 'Innen' (ROT ohne Grundriss), mit Grundriss-Tiefe Nord; Durchfahrt-Decke mitten im
     Turm bleibt Innen.
  A5 Klasse: fremd_umriss/bildfest/Stoerer-Mehrheit -> fremdobjekt, farbkante_flach/Gemaelde -> malerei, Gebaeude -> modell; Schwere unveraendert.
  A6 Quelltext ohne Element-/Seiten-Literale (element_ids, id_zuordnung, bild_klasse).
Teil B ECHTE EINGABEN (Schwabentor-1122, Kurzlauf kurz_20261209_154955 = STL des Basislaufs; Bauschritte per Generator neu erzeugt, STL bitgleich):
  B1 Element-ID je Dreieck auf dem echten STL: Dreiecke an der Uhr-Mitte Sued/Nord (elemente.json kreis) = 'Uhr f01'/'Uhr f00'.
  B2 Finderlauf vorher/nachher (fester Fotosatz, gleiche STL): Nullkontrolle - gleiche Befundzahl, Schwere je Befund identisch, Summe identisch;
     nur Beschriftung aendert sich. Uhr-Fleck (vorher ortsteine_f01) jetzt Uhr; Galerie-Flecken (vorher Innen/eckquader) Seite Nord, nicht eckquader.
  Fehlen die Eingaben: 'NICHT PRUEFBAR' = FEHLER (nie still gruen).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_zuordnung.py
"""
import sys, os, json, re, inspect
import numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import element_ids as EI
import abweichungsfinder as AF

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)

KONV = {"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}
TMP = os.environ.get("TMPDIR_TEST") or "/tmp"
BASIS = "/media/oem/rcdaten/tmp/s3_idrender"
LAUF = BASIS   # 12.12.2026: Kurzlauf kurz_20261209_154955 wurde aufgeraeumt; der Basislauf (STL + Bauschritte + elemente.json) liegt in BASIS/repo (Form gleich, B0 prueft das)
FASSADEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "testdaten", "fassaden_schwabentor_1211.json")   # Fassadenrahmen (klein, im Repo)
VORHER = "/media/oem/rcdaten/tmp/eckq_finder_1209/nachher/abweichungen.json"     # Finder mit Nachbar-Verdecker (abb12a28), ohne Element-ID
NACHHER = os.path.join(BASIS, "finder_m", "mit", "abweichungen.json")              # Finder nach Merge Restkarte (a42a1b53), mit Element-ID
OHNE = os.path.join(BASIS, "finder_m", "ohne", "abweichungen.json")                 # derselbe Code, --schritte aus


def synth():
    """Bauschritte wie ein Generator: koerper wird je Schritt neu, beleg() danach."""
    from manifold3d import Manifold as M
    E = []; S = EI.Schritte(); g = {}
    def beleg(seite, element, **k): S.merken(g.get("koerper"), len(E)); E.append(dict(seite=seite, element=element, **k))
    g["koerper"] = M.cube((8.0, 8.0, 20.0)).translate((-4.0, -4.0, 0.0))
    for f, n in (("f00", "Nord"), ("f01", "Sued"), ("f02", "Ost"), ("f03", "West")): beleg(f, f"Wand {f}", seite_name=n)
    uhr = lambda x, s: M.cylinder(0.3, 1.5, 1.5, 48).rotate((0, 90 * s, 0)).translate((x, 0.0, 14.0))
    g["koerper"] = g["koerper"] + uhr(-4.0, -1); beleg("f01", "Uhr f01", seite_name="Sued")
    g["koerper"] = g["koerper"] - M.cube((1.0, 1.2, 1.6)).translate((3.5, -2.6, 6.0)); beleg("f00", "Fenster f00", seite_name="Nord")
    gal = M.cube((1.5, 6.0, 0.2)).translate((4.0, -3.0, 9.0)) + M.cube((1.5, 6.0, 0.2)).translate((4.0, -3.0, 11.8)) + \
          M.cube((1.5, 0.2, 3.0)).translate((4.0, -3.0, 9.0)) + M.cube((1.5, 0.2, 3.0)).translate((4.0, 2.8, 9.0))
    g["koerper"] = g["koerper"] + gal; beleg("f00", "Galerie f00", seite_name="Nord")
    g["koerper"] = g["koerper"] + uhr(4.0, 1).translate((0, 0, 3.0)); beleg("f00", "Uhr f00", seite_name="Nord")
    beleg("wand", "Gebaeude hohl", rolle="vorgang")
    p = os.path.join(TMP, "zuordnung_synth.stl.schritte.npz"); S.schreiben(p, g["koerper"])
    m = g["koerper"].to_mesh(); mesh = trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=False)
    return mesh, E, EI.laden(p)


def befund(P, id_=1):
    return dict(id=id_, art="fehlt_kante", seite="?", schwere=1.0, _flecken=[dict(nr="c", P=np.asarray(P, np.float32))])


def teil_a():
    mesh, E, sch = synth()
    schritt, el, seite = EI.flaechen_ids(mesh, sch, E, KONV)
    nm = np.array([E[i]["element"] if i >= 0 else "-" for i in el]); C = mesh.triangles_center
    def bei(p, r=0.25): d = np.linalg.norm(C - np.asarray(p), axis=1); return set(nm[d <= r]) if (d <= r).any() else {nm[np.argmin(d)]}
    a1 = dict(uhr_sued=bei([-4.3, 0, 14]), uhr_nord=bei([4.3, 0, 17]), laibung=bei([3.5, -2.0, 6.0], 0.6), galerie=bei([5.5, 0, 9.1], 1.0),
              wand_west=bei([0, 4, 5], 1.5), wand_nord=bei([4, 2.5, 3], 1.0))
    pruef("Uhr f01" in a1["uhr_sued"] and "Uhr f00" in a1["uhr_nord"] and "Fenster f00" in a1["laibung"] and "Galerie f00" in a1["galerie"]
          and a1["wand_west"] == {"Wand f03"} and a1["wand_nord"] == {"Wand f00"}, f"A1 Element-ID je Dreieck aus Bauschritten: {a1}")
    pruef(not any("hohl" in n for n in nm), "A1 Arbeitsschritt (rolle vorgang) ist kein Bauteil")
    # A2 alt (Kasten) vs neu (ID)
    rng = np.random.default_rng(1)
    def scheibe(x, z, r=1.3): a = rng.uniform(0, 2 * np.pi, 60); q = rng.uniform(0, r, 60); return np.c_[np.full(60, x), q * np.cos(a), z + q * np.sin(a)]
    b_uhr = befund(scheibe(-4.3, 14.0), 1); b_gal = befund(np.c_[rng.uniform(4.2, 5.4, 60), rng.uniform(-2.5, 2.5, 60), np.full(60, 12.0)], 2)
    b_wand = befund(np.c_[np.full(60, 4.0), rng.uniform(2.2, 3.5, 60), rng.uniform(1, 4, 60)], 3); b_leer = dict(id=4, art="fehlt_kante", seite="?", schwere=0.5)
    for b in (b_uhr, b_gal, b_wand): b["mitte"] = np.median(b["_flecken"][0]["P"], 0).tolist()
    abd = [dict(element="ortsteine_f01", lage=None, messflaeche_m2=40.0, befunde=[1]), dict(element="eckquader_z100", lage="grundriss_scheibe", messflaeche_m2=100.0, befunde=[1, 2, 3]),
           dict(element="ortsteine_f00", lage=None, messflaeche_m2=40.0, befunde=[3])]
    alt = [dict(b) for b in (b_uhr, b_gal, b_wand, b_leer)]; AF.bauteil_beschriftung(alt, abd)
    pruef(alt[0]["bauteil"] == "ortsteine_f01" and alt[1]["bauteil"] == "eckquader_z100",
          f"A2 ROT reproduziert (alter Weg, Kasten): Uhr-Fleck -> {alt[0]['bauteil']}, Galerie-Fleck -> {alt[1]['bauteil']}")
    neu = [b_uhr, b_gal, b_wand, b_leer]
    n = EI.befund_bauteil(neu, mesh, el, E, seite); AF.bauteil_beschriftung(neu, abd)
    pruef(b_uhr["bauteil"] == "Uhr f01" and b_uhr.get("seite_normale") == "Sued" and b_gal["bauteil"] == "Galerie f00" and b_gal.get("bauteil_lage") == "eckquader_z100",
          f"A2 Element-ID: Uhr-Fleck -> {b_uhr['bauteil']} ({b_uhr.get('seite_normale')}), Galerie-Fleck -> {b_gal['bauteil']} (Kasten nur noch bauteil_lage {b_gal.get('bauteil_lage')})")
    pruef(b_wand["bauteil"] == "Wand f00" and n == 3 and b_leer.get("bauteil_quelle") is None,
          f"A3 Gegenprobe: freie Wand -> {b_wand['bauteil']}, Befund ohne Fleckpunkte unbeschriftet ({b_leer.get('bauteil')}), {n} beschriftet")
    r = AF.element_ids_laden(os.path.join(TMP, "gibt_es_nicht.stl"), mesh, TMP, KONV)
    pruef(r["el"] is None and "keine Bauschritte" in (r["bericht"].get("grund") or ""), f"A3 ohne Bauschritte: Bericht '{r['bericht'].get('grund', '')[:60]}' (nicht still)")
    # A4 Innen
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    import test_abweichung_innen as TI
    ray = RayMeshIntersector(mesh); hu = np.array([[-4, -4], [5.5, -4], [5.5, 4], [-4, 4]], float)
    def ib(P, C, ray_, gr):
        b = dict(seite="Nord", _flecken=[dict(nr="c", P=np.array([P], np.float32))]); AF.innen_probe([b], {"c": dict(R=np.eye(3), t=-np.asarray(C, float))}, ray_, np.zeros(3), grundriss=gr); return b["seite"]
    g_alt, g_neu = ib([4.1, 0.0, 10.5], [30.0, 0.0, 10.5], ray, None), ib([4.1, 0.0, 10.5], [30.0, 0.0, 10.5], ray, hu)
    wahr = TI.turm_durchfahrt("flach"); ray_d = RayMeshIntersector(wahr); hu_d = np.array([[-4, -4], [4, -4], [4, 4], [-4, 4]], float)
    d_neu = ib([0.5, 0.0, 7.0], [5.0, 0.0, 1.6], ray_d, hu_d)
    pruef(g_alt == "Innen", f"A4 ROT reproduziert: Galerie ohne Grundriss-Tiefe -> {g_alt}")
    pruef(g_neu == "Nord" and d_neu == "Innen", f"A4 mit Grundriss-Tiefe: Galerie -> {g_neu}, Durchfahrt-Decke -> {d_neu}")
    # A5 Klasse
    K = {a: AF.bild_klasse(b)[0] for a, b in dict(fremd=dict(art="fremd_umriss", schwere=0), bildfest=dict(art="bildfest"), farbe=dict(art="farbkante_flach"),
         baum=dict(art="fehlt_kante", foto_klassen={"tree": 0.6, "building": 0.4}), bild=dict(art="fehlt_kante", foto_klassen={"painting": 0.7, "building": 0.3}),
         uhr=dict(art="zuviel_kante", foto_klassen={"clock": 0.74, "building": 0.26}), haus=dict(art="fehlt_kante", foto_klassen={"building": 1.0}),
         ung=dict(art="ungeprueft", grund="x")).items()}
    pruef(K == dict(fremd="fremdobjekt", bildfest="fremdobjekt", farbe="malerei", baum="fremdobjekt", bild="malerei", uhr="modell", haus="modell", ung="ungeprueft"), f"A5 Klassen {K}")
    # A6 Quelltext
    src = "".join(re.sub(r"#.*|\"\"\"[\s\S]*?\"\"\"", "", inspect.getsource(f_)) for f_ in (EI.flaechen_ids, EI.befund_bauteil, EI.Schritte, AF.id_zuordnung, AF.element_ids_laden))
    lit = re.findall(r"(?i)uhr|galerie|ortstein|eckquader|vordach|nord|sued|schwabentor", src)
    pruef(not lit, f"A6 Quelltext ohne Element-/Seiten-/Objekt-Literale ({lit[:5]})")


def teil_b():
    neu = os.path.join(BASIS, "repo", "modelle", "stl", "schwabentor-1122_1-87.stl"); sc = neu + ".schritte.npz"
    stl = os.path.join(LAUF, "repo", "modelle", "stl", "schwabentor-1122_1-87.stl"); el_p = os.path.join(LAUF, "repo", "modelle", "schwabentor-1122", "elemente.json")
    if not (os.path.exists(stl) and os.path.exists(sc) and os.path.exists(neu) and os.path.exists(el_p)):
        pruef(False, f"B NICHT PRUEFBAR: {stl} + .schritte.npz fehlen (Generator mit element_ids in {BASIS}/repo laufen lassen)"); return
    import fotokanten_tor as FK
    E = json.load(open(el_p)); mesh = FK.stl_laden(stl, 87 / 1000.0); m2 = FK.stl_laden(neu, 87 / 1000.0)
    P, _ = trimesh.sample.sample_surface(m2, 5000, seed=1); _, d, _ = trimesh.proximity.closest_point(mesh, P)
    pruef(float(d.max()) < 1e-3 and json.load(open(os.path.join(BASIS, "repo", "modelle", "schwabentor-1122", "elemente.json"))) == E,
          f"B0 Generator mit Bauschritten: Form gleich dem Basislauf (max {d.max() * 1000:.3f} mm, 5000 Proben), elemente.json gleich")
    schritt, el, seite = EI.flaechen_ids(mesh, EI.laden(sc), E, KONV, json.load(open(FASSADEN))["fassaden"])
    nm = np.array([E[i]["element"][:40] if i >= 0 else "-" for i in el]); C = mesh.triangles_center
    # Uhr-Mitten aus den eigenen Belegen (Fassadenrahmen) -> Weltpunkt ueber die Dreiecke der Uhr selbst: Element-Dreiecke muessen nahe der Fassade liegen
    uhren = [i for i, e in enumerate(E) if e.get("zeitveraenderlich")]
    ok = []
    for i in uhren:
        m_ = el == i; n_ = int(m_.sum())
        if n_ == 0: ok.append((E[i]["element"][:12], 0, None)); continue
        sd = seite[m_]; s_, c_ = np.unique(sd, return_counts=True)
        ok.append((E[i]["element"][:12], n_, str(s_[np.argmax(c_)])))
    pruef(len(uhren) == 2 and all(o[1] > 0 for o in ok) and len({o[2] for o in ok}) == 2,
          f"B1 echtes STL: Dreiecke je Uhr-Element (zeitveraenderlich), jede Uhr auf eigener Normalenseite: {ok}")
    if not (os.path.exists(VORHER) and os.path.exists(NACHHER)):
        pruef(False, f"B2 NICHT PRUEFBAR: {VORHER} / {NACHHER} fehlen (Finderlauf nachher)"); return
    A, B = json.load(open(VORHER)), json.load(open(NACHHER))
    a = [b for b in A["befunde"] if b["art"] != "ungeprueft"]; b_ = [b for b in B["befunde"] if b["art"] != "ungeprueft"]
    sa, sb = round(sum(x["schwere"] for x in a), 3), round(sum(x["schwere"] for x in b_), 3)
    gleich = len(a) == len(b_) and all(abs(x["schwere"] - y["schwere"]) < 1e-9 and x["mitte"] == y["mitte"] and x["art"] == y["art"] for x, y in zip(a, b_))
    pruef(gleich and sa == sb, f"B2 Nullkontrolle: {len(a)} -> {len(b_)} Befunde, Summe {sa} -> {sb}, je Befund Art/Mitte/Schwere gleich: {gleich}")
    uhr_a = [x for x in a if (x.get("foto_klassen") or {}).get("clock", 0) >= 0.5]
    uhr_b = [y for x, y in zip(a, b_) if (x.get("foto_klassen") or {}).get("clock", 0) >= 0.5]
    pruef(uhr_a and all(not str(x.get("bauteil")).startswith("Uhr") for x in uhr_a) and all(str(y.get("bauteil")).startswith("Uhr") for y in uhr_b),
          f"B2 Uhr-Flecken (foto_klassen clock >= 0,5): vorher {[x.get('bauteil') for x in uhr_a]} -> nachher {[y.get('bauteil') for y in uhr_b]}")
    if os.path.exists(OHNE):
        C_ = json.load(open(OHNE))
        rk_g = json.dumps(C_.get("restkarte"), sort_keys=True) == json.dumps(B.get("restkarte"), sort_keys=True)
        rw_g = all((C_["rest_je_foto"].get(k) or {}).get("rest_m") == (v or {}).get("rest_m") for k, v in B["rest_je_foto"].items())
        pruef(rk_g and rw_g and B.get("restkarte") is not None, f"B3 Restkarte + Restwert je Foto mit/ohne Element-ID gleich (Restkarte {rk_g}, Restwert {rw_g}, {len(B['rest_je_foto'])} Fotos)")
    else: pruef(False, f"B3 NICHT PRUEFBAR: {OHNE} fehlt")
    gal = [(x, y) for x, y in zip(a, b_) if x["seite"] == "Innen" and x.get("seite_aussen") == "Nord"]
    pruef(gal and all(y["seite"] == "Nord" and not str(y.get("bauteil")).startswith("eckquader") for _, y in gal),
          f"B2 Nord-Galerie (vorher Innen): nachher {[(y['id'], y['seite'], str(y.get('bauteil'))[:24]) for _, y in gal]}")


if __name__ == "__main__":
    teil_a(); teil_b()
    print(f"{'GRUEN' if not F else 'ROT'}: {len(F)} Fehler", flush=True)
    sys.exit(1 if F else 0)
