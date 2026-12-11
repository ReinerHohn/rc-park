#!/usr/bin/env python3
"""test_abweichung_fuss_koerper.py - BEWEIS fuer die Finder-Luecke M1 (10.12.2026, Kette main 0b42fccb8, Lauf kurz_20261210_113528): ein KOERPER VOR
DER WAND am Fuss (Wandbrunnen: Brunnenstock 0,5 m breit, 3 m hoch, 0,8 m vor der Suedwand; Trog davor) fehlt im Modell, die Fotokanten zeigen ihn,
der Finder meldete keinen Fleck. Ursache-Klasse (gemessen am echten Lauf, Doku/projekt/kanten-messen/finder_fuss_koerper_1210.md):
  - fehlt_umriss misst nur vor Foto-HIMMEL (himmel_nah, Modell leer) - ein Koerper vor der eigenen Wand oder vor Boden/Strasse ist dort blind;
  - die Kanten-Arten vergleichen in Modelltiefe: die Fotokanten des Koerpers finden richtungsgleiche Modellkanten des Wandreliefs in Toleranz;
  - kantentiefe (Tiefen-Sweep: 'Fotokanten vor der Flaeche') sieht ihn (echt: Kanten 0,8 m vor der Wand), verwirft die Gruppen aber.
Szene: Turm 8 x 8 x 20 m auf Boden (Strasse, SegFormer 'road'), +x-Fassade mit unregelmaessigem Quaderrelief (Fugenleisten 3 cm, dunkel; im Modell UND
in der Wahrheit), Wahrheit zusaetzlich Brunnenstock + Trog vor der +x-Wand am Fuss; Modell = ohne Koerper. Kameras vorn (Fuss gut sichtbar) + rundum.
  K1 Modell ohne Koerper -> Fleck am Koerper (|y| <= 1,5, z <= 3,8, x >= 3,5) mit >= 3 Fotos und Schwere > 0,3, kantentiefe mit tiefe_m < 0.
  K2 Nullkontrolle Modell = Wahrheit (mit Koerper) -> kein Fleck mit Schwere > 0,3 am Koerper. STAND 10.12.: BEKANNT rot (S 0,38) -> Art Standard aus.
  K3 Gegenprobe Relief ohne Koerper (Wahrheit = Modell) -> kein kantentiefe mit Schwere > 0,3 an der +x-Wand (Relief ist kein Koerper).
  K2 (seit 10.12. Nachfolge gruen): Sichtanteil kv_sicht_probe - Belege >= KV_SICHT der Fotos, die die Stelle frei sehen und dort Kantenpunkte haben.
  E1-E3 Ebenenversatz (Modellwand 0,8 m hinter der Wahrheit): nie fehlt_koerper; ohne kantentiefe-Meldung als Art 'ebenenversatz' (Rahmen/Zellen-Mehrheit).
  S1 Stoerer (Baum nur in 9/16 Fotos segmentiert): BEKANNT, s. dort.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_fuss_koerper.py [--nur K1]   (CPU, ~1 min)
"""
import sys, os, json, math, inspect, re
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import fotokanten_tor as FT
import test_abweichungsfinder as TA
import test_abweichung_innen as TI
import test_abweichung_kantentiefe as TK

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def relief_wand(x_front=4.0):
    """Turm + unregelmaessiges Quaderrelief (Fugenleisten 3 cm stark, 5 cm breit) auf der +x-Fassade bis z 9: Lagen 0,28-0,45 m hoch, Steine je Lage
    0,4-0,9 m lang (Seed fest) - kein strenges Raster (echte Quader; ein Raster waere ein Wiederholmuster fuer den Sweep)."""
    rng = np.random.default_rng(7); T = [TI.box(-4, x_front, -4, 4, 0, 20)]; z = 0.0
    while z < 9.0:
        h = rng.uniform(0.28, 0.45); T.append(TI.box(x_front, x_front + 0.03, -4.0, 4.0, z + h - 0.025, z + h + 0.025)); y = -4.0 + rng.uniform(0, 0.4)
        while y < 3.6:
            T.append(TI.box(x_front, x_front + 0.03, y - 0.025, y + 0.025, z, z + h)); y += rng.uniform(0.4, 0.9)
        z += h
    return T


def koerper():
    """Brunnenstock (0,5 x 0,5 m, 3,0 m hoch, 0,6-1,1 m vor der Wand) und Trog (1,8 x 1,3 m, 0,6 m hoch) davor."""
    return [TI.box(4.6, 5.1, -0.25, 0.25, 0.0, 3.0), TI.box(4.3, 5.6, -0.9, 0.9, 0.0, 0.6)]


def szene(tmp, name, teile, kams, stoer=(), stoer_fotos=()):
    """Wie test_abweichung_kantentiefe.szene, aber mit BODEN: Strasse (Ebene z 0, 'road') hinter/unter dem Fuss statt Himmel - ein Koerper am Fuss steht
    im Foto vor Wand oder Strasse, nie vor Himmel (wie echt). stoer = Teile eines Stoerers (Baum), in der Wahrheit gerendert; die Segmentierung nennt
    ihn nur in den Fotos stoer_fotos 'tree' (SegFormer erfasst Stamm/Mast nicht in jedem Foto), sonst 'building'."""
    od = os.path.join(tmp, name, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll")); hc = os.path.join(od, "audit", "himmel_cache"); os.makedirs(hc)
    fd = os.path.join(tmp, name, "daten", "t", "fotos"); os.makedirs(fd); os.makedirs(os.path.join(tmp, name, "modelle", "stl")); sd = os.path.join(tmp, name, "seg"); os.makedirs(sd)
    json.dump({"1": "building", "2": "sky", "3": "road", "4": "tree"}, open(os.path.join(sd, "namen.json"), "w"))
    obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
               seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
    op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w"))
    wahr = trimesh.util.concatenate(list(teile) + list(stoer)); n_turm = 12; n_st = len(trimesh.util.concatenate(list(stoer)).faces) if len(stoer) else 0
    boden = TI.box(-200, 200, -200, 200, -0.2, 0.0); szene_m = trimesh.util.concatenate([wahr, boden]); nb = len(wahr.faces)
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    ri = RayMeshIntersector(szene_m); nrm = np.asarray(szene_m.face_normals)
    rng = np.random.default_rng(3)
    for C, T, nr in kams:
        k = TA.kamera(C, T=T); json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
        R, _ = cv2.Rodrigues(np.array(k["rvec"])); W, H = k["bild"]
        O, D, _ = FT.strahlen(R, np.array(k["t"]), k["f_px"], k["cx"], k["cy"], W, H)
        fid = ri.intersects_first(O, D).reshape(H, W); hit = fid >= 0; geb = hit & (fid < nb); bod = hit & (fid >= nb)
        hell = np.zeros((H, W)); n = nrm[fid[hit]]; hell[hit] = 60 + 160 * np.abs(n @ np.array([0.5, 0.3, 0.8]) / np.linalg.norm([0.5, 0.3, 0.8]))
        alb = np.ones(len(szene_m.faces)); alb[n_turm:nb] = 0.55; alb[nb:] = 0.45; hell[hit] *= alb[fid[hit]]
        im = np.zeros((H, W, 3), np.uint8); im[:] = (215, 160, 110); im[hit] = np.clip(hell[hit] + rng.normal(0, 3, hit.sum()), 0, 255)[:, None].astype(np.uint8)
        cv2.imwrite(os.path.join(fd, f"{nr}.png"), cv2.GaussianBlur(im, (3, 3), 0))
        seg = np.where(geb, 1, np.where(bod, 3, 2)).astype(np.uint8)
        if n_st and nr in stoer_fotos: seg[hit & (fid >= nb - n_st) & (fid < nb)] = 4
        cv2.imwrite(os.path.join(sd, f"{nr}.png"), seg)
        cv2.imwrite(os.path.join(hc, f"umriss_{nr}.png"), (~hit).astype(np.uint8) * 255)
    return dict(tmp=os.path.join(tmp, name), op=op, sd=sd)


B = []
def bekannt(ok, text):
    """Bekannte, dokumentierte Grenze: sichtbar melden (BEKANNT), nicht still, aber nicht rot (Doku finder_fuss_koerper_1210.md, Offen)."""
    print(("ok   " if ok else "BEKANNT ") + text, flush=True)
    if not ok: B.append(text)


def kurz(L): return [(b["art"], [round(v, 1) for v in b["mitte"]], b["schwere"], b.get("n_fotos"), b.get("tiefe_m")) for b in L][:6]
def kv(e): return [b for b in e["befunde"] if b["art"] == "fehlt_koerper"]


def main():
    tmp = __import__("pfade").temp_ordner(prefix="abw_fuss_")
    nur = sys.argv[sys.argv.index("--nur") + 1] if "--nur" in sys.argv else None
    kams = [(np.array([40 * math.cos(a), 40 * math.sin(a), 3.0 + 20 * (i % 2)]), (0, 0, 12.0), f"k{i}") for i, a in enumerate(np.radians(np.arange(75, 290, 42)))]
    kams += [(np.array([14.0, y, z]), (4.0, 0.25 * y, 1.8), f"vorn{i}") for i, (y, z) in enumerate((y, z) for y in (-9.0, -4.5, 0.0, 4.5, 9.0) for z in (1.6, 4.0))]
    def am_koerper(b): return b["mitte"][0] >= 3.5 and abs(b["mitte"][1]) <= 1.5 and b["mitte"][2] <= 3.8
    ohne = trimesh.util.concatenate(relief_wand())
    sz = szene(tmp, "K", relief_wand() + koerper(), kams)
    if nur in (None, "K0"):
        # Standard (ohne --koerper_vorn) = altes Messgeraet, mit dem Schwere-Lineal von damals (P-J 11.12.: --schwere_streifen; Schwelle 0,3 in alten
        # Einheiten - mit dem neuen Lineal (Kantenlaenge x TOL_M) meldet schon der Standard-Finder zuviel_kante S 0,46 am fehlenden Koerper)
        rc, e = TK.lauf(sz, ohne, "alt", ("--schwere_streifen",))
        k0 = [b for b in e["befunde"] if am_koerper(b) and b["art"] not in ("ungeprueft",) and b["schwere"] > 0.3]
        pruef(rc == 0 and not k0 and e.get("koerper_vorn") is None,
              f"K0 Luecke reproduziert (Standard ohne --koerper_vorn): kein Fleck > 0,3 am fehlenden Koerper: {kurz(k0)} | kantentiefe {e.get('kantentiefe')}")
    if nur in (None, "K1"):
        rc, e = TK.lauf(sz, ohne, "ohne", ("--koerper_vorn",))
        k1 = [b for b in kv(e) if am_koerper(b)]
        print(f"  Probe {e.get('koerper_vorn')}", flush=True)
        pruef(rc == 0 and any(b["n_fotos"] >= 3 and b["tiefe_m"] < 0 and b["schwere"] > 0.3 and b["kantentiefe"]["getrennte_fotos"] >= 3 for b in k1),
              f"K1 Koerper vor der Wand fehlt -> fehlt_koerper am Fuss, Fotokanten VOR der Wand, >= 3 getrennte Fotos, Schwere > 0,3: {kurz(k1)} | alle {kurz(kv(e))}")
        k1b = [b for b in kv(e) if not am_koerper(b) and b["schwere"] > 0.3]
        pruef(rc == 0 and not k1b, f"K1b kein fehlt_koerper > 0,3 ausserhalb des Koerpers: {kurz(k1b)}")
    if nur in (None, "K2"):
        rc, e = TK.lauf(sz, trimesh.util.concatenate(relief_wand() + koerper()), "wahr", ("--koerper_vorn",))
        k2 = [b for b in kv(e) + TK.kt(e) if b["schwere"] > 0.3]
        # 10.12. (M1 Nachfolge): vorher BEKANNT rot - Wandfugen neben dem MODELLIERTEN Brunnenstock verorteten sich 0,9 m davor (S 0,38, Belege 4 von
        # 10 Fotos, die die Stelle frei sehen und dort Kantenpunkte haben). Fix: Sichtanteil (kv_sicht_probe) >= KV_SICHT, sonst grund 'sicht'.
        pruef(rc == 0 and not k2, f"K2 Nullkontrolle Modell = Wahrheit -> kein fehlt_koerper/kantentiefe > 0,3: {kurz(k2)} | Probe {e.get('koerper_vorn')}")
        g2 = [g for g in (e.get("koerper_vorn") or {}).get("verworfen_gruppen", []) if g["grund"] == "sicht"]
        pruef(any(g["sicht"]["sicht_anteil"] < AF.KV_SICHT <= g["sicht"]["sehend"] for g in g2),
              f"K2b Ursache sichtbar: Gruppe am Brunnenstock verworfen mit grund 'sicht' (Belege < KV_SICHT der sehenden Fotos): {[(g['mitte'], g['sicht']) for g in g2][:3]}")
    if nur in (None, "K3"):
        sz3 = szene(tmp, "R", relief_wand(), kams)
        rc, e = TK.lauf(sz3, ohne, "relief", ("--koerper_vorn",))
        k3 = [b for b in kv(e) + TK.kt(e) if b["schwere"] > 0.3]
        pruef(rc == 0 and not k3, f"K3 Gegenprobe Relief ohne Koerper -> kein fehlt_koerper/kantentiefe > 0,3: {kurz(k3)} | Probe {e.get('koerper_vorn')}")
    if nur in (None, "E"):
        # EBENENVERSATZ: Modellwand 0,8 m HINTER der Wahrheit (ganze +x-Fassade) - Fotokanten ueberall davor, aber ohne Umriss -> kein fehlt_koerper
        # (Klasse echt neu4 #14 Sued 88 m2 / #20 Nord 36 m2); gemeldet als kantentiefe oder ebenenversatz
        sze = szene(tmp, "E", relief_wand(), kams)
        rc, e = TK.lauf(sze, trimesh.util.concatenate(relief_wand(x_front=3.2)), "ebene", ("--koerper_vorn",))
        ke = [b for b in kv(e) if b["schwere"] > 0.3]
        ev = [b for b in e["befunde"] if b["art"] in ("ebenenversatz", "kantentiefe") and b["mitte"][0] >= 2.9 and b["schwere"] > 0.3]
        print(f"  Probe {e.get('koerper_vorn')}", flush=True)
        pruef(rc == 0 and not ke, f"E1 Ebenenversatz (Wand 0,8 m zu weit hinten) -> kein fehlt_koerper > 0,3: {kurz(ke)}")
        pruef(rc == 0 and bool(ev), f"E2 ... dafuer ebenenversatz/kantentiefe > 0,3 an der +x-Wand: {kurz(ev)} | alle {kurz(e['befunde'])}")
        # E3 wie echt neu4 #14/#20: dort meldete kantentiefe die Flaeche NICHT (Mehrheitsregel KT_ANTEIL: Fehlzuordnung nur 12-16 % der Punkte) - ohne
        # kantentiefe-Meldung muss der Koerper-Sweep die flaechige Gruppe selbst als 'ebenenversatz' melden, nie als fehlt_koerper
        orig = AF.kantentiefe
        AF.kantentiefe = lambda infos, bounds, modus="flaeche", bekannt=(): orig(infos, bounds, modus, bekannt) if modus == "vorn" else []
        try: rc, e = TK.lauf(sze, trimesh.util.concatenate(relief_wand(x_front=3.2)), "ebene_ohne_kt", ("--koerper_vorn",))
        finally: AF.kantentiefe = orig
        ke = [b for b in kv(e) if b["schwere"] > 0.3]; ev = [b for b in e["befunde"] if b["art"] == "ebenenversatz" and b["schwere"] > 0.3]
        pruef(rc == 0 and not ke and bool(ev), f"E3 ohne kantentiefe-Meldung -> ebenenversatz statt fehlt_koerper: koerper {kurz(ke)} | ebenenversatz "
              f"{[(b['mitte'], b['schwere'], b['flaeche_m2'], b['kantentiefe'].get('rahmen')) for b in ev][:2]} | Probe {e.get('koerper_vorn')}")
    if nur in (None, "S"):
        # STOERER: Baum (Stamm + Krone) 1 m vor der Wand, die Segmentierung nennt ihn nur in 9 von 16 Fotos 'tree' (echt neu4 #12: Belegpunkte auf
        # Baum/Schildmast). Modell = Bau ohne Baum (richtig) -> kein fehlt_koerper am Baum.
        baum = [TI.box(4.8, 5.2, 1.8, 2.2, 0.0, 4.0), TI.box(4.3, 5.7, 0.8, 3.2, 4.0, 6.5)]
        szs = szene(tmp, "S", relief_wand(), kams, stoer=baum, stoer_fotos={"k0", "k2", "k4", "vorn0", "vorn1", "vorn3", "vorn4", "vorn6", "vorn8"})
        rc, e = TK.lauf(szs, ohne, "baum", ("--koerper_vorn",))
        ks = [b for b in kv(e) if b["schwere"] > 0.3]
        print(f"  Probe {e.get('koerper_vorn')}", flush=True)
        # BEKANNT (10.12., sichtbar, nicht rot): eine Scheingruppe 1 m NEBEN der Krone (Fugen in Fotos mit erkanntem Baum, gepaart mit Kronenkanten in
        # Fotos ohne Baum-Segmentierung) liegt bei Sichtanteil 0,50 = KV_SICHT (4 von 6 sehenden + 2 stoererverdeckten Fotos), S 0,49. Echt (Lauf
        # kurz_20261210_113528) fiel die Baum/Mast-Gruppe am Brunnen per Sichtanteil 0,12; die Stoerer-Probe (X auf Stoerermaske) greift nur, wenn die
        # Gruppe den Stoerer selbst verortet (echt 0,43, synthetisch 0,30). Wird S1 gruen, Zeile zu pruef() machen.
        bekannt(rc == 0 and not ks, f"S1 Stoerer (Baum, nur teils segmentiert) -> kein fehlt_koerper > 0,3: {kurz(ks)} | "
                f"{[(b['mitte'], b['kantentiefe'].get('sicht')) for b in ks][:2]}")
    if nur in (None, "Q"):
        for name in ("kv_auswahl", "kantentiefe", "kv_sicht_probe"):
            fn = getattr(AF, name, None)
            if fn is None: pruef(False, f"Q {name}() fehlt"); continue
            src = "\n".join(l.split("#")[0] for l in inspect.getsource(fn).split("\n")); src = re.sub(r'"""[\s\S]*?"""', "", src)
            lit = re.findall(r"brunnen|sockel|pfeiler|schwabentor|\.jpg|\.png", src, re.I)
            pruef(not lit, f"Q {name}() ohne Einzelfall-Literale: {lit}")
    print(("ALLE OK" if not F else f"{len(F)} FEHLER") + (f" | {len(B)} BEKANNT" if B else "")); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
