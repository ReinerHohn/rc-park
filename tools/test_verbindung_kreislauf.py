#!/usr/bin/env python3
"""test_verbindung_kreislauf.py - KREISLAUF 'fehlende Verbindung zweier Koerper' (08.12.2026, Zweig verbindung-stufe-1208, MM35).

Klasse: zwei Koerper im Modell, die VERBINDUNG (Anschlussdach, Kehle, First zur Wand) fehlt. Kein Bauteil -> kein Bauteil-Tor (MM35); nur der
Abweichungsfinder sieht es (fehlt_kante, teil_nachbar-Fix 91a6a8792). Bisher war jede Haelfte einzeln geprueft (test_abweichung_anbaudach: Finder
meldet; test_luecken_aus_kanten: Stufe baut aus Kantenpunkten) - NIE der Kreislauf Finder-Fleck -> Kettenstufe -> Teil -> Finder-Fleck WEG.
Synthetik (Szene test_abweichung_anbaudach.anbau, Wahrheit mit Anschlussdach, CPU):
  V1 Finder auf dem Modell ohne Verbindung -> Fleck(e) zwischen Kegel und Wand (S > 0,5).
  V2 Befund-Register: ort aus dem Fleck (finder_recall.ort_aus_fleck) -> luecken_aus_kanten.befunde_aus_register liefert ihn als Eingang.
  V3 Stufe NUR aus Register-Ort + Finder-Flecken (keine Kantenstufe): Kandidat 'befund' mit befund_id zuerst, Kiste waechst mit den Kanten (Fleck-Kiste
     schnitt die Traufe ab = ROTE PROBE), Teil gebaut, Freiraum-UND-Tor
     (sehstrahl_freiraum) gemessen und nicht schein, wasserdichter Koerper.
  V4 Finder auf Modell + gebautem Teil (Huelle wie bauteile.luecken_aus_json): KEIN Fleck S > 0,5 mehr im Kasten, Kasten-Summe faellt.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_verbindung_kreislauf.py
"""
import sys, os, json, math, shutil
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import test_abweichungsfinder as TA
import test_abweichung_anbaudach as TD
import test_luecken_aus_kanten as TL
import luecken_aus_kanten as LK
import finder_recall as FR
LK.BAUEN = True                      # Test prueft den Bauweg; Kette Standard aus (RCPARK_LUECKEN_BAUEN)

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)

ARTEN = ("fehlt_kante", "versetzt", "fehlt_umriss", "umriss_innen", "fehlt_bogen")


def im_kasten(b):
    x, y, z = b["mitte"]; return abs(x - TD.ACHSE[0]) <= 2.2 and TD.WAND_Y - 0.5 <= y <= TD.ACHSE[1] + 0.5 and 10.0 <= z <= 13.0


def je_teil(B):
    s = {}
    for b in B:
        if b["art"] in ARTEN and im_kasten(b): s[b.get("teil_von") or b["id"]] = s.get(b.get("teil_von") or b["id"], 0.0) + b["schwere"]
    return s


def main():
    tmp = __import__("pfade").temp_ordner(prefix="verb_kreis_")
    try:
        od = os.path.join(tmp, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(od, "audit", "himmel_cache"))
        fd = os.path.join(tmp, "daten", "t", "fotos"); os.makedirs(fd); os.makedirs(os.path.join(tmp, "modelle", "stl"))
        obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
                   seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
        op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w")); json.dump([], open(os.path.join(od, "elemente.json"), "w"))
        wahr, modell = TD.anbau(True), TD.anbau(False)
        # V0 Fotoauftrag-Standpunkt: Kistenmitte AUF der Wand, vorhandene Blicke alle von vorn (+y) -> der 'fernste' Blick zeigt von hinten durch die
        # Wand; der Standpunkt darf nie im Koerper/hinter der Wand liegen (Treppendach-Probelauf 08.12.: Standpunkt x -2,2 y 9,8 lag IM Turm)
        import verbindung_kanten as VK, re
        ka = np.array([[-1.0, TD.WAND_Y - 0.95, 10.5], [1.0, TD.WAND_Y + 1.05, 12.5]])
        Vv = [dict(blick=np.array([math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0])) for a in (60, 90, 120)]
        fa = VK.fotoauftrag(modell, ka, Vv, [])
        m_ = re.search(r"Standpunkt etwa x (\S+) y (\S+) Hoehe z (\S+) m", fa); C0 = np.array([float(v) for v in m_.groups()]) if m_ else None
        pruef(C0 is not None and not bool(modell.contains(C0[None])[0]) and C0[1] > TD.WAND_Y,
              f"V0 Fotoauftrag-Standpunkt ausserhalb des Modells vor der Wand: {C0} | {fa[:160]}")
        kams = TL.kameras(wahr)                                              # dieselben Fotos fuer Finder und Stufe
        for c in kams:
            json.dump({"kamera": c["k"]}, open(os.path.join(od, "messprotokoll", f"K-{c['nr']}.json"), "w"))
            im, sky = TA.foto(wahr, c["k"]); cv2.imwrite(os.path.join(fd, f"{c['nr']}.png"), im)
            cv2.imwrite(os.path.join(od, "audit", "himmel_cache", f"umriss_{c['nr']}.png"), sky.astype(np.uint8) * 255)

        def finder(m, name):
            p = os.path.join(tmp, "modelle", "stl", name + ".stl"); m.export(p)
            rc = AF.main([op, "--stl", p, "--root", tmp, "--aus", os.path.join(tmp, "aus"), "--name", name, "--kameras", "0", "--breite", "800", "--ohne_seg", "--bilder", "0"])
            aj = os.path.join(tmp, "aus", name, "abweichungen.json"); return rc, json.load(open(aj))["befunde"], aj

        # V1 Finder ohne Verbindung
        rc, B0, aj0 = finder(modell, "ohne")
        s0 = je_teil(B0); tr = sorted([b for b in B0 if b["art"] in ARTEN and im_kasten(b)], key=lambda b: -b["schwere"])
        pruef(rc == 0 and any(v > 0.5 for v in s0.values()), f"V1 Finder meldet die fehlende Verbindung: Summe je Teil {[round(v, 2) for v in s0.values()]}, "
              f"Flecken {[(b['id'], b['art'], [round(v, 2) for v in b['mitte']], round(b['schwere'], 2)) for b in tr][:4]}")
        if not tr: print(f"{len(F)} FEHLER"); return 1
        # V2 Register-Ort aus dem staerksten Fleck
        ort = FR.ort_aus_fleck("VB-TEST", aj0, tr[0]["id"]); rp = os.path.join(tmp, "befunde_status.json")
        json.dump(dict(frist_h=24, befunde=[dict(id="VB-TEST", objekt="t", status="offen", text="Verbindung Kegel-Wand fehlt", ort=ort),
                                            dict(id="VB-ZU", objekt="t", status="gebaut", text="erledigt", ort=ort),
                                            dict(id="VB-FREMD", objekt="anderes", status="offen", text="anderes Objekt", ort=ort)]), open(rp, "w"))
        reg, fe = LK.befunde_aus_register("t", rp)
        pruef(not fe and [e["befund_id"] for e in reg] == ["VB-TEST"] and np.allclose(reg[0]["mitte"], tr[0]["mitte"], atol=1e-3),
              f"V2 Register-Eingang nur offene Befunde des Objekts mit ort: {[(e['befund_id'], e['mitte']) for e in reg]} Fehler {fe}")
        # V3 Stufe nur aus Register + Finder-Flecken (keine Kantenstufe)
        R = LK.stufe(modell, kams, None, befunde=reg + B0, max_kisten=1, log=print)
        K = R["kandidaten"]; g = R["gebaut"]
        pruef(bool(K) and K[0]["eingang"] == "befund" and K[0].get("befund_id") == "VB-TEST",
              f"V3a erster Kandidat = Register-Befund: {[(k['name'], k['eingang'], k.get('befund_id'), k['entscheidung']) for k in K]}")
        pruef(len(g) >= 1 and g[0].get("befund_id") == "VB-TEST", f"V3b Teil gebaut fuer den Befund: {[(x['name'], x.get('befund_id'), x['klasse'], x['volumen_m3']) for x in g]} | "
              f"{(K[0].get('grund') or '')[:300] if K else ''}")
        fr = (K[0].get("freiraum") or {}) if K else {}
        pruef(fr.get("ergebnis") in ("ok", "ungesehen") and (g[0].get("freiraum") if g else None) == fr.get("ergebnis"),
              f"V3c Freiraum-UND-Tor gemessen, nicht schein (ungesehen = Verbindung an der Wand, nur Vermerk):{fr.get('ergebnis')} durchsicht {fr.get('durchsicht')} Zeugen {fr.get('zeugen')} Strahlen {fr.get('strahlen')}")
        kg = (g[0].get("koerper") or {}) if g else {}
        pruef(bool(kg.get("wasserdicht")) and kg.get("mindestmass_ok"), f"V3d wasserdichter druckbarer Koerper: {kg}")
        if not g: print(f"{len(F)} FEHLER"); return 1
        # V4 Finder mit dem Teil: Fleck verschwindet
        teil = trimesh.convex.convex_hull(np.array(g[0]["punkte"], float)); neu = trimesh.util.concatenate([modell, teil])
        rc, B1, _ = finder(neu, "mit")
        s1 = je_teil(B1); summe0, summe1 = sum(s0.values()), sum(s1.values())
        pruef(rc == 0 and not any(v > 0.5 for v in s1.values()) and summe1 < summe0,
              f"V4 Finder-Fleck verschwindet: Kasten-Summe {summe0:.2f} -> {summe1:.2f}, je Teil {[round(v, 2) for v in s1.values()]}, "
              f"Rest {[(b['art'], [round(v, 2) for v in b['mitte']], round(b['schwere'], 2)) for b in B1 if b['art'] in ARTEN and im_kasten(b)][:4]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
