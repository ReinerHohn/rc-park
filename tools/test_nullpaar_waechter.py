#!/usr/bin/env python3
"""test_nullpaar_waechter.py - STAENDIGER NULLPAAR-WAECHTER fuer die Urteilsfunktionen der Kurzkette (10.12.2026, Planschritt M1b, Klasse
"Urteil kippt ohne echte Aenderung": Gitter-Ursprung 21-25 Regionen, Vorlauf nach Uhrzeit 0-4 Regionen NEU, kam_px je STL 43 -> 129 m).

Jede Urteilsfunktion, die ueber "besser/schlechter/neu/rot" entscheidet, ist hier ANGEMELDET (REGISTER) und muss alle ihre Null-Transformationen
bestehen - Aenderungen der Eingabe, die nichts Echtes aendern und das Urteil daher NICHT aendern duerfen:
  gitter     Gitter-/Koordinatenursprung verschieben (ganze Feinzellen: bitgleich; beliebig: gleiche rote Orte, Laenge +-LAENGE_TOL)
  reihenfolge Reihenfolge der Fotos/Kameras/Referenzen/Elemente/Zonen vertauschen
  unbeteiligt unbeteiligten Lauf (fremder Zweig) bzw. unbeteiligte Referenz (gleiches STL) zufuegen
  gleich     dasselbe STL zweimal (alt == neu) -> 0 Regionen / kein NEU / kein Rueckschritt
  netz       Netz umsortieren (Dreiecksreihenfolge) -> dieselben Treffer/Tiefen/Modellkanten
  faeden     Masken mit 1 gegen 4 Faeden vorrechnen -> dasselbe Ergebnis
ANMELDEPFLICHT (ROT): jede oeffentliche Funktion urteil/*_urteil/urteilen/regionen*/bilanz in einem Modul der Urteilskette (UMFANG) und in jedem Werkzeug,
das tools/kurzkette.py aufruft, steht im REGISTER oder mit Grund in AUSNAHMEN; ein Werkzeug der Kurzkette mit solchen Funktionen steht in UMFANG oder
MODUL_AUSNAHMEN (mit Grund). Neue Urteilsfunktion ohne Anmeldung -> rot. Angemeldete Funktion, die es nicht mehr gibt -> rot (Register veraltet).
GEGENPROBE des Waechters: eine absichtlich reihenfolgeabhaengige Attrappe muss rot werden (sonst ist der Waechter blind).
Synthetisch, netzfrei, ohne GPU, < 30 s. Aufruf: python3 -I tools/test_nullpaar_waechter.py   (Schnelltest)"""
import os, sys, re, json, ast, copy, time, random, inspect
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
F = []
LAENGE_TOL = 0.35          # B beliebiger Gitterversatz, Laenge je roter Region gegen ihr Mittel ueber 8 Versaetze. Gemessen 10.12. (klare Szene, 16 Versaetze):
                           #   ASH (27 Gitter) -16..+14 %, altes Ein-Gitter-Messgeraet -26..+72 % -> 0,35 trennt beide (Rueckfall auf ein Gitter = ROT)
URTEIL_RE = re.compile(r"^(urteil|urteilen|[a-z0-9_]+_urteil|regionen[a-z0-9_]*|bilanz)$")
UMFANG = ("aenderung_foto_tor", "bestenliste_tor", "kette_urteil", "bauweise_bilanz", "bestand_tor", "tiefenprobe_flecken")
AUSNAHMEN = {   # modul.funktion -> Grund (kein eigenes Vergleichsurteil oder ueber eine angemeldete Funktion abgedeckt)
    "kette_urteil.finder_urteil": "liest nur die Finder-Arbeitsliste und prueft stl_sha1 (kein Vergleich alt/neu); Stale-Pruefung in test_kette_urteil",
    "bestand_tor.eingang_urteil": "Eingangsmasse gegen Bestand: Messwerte je Schluessel (dict) - OFFEN: noch keine Null-Transformationen angemeldet",
    "kurzkette.urteil_schreiben": "schreibt nur kette_urteil.urteil (angemeldet) in den Laufordner",
    "kurzkette.zweig_urteil": "Zweig-Abnahme aus fertigen Zahlen E0/E1 (keine Messung) - OFFEN: Null-Transformation reihenfolge fehlt",
}
MODUL_AUSNAHMEN = {  # Werkzeug der Kurzkette mit Urteils-Namen, aber nicht im UMFANG -> Grund
    "gesamtkette": "Stufen-Notizen der Gesamtkette (stufigkeit_urteil, tor_urteil_notizen) - Ketten-Steuerung, kein Vergleich alt/neu",
    "befund_status": "merge_urteil = Befund-Frist/Status, kein Messurteil",
    "erfindung_tor": "Beleg-Frage je Foto (ein Modell, kein Vergleich alt/neu) - OFFEN: reihenfolge noch nicht angemeldet",
    "kurzkette": "Ablauf; Urteilsfunktionen einzeln in AUSNAHMEN",
}


def pruef(b, t):
    print(("ok   " if b else "FEHLER ") + t)
    if not b: F.append(t)


# ------------------------------------------------------------------ synthetische Szene (Foto-Dicts wie aenderung_foto_tor.masken_vergleich)
def fotos_aus_punkten(AT, faelle, versatz):
    T = getattr(AT, "ASH_TEILUNG", 3); out = []
    for nr, teile in faelle:
        vox, fein = {}, {}
        for P, L, s in teile:
            for ziel, kante in ((vox, AT.BUENDEL_M), (fein, AT.BUENDEL_M / T)):
                kk = np.floor((P + versatz) / kante).astype(np.int64)
                for key, l in zip(map(tuple, kk.tolist()), L):
                    e = ziel.setdefault(key, [0.0, 0.0]); e[s] += float(l)
        out.append(dict(nr=nr, voxel=vox, voxel_fein=fein))
    return out


def klare_szene(seed=7):
    """Drei Kantenzuege weit auseinander (>= 6 m), je 8-10 Fotos schlechter, einer mit 2 besser; ein kurzer Zug weit unter MELDE_M. Rote Laengen
    liegen weit ueber der Meldeschwelle (Grenzfaelle nahe MELDE_M gehoeren NICHT hierher - die sind die gemessene Grenze, siehe Doku M1b)."""
    rng = np.random.default_rng(seed); faelle = {f"f{i:02d}": [] for i in range(12)}
    zuege = [((0, 0, 5), (4, 0, 5), range(0, 10), (), 2.0), ((10, 3, 12), (10, 3, 16), range(1, 9), (10, 11), 2.0),
             ((-8, 9, 20), (-5, 12, 20), range(2, 12), (), 2.0), ((15, -8, 3), (15.4, -8, 3), range(0, 6), (), 0.5)]
    for a, b, fs, fb, fak in zuege:
        a, b = np.array(a, float), np.array(b, float)
        for i in list(fs) + list(fb):
            t = np.linspace(0, 1, 200)[:, None]; P = a + (b - a) * t + rng.normal(0, 0.02, (200, 3))
            faelle[f"f{i:02d}"].append((P, np.full(200, np.linalg.norm(b - a) / 200 * fak), 1 if i in fb else 0))
    return list(faelle.items())


def kanon(R, d=np.zeros(3)):
    """Regionen -> vergleichbare Form (Mitte in den Ausgangsrahmen zurueck, auf 0,1 m - die Mitte ist vor dem Abzug schon auf 0,01 m gerundet; sortiert)."""
    return sorted((r["urteil"], tuple(round(float(x) - float(o), 1) for x, o in zip(r["mitte"], d)), round(r["laenge_m"], 2), tuple(r["fotos_schlechter"]),
                   tuple(r["fotos_besser"])) for r in R)


def rot_orte(E):
    return sorted(tuple(e["mitte"]) for e in E["rot"])


def gleiche_orte(A, B, tol=1.0):
    return len(A) == len(B) and all(min(np.linalg.norm(np.subtract(a, b)) for b in B) <= tol for a in A)


# ------------------------------------------------------------------ Pruefungen je angemeldeter Funktion
def p_regionen(AT, BT):
    """aenderung_foto_tor.regionen (+ regionen_ash) und bestenliste_tor.urteil auf der klaren Szene."""
    fa = klare_szene(); f0 = fotos_aus_punkten(AT, fa, np.zeros(3)); R0 = AT.regionen(f0)
    ref = dict(name="main", ausgenommen=[]); E0 = BT.urteil([(ref, R0)], {"befunde": []})
    out = [("vorbedingung", len(E0["rot"]) == 3 and len(E0["unter_schwelle"]) >= 1, f"klare Szene: {len(E0['rot'])} rot (soll 3), {len(E0['unter_schwelle'])} unter Schwelle")]
    T = getattr(AT, "ASH_TEILUNG", 3); Bf = AT.BUENDEL_M / T
    for k in ([1, 0, 0], [0, 2, 1], [4, 5, 7]):                     # ganze Feinzellen: Mittelung ueber die Gitter -> bitgleich
        d = np.array(k, float) * Bf; R = AT.regionen(fotos_aus_punkten(AT, fa, d))
        out.append((f"gitter ganze Feinzellen {k}", kanon(R, d) == kanon(R0), f"{len(R)} Regionen gegen {len(R0)}"))
    rng = np.random.default_rng(3); EE = []
    for j in range(8):                                               # beliebiger Versatz: gleiche rote Orte, Laenge je Ort im Rahmen ihres Mittels
        d = rng.uniform(0, 1, 3) * AT.BUENDEL_M; R = AT.regionen(fotos_aus_punkten(AT, fa, d))
        for r in R: r["mitte"] = [x - o for x, o in zip(r["mitte"], d)]; r["kasten"] = [[x - o for x, o in zip(r["kasten"][q], d)] for q in (0, 1)]
        EE.append((d, BT.urteil([(ref, R)], {"befunde": []})))
    orte = rot_orte(E0); n_ok = all(gleiche_orte(rot_orte(E), orte) for _, E in EE)
    out.append(("gitter beliebig (8 Versaetze): Zahl und Orte der roten Regionen", n_ok, f"rot je Versatz {[len(E['rot']) for _, E in EE]} gegen {len(orte)}"))
    if n_ok:
        L = np.array([[next(e["laenge_m"] for e in E["rot"] if np.linalg.norm(np.subtract(e["mitte"], o)) <= 1.0) for o in orte] for _, E in EE]); Lm = L.mean(0)
        abw = np.abs(L / Lm - 1).max(0)
        out.append((f"gitter beliebig: Laenge je roter Region <= {LAENGE_TOL:.0%} vom Mittel", bool((abw <= LAENGE_TOL).all()),
                    f"groesste Abweichung je Region {np.round(abw, 2).tolist()}, Mittel {np.round(Lm, 1).tolist()} m"))
    fp = list(f0); random.Random(5).shuffle(fp)
    out.append(("reihenfolge Fotos", kanon(AT.regionen(fp)) == kanon(R0), "Regionen nach Vertauschen der Fotos"))
    leer = [dict(nr=F_["nr"], voxel={}, voxel_fein={}) for F_ in f0]
    E_leer = BT.urteil([(ref, AT.regionen(leer))], {"befunde": []})
    out.append(("gleich (dasselbe STL zweimal)", AT.regionen(leer) == [] and E_leer["rot"] == [] and E_leer["n_gruppen"] == 0, f"{len(AT.regionen(leer))} Regionen"))
    E_u = BT.urteil([(ref, R0), (dict(name="gleiches_stl", ausgenommen=[]), AT.regionen(leer))], {"befunde": []})
    out.append(("unbeteiligt: Referenz = neues STL zugefuegt", rot_orte(E_u) == rot_orte(E0) and len(E_u["unter_schwelle"]) == len(E0["unter_schwelle"]), f"rot {len(E_u['rot'])}"))
    R_b = AT.regionen(fotos_aus_punkten(AT, fa, np.zeros(3)))                 # zweite Referenz mit denselben Befunden: Gruppen bleiben, Reihenfolge egal
    E_ab = BT.urteil([(ref, R0), (dict(name="b", ausgenommen=[]), R_b)], {"befunde": []}); E_ba = BT.urteil([(dict(name="b", ausgenommen=[]), R_b), (ref, R0)], {"befunde": []})
    out.append(("reihenfolge Referenzen", rot_orte(E_ab) == rot_orte(E_ba) and [e["referenzen"] for e in E_ab["rot"]] == [e["referenzen"] for e in E_ba["rot"]],
                f"{len(E_ab['rot'])} gegen {len(E_ba['rot'])}"))
    return out


def p_masken_vergleich(AT):
    """aenderung_foto_tor.masken_vergleich: alt == neu -> keine Aenderung, kein Voxel."""
    H, W = 60, 80; dep = np.full((H, W), 20.0, np.float32); hit = np.zeros((H, W), bool); hit[10:50, 20:60] = True
    bad = np.zeros((H, W), bool); bad[30, 20:60] = True
    m = dict(hit=hit, dep=np.where(hit, dep, np.nan), bad=bad, me=bad, R=np.eye(3), t=np.zeros(3), P0=dict(W=W, H=H, f=100.0, cx=40.0, cy=30.0), kam_px=2.5)
    r, _ = AT.masken_vergleich("f0", m, copy.deepcopy(m), np.zeros(3), mit_bild=False)
    return [("gleich (alt == neu)", r["aender_px"] == 0 and not r["voxel"] and not r.get("voxel_fein") and not r.get("lineal_ungepaart"), f"{r['aender_px']} Pixel")]


def p_netz(AT):
    """Netz umsortieren: Treffer/Tiefe/Modellkanten des Finder-Renders (abweichungsfinder.rendern + modellkanten) unabhaengig von der Dreiecksreihenfolge."""
    import trimesh
    m = trimesh.util.concatenate([trimesh.creation.box((4, 3, 6)), trimesh.creation.box((2, 2, 2), transform=trimesh.transformations.translation_matrix((0, 0, 4)))])
    p = np.random.default_rng(1).permutation(len(m.faces)); m2 = trimesh.Trimesh(m.vertices.copy(), m.faces[p].copy(), process=False)
    th = 0.3; R = np.array([[np.cos(th), -np.sin(th), 0], [0, 0, -1], [np.sin(th), np.cos(th), 0]]) @ np.eye(3)
    C = np.array([-6.0, -14.0, 2.5]); R = R; t = -R @ C
    cam = dict(k=dict(t=t.tolist()), R=R); P0 = dict(W=96, H=72, f=80.0, cx=48.0, cy=36.0)
    K1 = AT.modell_karten(cam, trimesh.ray.ray_triangle.RayMeshIntersector(m), m, P0)
    K2 = AT.modell_karten(cam, trimesh.ray.ray_triangle.RayMeshIntersector(m2), m2, P0)
    ok = K1["hit"].sum() > 500 and np.array_equal(K1["hit"], K2["hit"]) and np.allclose(np.nan_to_num(K1["dep"]), np.nan_to_num(K2["dep"]), atol=1e-4) \
        and np.array_equal(K1["me"], K2["me"])
    return [("netz umsortiert", bool(ok), f"Treffer {int(K1['hit'].sum())}/{int(K2['hit'].sum())}, Kantenpixel {int(K1['me'].sum())}/{int(K2['me'].sum())}")]


def p_faeden(BT):
    """bestenliste_tor.vorrechnen: 1 gegen 4 Faeden, Auftraege in anderer Reihenfolge -> dieselben Masken je Kamera."""
    class Attrappe:
        EIGEN = None
        def __init__(self): self.mem = {}
        def rechnen(self, cam, kam=None):
            time.sleep(0.002 * (hash(cam["nr"]) % 3)); rng = np.random.default_rng(int(cam["nr"][1:]))
            self.mem[cam["nr"]] = rng.integers(0, 255, 64).tobytes()
    kams = [dict(nr=f"k{i}") for i in range(24)]
    A, B = Attrappe(), Attrappe(); BT.vorrechnen([(A, c) for c in kams], 1); BT.vorrechnen([(B, c) for c in reversed(kams)], 4)
    return [("faeden 1 gegen 4", A.mem == B.mem and len(A.mem) == 24, f"{len(A.mem)}/{len(B.mem)} Masken")]


def p_zonen(BT):
    """bestenliste_tor.zonen_urteil + stl_zone (S03 Zonen-Tor): reihenfolge (Regionen/globale Rot vertauscht), gitter (alles um denselben Vektor verschoben),
    gleich (nichts gegen den Vorlauf schlechter -> 0 ROT), netz (Dreiecksreihenfolge/Eckreihenfolge -> Zone leer)."""
    def g(x, L, h=0.5):
        return dict(urteil="schlechter", mitte=[x, 0.0, 0.0], kasten=[[x - h, -h, -h], [x + h, h, h]], laenge_m=L, n_schlechter=9, n_besser=1, fotos_schlechter=[])
    def glob(x, L): r = g(x, L); return dict(r, kennung=BT.kennung(r), referenzen=["main"], text="t")
    def lauf(RG, GL, s=0.0):
        sh = lambda r: dict(r, mitte=[r["mitte"][0] + s, r["mitte"][1] + s, r["mitte"][2] + s], kasten=[[v + s for v in r["kasten"][0]], [v + s for v in r["kasten"][1]]])
        Z = [[[-1 + s] * 3, [1 + s] * 3]]
        U = BT.zonen_urteil(dict(rot=[sh(x) for x in GL], gedeckt=[], unter_schwelle=[]), [sh(x) for x in RG],
                            lambda k: any(BT._ueberlappt(k, z, 0.8) for z in Z), lambda k, rn: 0.6)
        return (sorted(round(e["mitte"][0] - s, 2) for e in U["rot"]), sorted(round(e["mitte"][0] - s, 2) for e in U["geerbt"]),
                sorted(round(e["mitte"][0] - s, 2) for e in U.get("warnung_ausserhalb") or []))   # (b) ausserhalb warnt nur (S03-Folgefix 10.12.)
    RG = [g(0, 40), g(30, 20), g(60, 5)]; GL = [glob(0, 50), glob(90, 30)]
    a = lauf(RG, GL); b = lauf(list(reversed(RG)), list(reversed(GL))); c = lauf(RG, GL, s=3.37)
    rng = np.random.default_rng(2); T = rng.random((300, 3, 3)) * 5; P = T[rng.permutation(len(T))][:, [1, 2, 0]]
    return [("reihenfolge", a == b and a[0] == [0] and a[2] == [30], f"{a} / {b}"), ("gitter (Verschiebung)", a == c, f"{a} / {c}"),
            ("gleich (nichts gegen Vorlauf schlechter)", lauf([], GL) == ([], [0, 90], []), str(lauf([], GL))),
            ("netz (Dreiecks-/Eckreihenfolge)", BT.stl_zone(P, T)["status"] == "leer", BT.stl_zone(P, T)["status"])]


def region(x, y, z, L, refs=("main", "vorlauf")):
    return dict(kennung=f"bestenliste@x{x:.1f}y{y:.1f}z{z:.1f}", mitte=[x, y, z], kasten=[[x - .4, y - .4, z - .4], [x + .4, y + .4, z + .4]], laenge_m=L,
                n_schlechter=5, n_besser=1, referenzen=list(refs))


def p_kette_regionen(KU):
    J = dict(rot=[region(1, 1, 5, 50), region(9, 2, 7, 30, ("main",)), region(-4, 8, 20, 12)], unter_schwelle=[region(3, -3, 2, 6)], gedeckt=[])
    JV = dict(rot=[region(1.1, 1, 5, 48), region(20, 0, 9, 25)], unter_schwelle=[], gedeckt=[])
    z = lambda Z: sorted((x["ampel"], x["quelle"], tuple(np.round(x["mitte"], 2))) for x in Z)
    U0 = KU.regionen_urteil(J, JV, "vorlauf"); out = []
    Jp = dict(J, rot=list(reversed(J["rot"]))); JVp = dict(JV, rot=list(reversed(JV["rot"])))
    out.append(("reihenfolge Regionen", z(KU.regionen_urteil(Jp, JVp, "vorlauf")) == z(U0), ""))
    d = np.array([0.37, -1.21, 0.55])
    sch = lambda X: dict(X, rot=[dict(r, mitte=list(np.add(r["mitte"], d))) for r in X["rot"]], unter_schwelle=[dict(r, mitte=list(np.add(r["mitte"], d))) for r in X["unter_schwelle"]])
    Ud = KU.regionen_urteil(sch(J), sch(JV), "vorlauf")
    out.append(("gitter (Ursprung beider Laeufe verschoben)", [x["ampel"] for x in sorted(Ud, key=lambda x: x["mitte"])] == [x["ampel"] for x in sorted(U0, key=lambda x: x["mitte"])], ""))
    Ug = KU.regionen_urteil(J, copy.deepcopy(J), "vorlauf")
    out.append(("gleich (Vorlauf = Lauf)", not any(x["ampel"] in ("NEU", "BESSER") for x in Ug), str(sorted({x["ampel"] for x in Ug}))))
    # gitter (Zerfall): dieselbe Kante zerfaellt je Gitterversatz anders in Teilregionen (gemessen 073400: 639 BESSER in 72 Nullpaaren) - gleiche Summe am Ort
    Jz = dict(J, rot=[region(1.0, 1.0, 5.0, 30), region(2.2, 1.4, 5.3, 12), region(9, 2, 7, 30, ("main",)), region(-4, 8, 20, 12)],
              unter_schwelle=[region(0.2, 0.3, 4.6, 8), region(3, -3, 2, 6)])
    Jz2 = dict(J, rot=[region(-4, 8, 20, 12), region(9.3, 2.1, 7, 22, ("main",))], unter_schwelle=[region(1.4, 1.1, 5.1, 9.8), region(0.8, 0.6, 4.9, 9.6),
              region(2.0, 1.5, 5.2, 9.9), region(0.3, 1.6, 5.4, 9.7), region(1.1, 0.2, 4.4, 9.6), region(3, -3, 2, 6), region(8.4, 1.8, 7.1, 8, ("main",))])
    for a, b, t in ((J, Jz, "Vorlauf zerfallen"), (Jz, J, "Lauf zerfallen"), (Jz2, J, "Lauf unter Schwelle zerfallen"), (J, Jz2, "Vorlauf unter Schwelle zerfallen")):
        Uz = KU.regionen_urteil(a, b, "vorlauf"); nb = [(x["ampel"], x["grund"][:60]) for x in Uz if x["ampel"] in ("NEU", "BESSER")]
        out.append((f"gitter (Zerfall in Teilregionen, gleiche Ort-Summe): {t}", not nb, str(nb)))
    # messgeraet (10.12.2026 S01, kurz_20261210_153506 -> 200352: STL bitgleich, Kamera-Pool 452 -> 952, 6 Regionen 'neu schlechter'): dasselbe Modell mit
    # anderem Kamerasatz gemessen -> Laengen skalieren mit der Fotozahl; das Urteil darf daraus weder NEU noch BESSER machen
    m0 = dict(lineal="l", pool_n=452, kanten_beleg=0, n_kameras=161, kamerasatz_sha="a", neu_sha="s")
    m1 = dict(m0, pool_n=952, kanten_beleg=500, n_kameras=231, kamerasatz_sha="b")
    gr = lambda X, f: dict(X, rot=[dict(r, laenge_m=r["laenge_m"] * f) for r in X["rot"]], unter_schwelle=[dict(r, laenge_m=r["laenge_m"] * f) for r in X["unter_schwelle"]])
    for f in (2.5, 0.4):
        Um = KU.regionen_urteil(dict(gr(J, f), messgeraet=m1), dict(J, messgeraet=m0), None)
        nb = [(x["ampel"], x["grund"][:60]) for x in Um if x["ampel"] in ("NEU", "BESSER")]
        out.append((f"messgeraet (gleiches STL, anderer Kamera-Pool, Laengen x{f})", not nb, str(nb)))
    return out


def p_kette_bauteile(KU):
    ES = [dict(name=f"Gesims f0{i} z{10 + i}.5", klasse="vektor_fotomass") for i in range(4)] + [dict(name="Fenster f01 u +0.30 z 8.0", klasse="raster")]
    EN = copy.deepcopy(ES); EN[1]["klasse"] = "raster"; EN.append(dict(name="Erker f02 z 6.0", klasse="vektor_fotomass"))
    z = lambda U: (U["zaehl"], U["nenner"], U["dazu"])
    U0 = KU.bauteile_urteil(ES, EN, ES); out = []
    out.append(("reihenfolge Elemente", z(KU.bauteile_urteil(list(reversed(ES)), list(reversed(EN)), list(reversed(ES)))) == z(U0), str(U0["zaehl"])))
    Ug = KU.bauteile_urteil(ES, copy.deepcopy(ES), copy.deepcopy(ES))
    out.append(("gleich (Stand = Lauf)", Ug["zaehl"].get("NEU", 0) == 0 and Ug["zaehl"].get("BESSER", 0) == 0, str(Ug["zaehl"])))
    return out


def p_kette_bestand(KU):
    EB = dict(rueckschritt=["vorbau_f00 F1 0.6->0.4", "uhr_f00 F1 0.6->0.5"], zonen=dict(fenster_f04="gleich", uhr_f00="besser"))
    z = lambda X: sorted((x["ampel"], x["text"]) for x in X)
    EBp = dict(rueckschritt=list(reversed(EB["rueckschritt"])), zonen=dict(reversed(list(EB["zonen"].items()))))
    return [("reihenfolge Zonen/Rueckschritte", z(KU.bestand_urteil(EBp, EB)) == z(KU.bestand_urteil(EB, EB)), ""),
            ("gleich (Vorlauf = Lauf)", not any(x["ampel"] == "NEU" for x in KU.bestand_urteil(EB, copy.deepcopy(EB))), "")]


def p_kette_urteil(KU):
    """kette_urteil.urteil/vorlauf_waehlen: unbeteiligter Lauf eines fremden Zweigs zwischen Vorfahr und Lauf aendert nichts."""
    w = __import__("pfade").temp_ordner("nullpaar_waechter_"); stand = os.path.join(w, "STAND"); os.makedirs(stand)

    def kurz(name, commit, rot):
        d = os.path.join(w, name); os.makedirs(os.path.join(d, "bestenliste")); os.makedirs(os.path.join(d, "repo", "modelle", "o", "audit"))
        json.dump(dict(werkzeug="tools/bestenliste_tor.py", melde_m=10.0, rot=rot, unter_schwelle=[], gedeckt=[],
                       referenzen=[dict(name="main", stl="/x/main.stl"), dict(name="vorlauf", stl="STAND")]), open(os.path.join(d, "bestenliste", "bestenliste_tor.json"), "w"))
        json.dump(dict(ziel="o", stand=stand, aus=d, commit=commit, bestand=dict(rueckschritt=[], zonen={})), open(os.path.join(d, "kurzkette_ergebnis.json"), "w"))
        return d
    BAUM = {("ca", "cl"): True, ("ca", "cx"): True, ("cx", "cl"): False, ("cl", "cx"): False}
    ahnen = lambda a, b: True if a == b else BAUM.get((a, b))
    kurz("kurz_20261210_010000", "ca", [region(1.0, 1.0, 5.0, 50.0)]); L = kurz("kurz_20261210_030000", "cl", [region(1.2, 1.0, 5.1, 51.0)])
    if "ahnen" not in inspect.signature(KU.urteil).parameters:
        return [("unbeteiligt: fremder Lauf", False, "kette_urteil.urteil ohne Abstammung (Vorlauf nach Uhrzeit)")]
    U0 = KU.urteil(L, "auto", ahnen=ahnen)
    kurz("kurz_20261210_020000", "cx", [region(20.0, 0.0, 9.0, 40.0)])
    U1 = KU.urteil(L, "auto", ahnen=ahnen)
    z = lambda U: {a: U["zaehl"][a] for a in ("NEU", "GEERBT", "BESSER")}
    return [("unbeteiligt: fremder Zweig-Lauf zugefuegt", z(U0) == z(U1), f"{z(U0)} gegen {z(U1)}")]


def p_bauweise(BB):
    import gestalt_quelle as GQ
    gq = lambda w: GQ.messung(w, fotos=[f"f{i}.jpg" for i in range(4)])
    E = [dict(seite="f00", element="Wand f00 (Ebene aus Fotokanten)", quelle="tools/wandlage_fotokanten.py", gestalt_quelle=gq("wandlage_fotokanten")),
         dict(seite="f00", element="Zeltdach Vektor", quelle="tools/dach_punkte.py", gestalt_quelle=gq("dach_punkte")),
         dict(seite="wand", element="Teil 0: Wand bis Traufe", quelle="dach_bauen.gebaeude_aus_lod2", rolle="basis"),
         dict(seite="f01", element="5 Fenster Fassade f01 (automatisch erkannt)", quelle="OWLv2 auf dem Mehrfoto-Ortho"),
         dict(seite="wand", element="Dach aus Sichthuelle", quelle="tools/dach_profil_wolke.py dichte Wolke"),
         dict(seite="wand", element="Hohlraum bleibt geschlossen", quelle="bauteile.entlueften")]
    w = __import__("pfade").temp_ordner("nullpaar_bauweise_")

    def obj(n, el, extra=False):
        d = os.path.join(w, n); os.makedirs(os.path.join(d, "audit")); json.dump(el, open(os.path.join(d, "elemente.json"), "w"))
        if extra: json.dump(dict(rot=[]), open(os.path.join(d, "audit", "bestenliste_tor.json"), "w"))
        return d
    z = lambda B: (B["x"], B["N"], B["klassen"], B["werkzeuge"])
    B0 = BB.bilanz(obj("a", E)); out = [("vorbedingung", B0["N"] >= 4 and B0["x"] == 2, f"{B0['x']}/{B0['N']}")]
    out.append(("reihenfolge Elemente", z(BB.bilanz(obj("b", list(reversed(E))))) == z(B0), ""))
    out.append(("unbeteiligt: fremde Datei im Objektordner", z(BB.bilanz(obj("c", E, extra=True))) == z(B0), ""))
    return out


def p_bestand(BT_):
    rng = np.random.default_rng(4)
    best = dict(zonen={z: dict(f1={f"f{i}": round(float(rng.uniform(0.4, 0.8)), 4) for i in range(6)}, nullrauschen=0.01) for z in ("uhr_f00", "fenster_f04", "vorbau_f00")})
    neu = {z: dict(B["f1"]) for z, B in best["zonen"].items()}; out = []
    U0 = BT_.urteil(best, neu)
    out.append(("gleich (dasselbe STL zweimal)", U0["rueckschritt"] == [] and all(v["urteil"] == "gleich" for v in U0["zonen"].values()), str({z: v["urteil"] for z, v in U0["zonen"].items()})))
    neu2 = copy.deepcopy(neu); neu2["vorbau_f00"] = {f: v - 0.2 for f, v in neu2["vorbau_f00"].items()}
    Ua = BT_.urteil(best, neu2)
    bp = dict(zonen=dict(reversed([(z, dict(B, f1=dict(reversed(list(B["f1"].items()))))) for z, B in best["zonen"].items()])))
    np_ = dict(reversed([(z, dict(reversed(list(v.items())))) for z, v in neu2.items()]))
    Ub = BT_.urteil(bp, np_)
    out.append(("reihenfolge Zonen/Fotos", sorted(Ua["rueckschritt"]) == sorted(Ub["rueckschritt"]) and len(Ua["rueckschritt"]) == 1
                and {z: v["urteil"] for z, v in Ua["zonen"].items()} == {z: v["urteil"] for z, v in Ub["zonen"].items()}, str(Ua["rueckschritt"])))
    return out


REGISTER = {   # modul.funktion -> (Pruefung, Module)
    "aenderung_foto_tor.regionen": ("p_regionen", ("aenderung_foto_tor", "bestenliste_tor")),
    "aenderung_foto_tor.regionen_ash": ("p_regionen", ("aenderung_foto_tor", "bestenliste_tor")),
    "aenderung_foto_tor.masken_vergleich": ("p_masken_vergleich", ("aenderung_foto_tor",)),
    "aenderung_foto_tor.modell_karten": ("p_netz", ("aenderung_foto_tor",)),
    "bestenliste_tor.urteil": ("p_regionen", ("aenderung_foto_tor", "bestenliste_tor")),
    "bestenliste_tor.vorrechnen": ("p_faeden", ("bestenliste_tor",)),
    "bestenliste_tor.zonen_urteil": ("p_zonen", ("bestenliste_tor",)),
    "kette_urteil.regionen_urteil": ("p_kette_regionen", ("kette_urteil",)),
    "kette_urteil.gepaart_regionen_urteil": ("p_kette_gepaart", ("kette_urteil",)),     # 17.12.2026 P0-C: gepaartes Standardurteil (Zonen-Tor)
    "kette_urteil.bauteile_urteil": ("p_kette_bauteile", ("kette_urteil",)),
    "kette_urteil.bestand_urteil": ("p_kette_bestand", ("kette_urteil",)),
    "kette_urteil.urteil": ("p_kette_urteil", ("kette_urteil",)),
    "bauweise_bilanz.bilanz": ("p_bauweise", ("bauweise_bilanz",)),
    "bestand_tor.urteil": ("p_bestand", ("bestand_tor",)),
    "tiefenprobe_flecken.fleck_urteil": ("p_tiefenprobe", ("tiefenprobe_flecken",)),      # 11.12.2026 MM79: Kurzkettenstufe tiefenprobe_kurz
}


def p_kette_gepaart(KU):
    """17.12.2026 P0-C gepaart_regionen_urteil (Zonen-Tor der Bestenliste als Urteil bei gewechseltem Messgeraet): Reihenfolge der Zonen-Listen, Gitterversatz,
    Pfad-Schreibweise des Vorlaufs (./, doppelte /) und GLEICH (STL bitgleich -> Zone leer: rot/besser leer, nur geerbt) -> kein NEU/BESSER."""
    V = "/x/vor/repo/modelle/stl/o_1-87.stl"
    Z = dict(aktiv=True, vorlauf_gepaart=V, rot=[region(1, 1, 5, 50)], geerbt=[region(9, 2, 7, 30, ("main",)), region(-4, 8, 20, 12)],
             besser_vorlauf=[region(3, -3, 2, 15)])
    J = dict(rot=[], unter_schwelle=[], gedeckt=[], zonen_tor=Z); JV = dict(rot=[], unter_schwelle=[], gedeckt=[], neu=V)
    z = lambda U: sorted((x["ampel"], tuple(np.round(x["mitte"], 2))) for x in (U or []))
    U0, _ = KU.gepaart_regionen_urteil(J, JV); out = []
    Zr = {k: (list(reversed(v)) if isinstance(v, list) else v) for k, v in Z.items()}
    out.append(("reihenfolge Zonen-Listen", z(KU.gepaart_regionen_urteil(dict(J, zonen_tor=Zr), JV)[0]) == z(U0), ""))
    d = np.array([0.37, -1.21, 0.55]); sch = lambda L: [dict(r, mitte=list(np.add(r["mitte"], d))) for r in L]
    Zd = {k: (sch(v) if isinstance(v, list) else v) for k, v in Z.items()}
    a_ = lambda U: sorted(x["ampel"] for x in (U or []))
    out.append(("gitter (Ursprung verschoben)", a_(KU.gepaart_regionen_urteil(dict(J, zonen_tor=Zd), JV)[0]) == a_(U0), ""))
    out.append(("unbeteiligt (Pfad-Schreibweise des Vorlaufs)", z(KU.gepaart_regionen_urteil(J, dict(JV, neu="/x//vor/./repo/modelle/stl/o_1-87.stl"))[0]) == z(U0), ""))
    Zg = dict(Z, rot=[], besser_vorlauf=[])                                       # zonen_auswerten bei bitgleichem STL: Zone leer
    Ug, _ = KU.gepaart_regionen_urteil(dict(J, zonen_tor=Zg), JV)
    out.append(("gleich (STL bitgleich: Zone leer)", Ug is not None and not any(x["ampel"] in ("NEU", "BESSER") for x in Ug), str(a_(Ug))))
    return out


def p_tiefenprobe(TF):
    """fleck_urteil (Urteil je Kantenfleck der Tiefenprobe): Reihenfolge der Abschnitte, gleiche Eingabe zweimal, unbelegte Abschnitte dazu = gleiches Urteil;
    arbeitsliste_ordnen: Reihenfolge der Eingabe egal (gleiche Schwere -> stabile Ordnung nur ueber die Schwere/Urteil, nicht ueber den Eingabeplatz) - Nullpaar."""
    rng = random.Random(11); band = dict(abschnitt_m=0.25, kasten_versatz_m=0.12)
    ab = [dict(urteil=("passt", "abweichung", "unsicher")[i % 3], betrag_m=0.05 + 0.04 * i, versatz_tiefe_m=(-1) ** i * 0.03 * i, versatz_quer_m=0.3 - 0.02 * i,
               tiefe_bestimmt=bool(i % 2)) for i in range(9)]
    u0 = TF.fleck_urteil(ab, band); g = list(ab); rng.shuffle(g)
    leer = ab + [dict(urteil="kein Kantenbeleg", betrag_m=5.0, versatz_tiefe_m=5.0, versatz_quer_m=5.0)]
    F_ = [dict(id=i, schwere=round(rng.random(), 3), tiefenprobe=dict(urteil=rng.choice(["passt", "abweichung", "unbestimmt"]))) for i in range(12)]
    F2 = list(F_); rng.shuffle(F2)
    k = lambda L: [b["id"] for b in TF.arbeitsliste_ordnen(L)]
    return [("reihenfolge Abschnitte", TF.fleck_urteil(g, band) == u0, u0.get("urteil")),
            ("gleiche Eingabe zweimal", TF.fleck_urteil(copy.deepcopy(ab), band) == u0, ""),
            ("unbelegter Abschnitt dazu", TF.fleck_urteil(leer, band)["versatz_m"] == u0["versatz_m"] and TF.fleck_urteil(leer, band)["urteil"] == u0["urteil"], ""),
            ("arbeitsliste_ordnen reihenfolge Eingabe", k(F_) == k(F2), f"{k(F_)[:4]}")]


def urteilsfunktionen(pfad):
    """Oeffentliche Funktionen eines Moduls mit Urteils-Namen (AST, ohne Import)."""
    try: baum = ast.parse(open(pfad).read())
    except (OSError, SyntaxError): return []
    return [n.name for n in baum.body if isinstance(n, ast.FunctionDef) and URTEIL_RE.match(n.name)]


def anmeldung(tools=HIER):
    """-> (fehlt [modul.funktion ohne Anmeldung], veraltet [angemeldet, gibt es nicht], module_fehlt [Kurzketten-Werkzeug mit Urteilsfunktionen ohne Umfang])."""
    kk = open(os.path.join(tools, "kurzkette.py")).read()
    kette = sorted({m[:-3] for m in re.findall(r"\b([a-z_0-9]+\.py)\b", kk) if os.path.isfile(os.path.join(tools, m)) and not m.startswith("test_")} | {"kurzkette"})
    module_fehlt = [m for m in kette if m not in UMFANG and m not in MODUL_AUSNAHMEN and urteilsfunktionen(os.path.join(tools, m + ".py"))]
    fehlt, vorhanden = [], set()
    for m in sorted(set(UMFANG) | {m for m in kette if m not in MODUL_AUSNAHMEN or m == "kurzkette"}):
        for fn in urteilsfunktionen(os.path.join(tools, m + ".py")):
            k = f"{m}.{fn}"; vorhanden.add(k)
            if k not in REGISTER and k not in AUSNAHMEN: fehlt.append(k)
    veraltet = []
    for k in list(REGISTER) + list(AUSNAHMEN):
        m, fn = k.split(".", 1)
        p = os.path.join(tools, m + ".py")
        if not os.path.isfile(p) or not re.search(rf"^def {re.escape(fn)}\(", open(p).read(), re.M): veraltet.append(k)
    return fehlt, veraltet, module_fehlt


def gegenprobe():
    """Der Waechter selbst: eine reihenfolgeabhaengige Attrappe (zaehlt nur die ersten 3 Fotos) muss die Pruefung 'reihenfolge Fotos' NICHT bestehen."""
    import aenderung_foto_tor as AT
    class Attr:
        BUENDEL_M = AT.BUENDEL_M; ASH_TEILUNG = getattr(AT, "ASH_TEILUNG", 3)
        @staticmethod
        def regionen(fotos): return AT.regionen(fotos[:3])
    fa = klare_szene(); f0 = fotos_aus_punkten(Attr, fa, np.zeros(3)); fp = list(f0); random.Random(5).shuffle(fp)
    return kanon(Attr.regionen(fp)) != kanon(Attr.regionen(f0))


def main():
    t0 = time.time()
    fehlt, veraltet, module_fehlt = anmeldung()
    pruef(not fehlt, f"ANMELDUNG: jede Urteilsfunktion angemeldet (fehlt: {fehlt})")
    pruef(not veraltet, f"ANMELDUNG: Register aktuell (gibt es nicht mehr: {veraltet})")
    pruef(not module_fehlt, f"ANMELDUNG: jedes Kurzketten-Werkzeug mit Urteilsfunktionen im Umfang oder begruendet ausgenommen (fehlt: {module_fehlt})")
    offen = [k for k, g in list(AUSNAHMEN.items()) + list(MODUL_AUSNAHMEN.items()) if "OFFEN" in g]
    print(f"     offen (bekannt, nicht angemeldet): {offen}")
    erg = {}
    for k, (fn, mods) in REGISTER.items():
        if fn in erg: continue
        try:
            M = [__import__(m) for m in mods]; erg[fn] = globals()[fn](*M)
        except Exception as e:                                                       # Absturz = rot, nie still
            erg[fn] = [("Absturz", False, f"{type(e).__name__}: {e}")]
    gezeigt = set()
    for k, (fn, _) in REGISTER.items():
        if fn in gezeigt: print(f"     {k}: geprueft in {fn} (siehe oben)"); continue
        gezeigt.add(fn)
        for name, ok, det in erg[fn]:
            pruef(ok, f"{k}: {name}" + (f" ({det})" if det else ""))
    pruef(gegenprobe(), "GEGENPROBE: reihenfolgeabhaengige Attrappe faellt in 'reihenfolge Fotos' auf (Waechter nicht blind)")
    import shutil                                                                    # GEGENPROBE Anmeldung: neue Urteilsfunktion ohne Eintrag -> fehlt
    tmp = __import__("pfade").temp_ordner("nullpaar_anmeldung_")
    for m in set(UMFANG) | {"kurzkette"} | set(MODUL_AUSNAHMEN): shutil.copy(os.path.join(HIER, m + ".py"), tmp)
    open(os.path.join(tmp, "kette_urteil.py"), "a").write("\n\ndef schwellen_urteil(a, b):\n    return a < b\n")
    open(os.path.join(tmp, "neues_tor.py"), "w").write("def urteil(a):\n    return a\n")
    open(os.path.join(tmp, "kurzkette.py"), "a").write("\n# ruft tools/neues_tor.py\n")
    f2, _, m2 = anmeldung(tmp)
    pruef("kette_urteil.schwellen_urteil" in f2 and "neues_tor" in m2, f"GEGENPROBE Anmeldung: neue Funktion/neues Werkzeug ohne Eintrag -> rot ({f2}, {m2})")
    dt = time.time() - t0
    pruef(dt < 30, f"Laufzeit {dt:.1f} s < 30 s")
    print(f"test_nullpaar_waechter: {len(F)} Fehler")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
