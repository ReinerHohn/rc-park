#!/usr/bin/env python3
"""bestand_zone_neu.py - EINE eingefrorene Bestand-Zone neu einfrieren (Kasten aus der Erkennung), NUR mit Nutzerfreigabe (26.11.2026).
Anlass: Bestand-Tor schwabentor-1122 Lauf 1122zj: fenster_tuer_f04 / _f04_3 F1 0,81 -> 0,54 ROT, obwohl das Bild Tuer + Gewaende + Vertiefung richtig zeigt -
der beim Anlegen (25.11. 02:27) eingefrorene Kasten (u 0,23..0,80, z 0,32..2,40) misst nur die linke Tuerhaelfte; die Erkennung 1122zj (audit/neben_details.json)
umfasst Tuer + Gewaende (u -0,26..1,20, z 0,29..2,88). Nutzer 26.11.: "Ja, du kannst einfrieren".
Verwandt: tools/bestand_tor.py (Tor; zonen_einfrieren, teile_ausschneiden, messen), tools/teil_fotoform.py (Messung), tools/neben_details.py (Erkennung).
Vorlaeufer: keiner - bisher ging ein Kasten nur durch --anlegen (ALLE Zonen + Werte aus einem neuen STL) zu aendern.

WAS ES TUT (nur die genannten Zonen; alle anderen Zonen bleiben bytegleich - wird nach dem Schreiben geprueft):
  1. Kasten (geo) der Zone := Kasten der Erkennung (neben_details.json des angegebenen Laufs; Name gleich, 'zone=erkennung' oder - ohne Namen - die Erkennung
     derselben Fassade, die den alten Kasten am meisten enthaelt). Fassadenrahmen (o/d/n) des BESTANDS bleibt; weicht der Rahmen der Erkennung ab, wird ihr Kasten
     in den Bestandsrahmen umgerechnet. Fotosatz der Zone bleibt (derselbe Fotosatz wie beim Anlegen).
  2. GUARD: der neue Kasten muss >= --min_enthalten (Standard 0,8) des alten Kastens enthalten (Volumenanteil in u/w/z), sonst Abbruch rc 3 - ein Neueinfrieren darf
     eine Zone erweitern/zurechtruecken, aber nie an eine andere Stelle schieben.
  3. Zone aus dem BESTAND-STL (stl_ablage, sha muss stl_sha sein) neu ausschneiden (alter UND neuer Kasten), beide mit demselben Fotosatz messen (teil_fotoform, GPU):
     alt nachgemessen = Nullkontrolle gegen die gespeicherten Werte (Abweichung wird gemeldet), neu = neue Bestandswerte.
  4. Sicherung bestand.json -> bestand.vor_zone_neu_<zeit>.json daneben; alte Zonen-STLs der Ablage -> <ablage>/zonen_vor_<zeit>/; neue -> <ablage>/zonen/.
  5. 'historie' im Bestand: zeit, werkzeug, freigabe (Nutzerzitat), grund, je Zone geo alt/neu, enthalten, F1 gespeichert/nachgemessen/neu, Sicherung.
SPERRE: /tmp/rcpark_bau_<objekt>.lock (flock, wie bauen_abnehmen.sh) - laeuft gerade ein Bau/Kettenlauf desselben Objekts, Abbruch rc 5.

Aufruf (GPU, venv-seg):
  tools/py tools/bestand_zone_neu.py schwabentor-1122 --zone fenster_tuer_f04,fenster_tuer_f04_3=fenster_tuer_f04 --grund "..." --freigabe "Ja, du kannst einfrieren" \
      --lauf /media/oem/scan/rc-park_tmp/merge_probe34/modelle/schwabentor-1122/objekt.json
  --lauf      objekt.json des Laufs mit der Erkennung (audit/neben_details.json) und den Messkameras (messprotokoll/); Standard modelle/<objekt>/objekt.json
  --trocken   nur Kasten + Guard zeigen, nichts messen/schreiben;  --messung_alt/--messung_neu M.json: teil_fotoform-Berichte statt GPU (Tests)
rc: 0 = neu eingefroren, 2 = Aufruf/Daten fehlen, 3 = Guard (Kasten enthaelt zu wenig vom alten), 4 = Bestand-STL fehlt/falsch, 5 = Bau-Sperre belegt, 1 = Absturz.
"""
import sys, os, json, argparse, shutil, time, fcntl, copy
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(HIER); sys.path.insert(0, HIER)
import bestand_tor as BT


def zonen_hash(B, ohne=()):
    """Gleichheit aller NICHT genannten Zonen (Test + Selbstpruefung nach dem Schreiben)."""
    return {z: json.dumps(e, sort_keys=True) for z, e in (B.get("zonen") or {}).items() if z not in ohne}


def in_rahmen(geo, ziel):
    """Fassaden-Kasten 'geo' in den Rahmen (o/d/n) von 'ziel' umrechnen (Ecken in u/w abbilden, Huelle); z bleibt. -> (u0,u1,w0,w1)."""
    o, d, n = (np.asarray(geo[k], float) for k in ("o", "d", "n")); o2, d2, n2 = (np.asarray(ziel[k], float) for k in ("o", "d", "n"))
    P = np.array([o + u * d + w * n for u in (geo["u0"], geo["u1"]) for w in (geo["w0"], geo["w1"])]) - o2
    U, W = P @ d2, P @ n2
    return float(U.min()), float(U.max()), float(W.min()), float(W.max())


def gleicher_rahmen(a, b, tol=1e-4):
    return all(np.allclose(np.asarray(a[k], float), np.asarray(b[k], float), atol=tol) for k in ("o", "d", "n"))


def kasten_neu(alt, erk):
    """Neuer Kasten im Rahmen des Bestands: Fassade -> Rahmen des alten Kastens, u/w/z der Erkennung; rund -> Erkennung."""
    if alt.get("art") != erk.get("art"): raise ValueError(f"Art verschieden: Bestand {alt.get('art')} / Erkennung {erk.get('art')}")
    g = copy.deepcopy(alt)
    if alt["art"] == "rund":
        g.update(achse=list(map(float, erk["achse"])), r=float(erk["r"]), z0=float(erk["z0"]), z1=float(erk["z1"])); return g
    if alt.get("fassade") != erk.get("fassade"): raise ValueError(f"Fassade verschieden: Bestand {alt.get('fassade')} / Erkennung {erk.get('fassade')}")
    u0, u1, w0, w1 = (erk["u0"], erk["u1"], erk["w0"], erk["w1"]) if gleicher_rahmen(alt, erk) else in_rahmen(erk, alt)
    g.update(u0=round(float(u0), 4), u1=round(float(u1), 4), w0=round(float(w0), 4), w1=round(float(w1), 4), z0=float(erk["z0"]), z1=float(erk["z1"])); return g


def _box(g):
    if g["art"] == "rund":
        import konvergenz as KV
        lo, hi = KV.bauteil_kasten(g, rand=0.0); return np.array(lo, float), np.array(hi, float)
    return np.array([g["u0"], g["w0"], g["z0"]], float), np.array([g["u1"], g["w1"], g["z1"]], float)


def enthalten(alt, neu):
    """Volumenanteil des alten Kastens, der im neuen liegt (Fassade: in u/w/z desselben Rahmens; rund: Achsenbox)."""
    if alt["art"] == "fassade" and neu.get("art") == "fassade" and not gleicher_rahmen(alt, neu):
        u0, u1, w0, w1 = in_rahmen(neu, alt); neu = dict(neu, u0=u0, u1=u1, w0=w0, w1=w1)
    (la, ha), (ln, hn) = _box(alt), _box(neu)
    va = float(np.prod(np.maximum(ha - la, 0)))
    if va <= 0: return 0.0
    return float(np.prod(np.maximum(np.minimum(ha, hn) - np.maximum(la, ln), 0))) / va


def erkennung_waehlen(zone, wunsch, alt, Z):
    """Erkennung zur Zone: 'zone=name' > gleicher Name > Erkennung derselben Fassade/Art mit groesstem Anteil am alten Kasten. -> (name, eintrag) oder (None, None)."""
    if wunsch: return (wunsch, Z[wunsch]) if wunsch in Z else (None, None)
    if zone in Z: return zone, Z[zone]
    kand = [(enthalten(alt, e["geo"]), nm) for nm, e in Z.items() if e["geo"].get("art") == alt.get("art") and e["geo"].get("fassade") == alt.get("fassade")]
    kand = [k for k in kand if k[0] > 0]
    if not kand: return None, None
    nm = max(kand)[1]; return nm, Z[nm]


def bestand_stl(B):
    """Bestand-STL aus der Ablage; muss den gespeicherten stl_sha haben (sonst wuerde man an einem anderen STL neu messen)."""
    ab = B.get("stl_ablage") or ""
    if not os.path.isdir(ab): return None, f"Ablage fehlt: {ab}"
    for f in sorted(os.listdir(ab)):
        p = os.path.join(ab, f)
        if f.endswith(".stl") and os.path.isfile(p): return (p, None) if BT.sha(p) == B.get("stl_sha") else (None, f"{p}: sha {BT.sha(p)} != Bestand {B.get('stl_sha')}")
    return None, f"kein STL in {ab}"


def messen_lauf(lp, td, stl, fotos_z, tmp):
    """teil_fotoform des LAUFS (dessen Repo: teil_fotoform loest das Objekt relativ zum eigenen Repo auf und misst mit dessen Messkameras) als eigener Prozess;
    Bilder in tmp (nie ins audit des Laufs - der ist nur zu lesen). -> {zone: {foto: f1}}. Gleiche Messung wie das Bestand-Tor dieses Laufs."""
    import subprocess
    od = os.path.dirname(os.path.abspath(lp)); root = os.path.dirname(os.path.dirname(od)); tf = os.path.join(root, "tools", "teil_fotoform.py")
    gruppen = {}
    for z, ff in fotos_z.items(): gruppen.setdefault(tuple(ff), []).append(z)
    out = {}
    for i, (ff, zz) in enumerate(gruppen.items()):
        aus = os.path.join(tmp, f"messung_{os.path.basename(td)}_{i}.json")
        cmd = [sys.executable, "-I", tf, os.path.basename(od), "--teile_dir", td, "--nur", ",".join(zz), "--fotos", ",".join(ff), "--stl", stl, "--aus", aus,
               "--bilder_dir", os.path.join(tmp, "bilder")]
        r = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(aus): raise RuntimeError(f"teil_fotoform rc {r.returncode}: {(r.stderr or r.stdout)[-600:]}")
        out.update(BT.zonen_f1(json.load(open(aus)), set(zz)))
    return out


def mittel(v):return round(float(np.mean(list(v.values()))), 4) if v else None


def main(argv=None):
    ap = argparse.ArgumentParser(description="eingefrorene Bestand-Zone(n) neu einfrieren - nur mit Nutzerfreigabe")
    ap.add_argument("objekt", help="Objektname (modelle/<objekt>/bestand/bestand.json)"); ap.add_argument("--zone", required=True, help="Komma-Liste zone[=erkennung]")
    ap.add_argument("--grund", required=True); ap.add_argument("--freigabe", required=True, help="Nutzerzitat der Freigabe (Pflicht)")
    ap.add_argument("--lauf", help="objekt.json des Laufs mit audit/neben_details.json + messprotokoll/ (Standard modelle/<objekt>/objekt.json)")
    ap.add_argument("--bestand", help="Standard modelle/<objekt>/bestand/bestand.json"); ap.add_argument("--daten", help="Datenordner (Fassadenrahmen), Standard /media/oem/scan/rc-park_daten/<objekt>")
    ap.add_argument("--min_enthalten", type=float, default=0.8); ap.add_argument("--trocken", action="store_true")
    ap.add_argument("--messung_alt"); ap.add_argument("--messung_neu"); ap.add_argument("--sperre_dir", default="/tmp")
    a = ap.parse_args(argv)
    if len(a.freigabe.strip()) < 3 or len(a.grund.strip()) < 3: print("ABBRUCH: --freigabe (Nutzerzitat) und --grund sind Pflicht"); return 2
    objekt = a.objekt; bp = a.bestand or os.path.join(R0, "modelle", objekt, "bestand", "bestand.json")
    lp = os.path.abspath(a.lauf or os.path.join(R0, "modelle", objekt, "objekt.json")); od = os.path.dirname(lp)
    daten = a.daten or os.path.join("/media/oem/scan/rc-park_daten", objekt)
    B = BT.bestand_lesen(bp)
    if not B: print(f"ABBRUCH: kein Bestand {bp}"); return 2
    if not os.path.exists(lp): print(f"ABBRUCH: objekt.json des Laufs fehlt: {lp}"); return 2
    ndp = os.path.join(od, "audit", "neben_details.json")
    Z = BT.zonen_einfrieren(od, daten)
    if not Z: print(f"ABBRUCH: keine Erkennung in {ndp}"); return 2
    wahl = []
    for t in [s.strip() for s in a.zone.split(",") if s.strip()]:
        z, _, w = t.partition("="); wahl.append((z.strip(), w.strip() or None))
    plan = {}
    for z, w in wahl:
        alt = ((B.get("zonen") or {}).get(z) or {}).get("geo")
        if not alt: print(f"ABBRUCH: Zone {z} hat im Bestand keinen eingefrorenen Kasten"); return 2
        nm, e = erkennung_waehlen(z, w, alt, Z)
        if not e: print(f"ABBRUCH: keine Erkennung fuer {z} in {ndp}"); return 2
        try: g = kasten_neu(alt, e["geo"])
        except ValueError as ex: print(f"ABBRUCH {z}: {ex}"); return 3
        ant = enthalten(alt, g); plan[z] = dict(erkennung=nm, alt=alt, neu=g, enthalten=round(ant, 4))
        kurz = lambda q: {k: q[k] for k in ("u0", "u1", "z0", "z1", "w0", "w1", "r") if k in q}
        print(f"  {z} <- Erkennung {nm}: alt {kurz(alt)} -> neu {kurz(g)}; enthaelt {ant:.0%} des alten Kastens")
        if ant < a.min_enthalten - 1e-9:
            print(f"ABBRUCH (GUARD): neuer Kasten von {z} enthaelt nur {ant:.0%} des alten (< {a.min_enthalten:.0%}) - Zone wuerde verschoben, nicht neu eingefroren"); return 3
    if a.trocken: print("TROCKEN: nichts gemessen/geschrieben"); return 0
    os.makedirs(a.sperre_dir, exist_ok=True); lk = open(os.path.join(a.sperre_dir, f"rcpark_bau_{objekt}.lock"), "w")
    try: fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: print(f"ABBRUCH: fuer {objekt} laeuft ein Bau/Kettenlauf (Sperre {lk.name})"); return 5
    stl, fehler = bestand_stl(B)
    if not stl: print(f"ABBRUCH: Bestand-STL: {fehler}"); return 4
    zt = time.strftime("%Y-%m-%d_%H%M%S"); tmp = os.path.join(os.environ.get("TMPDIR") or "/tmp", f"bestand_zone_neu_{objekt}_{zt}")
    try: return _neu_einfrieren(a, B, bp, lp, ndp, objekt, plan, stl, tmp, zt)
    finally: shutil.rmtree(tmp, ignore_errors=True)                                  # Zwischenausschnitte/Messungen (Ergebnis steht im Bestand + Ablage)


def _neu_einfrieren(a, B, bp, lp, ndp, objekt, plan, stl, tmp, zt):
    fotos_z = {z: list(B["zonen"][z].get("fotos") or sorted((B["zonen"][z].get("f1") or {}))) for z in plan}   # Fotosatz des Bestands bleibt
    td_alt, td_neu = os.path.join(tmp, "alt"), os.path.join(tmp, "neu")
    obj = json.load(open(lp))
    n_alt = BT.teile_ausschneiden(stl, obj, {z: dict(geo=p["alt"]) for z, p in plan.items()}, td_alt)
    n_neu = BT.teile_ausschneiden(stl, obj, {z: dict(geo=p["neu"]) for z, p in plan.items()}, td_neu)
    print(f"  aus dem BESTAND-STL {stl} ausgeschnitten: alt {n_alt}, neu {n_neu} Zonen")
    if n_neu < len(plan): print(f"ABBRUCH: im neuen Kasten nur {n_neu}/{len(plan)} Zonen mit Dreiecken"); return 4
    if a.messung_alt: M_alt = BT.zonen_f1(json.load(open(a.messung_alt)), set(plan))
    else: M_alt = messen_lauf(lp, td_alt, stl, fotos_z, tmp)
    if a.messung_neu: M_neu = BT.zonen_f1(json.load(open(a.messung_neu)), set(plan))
    else: M_neu = messen_lauf(lp, td_neu, stl, fotos_z, tmp)
    for z in plan:
        if len(M_neu.get(z) or {}) < 3: print(f"ABBRUCH: {z} im neuen Kasten an {len(M_neu.get(z) or {})} Fotos messbar (< 3) - Bestand unveraendert"); return 4
    vorher = zonen_hash(B, ohne=set(plan))
    sich = os.path.join(os.path.dirname(bp), f"bestand.vor_zone_neu_{zt}.json"); shutil.copy2(bp, sich)
    ab = B.get("stl_ablage"); zb = os.path.join(ab, "zonen"); zs = os.path.join(ab, f"zonen_vor_{zt}")
    try:
        os.makedirs(zb, exist_ok=True)
        for z in plan:
            if os.path.exists(os.path.join(zb, z + ".stl")): os.makedirs(zs, exist_ok=True); shutil.copy2(os.path.join(zb, z + ".stl"), os.path.join(zs, z + ".stl"))
            shutil.copy2(os.path.join(td_neu, z + ".stl"), os.path.join(zb, z + ".stl"))
    except OSError as ex: print(f"WARNUNG: Zonen-STLs der Ablage nicht ersetzt: {ex}")
    H = dict(zeit=zt, werkzeug="tools/bestand_zone_neu.py", freigabe=a.freigabe, grund=a.grund, sicherung=sich, bestand_stl=stl, bestand_stl_sha=B.get("stl_sha"),
             erkennung=dict(datei=ndp, sha=BT.sha(ndp) if os.path.exists(ndp) else None), zonen_stl_alt=zs if os.path.isdir(zs) else None, zonen={})
    for z, p in plan.items():
        e = B["zonen"][z]; gesp = e.get("f1") or {}
        H["zonen"][z] = dict(erkennung=p["erkennung"], geo_alt=p["alt"], geo_neu=p["neu"], enthalten=p["enthalten"], fotos=fotos_z[z],
                             f1_gespeichert=gesp, f1_alt_nachgemessen=M_alt.get(z) or {}, f1_neu=M_neu[z],
                             mittel=dict(gespeichert=mittel(gesp), alt_nachgemessen=mittel(M_alt.get(z) or {}), neu=mittel(M_neu[z])))
        e.update(geo=p["neu"], f1=M_neu[z], seit=zt, neu_eingefroren=dict(zeit=zt, freigabe=a.freigabe))
    B["historie"] = (B.get("historie") or []) + [H]
    json.dump(B, open(bp, "w"), indent=1, ensure_ascii=False)
    nachher = zonen_hash(BT.bestand_lesen(bp), ohne=set(plan))
    if nachher != vorher:
        shutil.copy2(sich, bp); print("ABBRUCH: andere Zonen haetten sich geaendert - Sicherung zurueckgespielt"); return 1
    for z, h in H["zonen"].items():
        m = h["mittel"]; print(f"  {z}: F1 gespeichert {m['gespeichert']} | alter Kasten nachgemessen {m['alt_nachgemessen']} | NEUER Kasten {m['neu']} ({len(h['f1_neu'])} Fotos)")
    print(f"BESTAND neu eingefroren: {', '.join(plan)} -> {bp} (Sicherung {sich}; andere {len(vorher)} Zonen unveraendert)")
    return 0


if __name__ == "__main__":
    try: sys.exit(main())
    except SystemExit: raise
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
