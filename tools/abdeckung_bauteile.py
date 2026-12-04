#!/usr/bin/env python3
"""abdeckung_bauteile.py - ABDECKUNGS-TOR: ist JEDES gebaute Bauteil am Foto gemessen? (29.11.2026)

Anlass (Nutzer 29.11. 18:27, Bildschirmfoto 1129a: Treppentuermchen mit glattem Kegel und kleiner Spitze; "ob du das automatisch siehst und automatisch
korrigieren kannst"): das Kegeldach des Rundkoerpers rund0 (z 12,0..14,1) lag in KEINER Messzone - die Koerperzone des Endmodell-Tors war der Wolkenkasten
(z 1..10,94), das Element 'Kegeldach ... Traufe z 12.00 ... Spitze z 14.10' hat keinen Bereich 'z A..B' und fiel durch. Foto-F1 sah das Teil nie, also meldete
kein Tor etwas. Klasse: Bauteil gebaut, aber nicht gemessen = stilles Gruen.

BAUTEILE AUS DER GEOMETRIE (nie Handliste):
  koerper_auto.json  jeder angenommene Haufen -> Teile der GEBAUTEN Form (koerper_teile): Rundkoerper = Schaft (Profil bis zur Traufe) + Dach/Haube (Block 'dach':
                     Traufe .. hoechster Punkt von Profil/Spitze/Aufsatz); sonst der Koerperkasten.
  elemente.json      jedes Element mit Hoehenbereich (endmodell_tor.element_bereich, sonst alle 'z <Zahl>' im Text: min..max). Lage: Fassade fNN -> Wandkasten,
                     'x X y Y' / Koerper-Id -> Rundkoerper an dieser Achse, sonst waagrechte Scheibe ueber den Grundriss. Nicht gebaute/verworfene Elemente zaehlen nicht.
ZONEN: endmodell_tor.zonen_ableiten (+ eingefrorene Bestand-Zonen) bzw. --zonen <zonen.json> (dreiervergleich). MESSUNG: audit/endmodell_tor.json bzw. --dv ergebnis.json --modell M.
URTEIL je Bauteil:
  ROT  'nicht gemessen'  keine Zone deckt es (Hoehenueberlapp >= UEBERLAPP_MIN des Bauteils, Mitte im Zonen-Grundriss, Bauteil >= ANTEIL_MIN des Zonenvolumens -
                          sonst ertrinkt es in einer grossen Zone) oder die deckende Zone hat < MIN_FOTOS gewertete Fotos.
  GELB 'naechste Teilbau-Runde'  Zonen-F1 < Median - K_GELB x 1,4826 x MAD der F1 aller gemessenen Zonen desselben Modells (Schwelle aus den Daten).
  GRUEN sonst.
  GROESSE (29.11.2026, Feld je Bauteil, kein eigenes Tor): Richtung der Abweichung aus DERSELBEN Rueckprojektion (teil_fotoform Feld 'groesse', tools/kante_signiert.py):
          'zu klein' / 'zu gross' = Median des vorzeichenbehafteten Kantenabstands ueber die guten Fotos jenseits der Schwelle + Mehrheit -> Liste 'groesse', naechste_teilbau.
Ausgabe audit/abdeckung_bauteile.json: bauteile[], rot[], gelb[], naechste_teilbau[], schwelle_gelb. Modus melden (rc 0, Zeilen 'ABDECKUNG ROT/GELB') | streng (rc 5 bei rot).
Verwandt: tools/endmodell_tor.py (Zonen + Messung am fertigen Modell), tools/bestand_tor.py, tools/versuche/dreiervergleich_1128/dreiervergleich.py (--zonen_modell),
tools/abdeckung_meldung.py (anderes Thema: Fotoabdeckung der Waende durch Zusatzfotos).
Aufruf: abdeckung_bauteile.py <objekt.json> [--daten D] [--zonen zonen.json] [--mess endmodell_tor.json | --dv ergebnis.json --modell M] [--bbox x0,y0,x1,y1,ztop]
        [--aus A] [--modus melden|streng]    rc 0 gruen/melden, 5 rot (streng), 3 nichts zu pruefen.
"""
import sys, os, re, json, argparse, math, time
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

UEBERLAPP_MIN = 0.5   # Zone deckt ein Bauteil, wenn sie >= 50 % seiner Hoehe umfasst (Mehrheit des Teils im Bildbereich)
ANTEIL_MIN = 0.2      # ... und >= 20 % des Zonenvolumens ausmacht (Hoehen- x Grundrissanteil): Tuermchenhaube in der Grundriss-Scheibe z 10..22,5 = 1,7 % -> ertrinkt;
                      # eigene Zone 57 %; Elemente in ihrer eigenen Zone ~100 %
MIN_FOTOS = 3         # gewertete Fotos je Zone (Formfamilie aus >= 3 Fotos, CLAUDE.md; wie endmodell_tor/dreiervergleich min_fotos)
K_GELB = 2.0          # gelb: F1 unter Median - 2 x robuste Streuung (1,4826 x MAD) der Zonen-F1 desselben Modells (~2 Sigma, Schwelle aus den Daten)
RAND_R = 0.3          # Zone eines Koerperteils: Radius + 0,3 m (Traufbrett/Kranz, Kamerafehler ~1-2 dm), Hoehe -0,2 / +0,4 m (Spitze/Knauf)
RAND_Z = (0.2, 0.4)
RC_ROT = 5
RX_Z = re.compile(r"\bz\s*(-?\d+(?:[.,]\d+)?)")
RX_XY = re.compile(r"\bx\s*(-?\d+(?:[.,]\d+)?)\s*y\s*(-?\d+(?:[.,]\d+)?)")
NICHT_GEBAUT = ("nicht gebaut", "NICHT gebaut", "verworfen", "ersetzt", "ROT ")


def _f(x): return float(str(x).replace(",", "."))


def koerper_teile(h):
    """Teile eines angenommenen koerper_auto-Haufens aus seiner GEBAUTEN Form -> [dict(teil, name, geo)]; Rund: schaft + dach (wenn Block 'dach' gueltig)."""
    kr = h.get("kreis") or {}; k = h.get("kasten"); fo = h.get("form") or "koerper"
    if not kr.get("r") or not k: return []
    x, y = float(kr["x"]), float(kr["y"]); P = [p for p in (h.get("profil") or []) if isinstance(p, (list, tuple)) and len(p) >= 2]
    D = h.get("dach") if (h.get("dach") or {}).get("gueltig") else None
    z_t = float(D["z_traufe"]) if D else (max(p[0] for p in P) if P else float(k[5]))
    zs = [float(p[0]) for p in P if p[0] < z_t + 1e-6] or [float(k[2]), z_t]
    r_s = max([float(p[1]) for p in P if p[0] < z_t + 1e-6] or [float(kr["r"])])
    # Name aus der Koerper-Id (stabil innerhalb eines Standes/Teilbaus); NICHT aus der gerundeten Lage - Achse 1,48 -> 1,52 machte aus 'x1' 'x2' und die
    # Messung fand ihre Zone nicht (29.11. Teilbau p1). Vergleich zwischen Staenden: dreiervergleich --zonen_modell vereinigt Rundzonen nach Achsabstand.
    nm = f"{fo}_{h.get('id')}" if h.get("id") is not None else f"{fo}_x{x:.0f}y{y:.0f}"
    out = [dict(teil="schaft", name=nm + "_schaft", geo=dict(art="rund", achse=[x, y], r=r_s + RAND_R, z0=min(zs) - RAND_Z[0], z1=z_t + RAND_Z[0]))]
    if D:
        pr = [q for q in (D.get("profil") or []) if isinstance(q, (list, tuple)) and len(q) >= 2]
        z_top = max([float(D.get("z_spitze") or z_t)] + [float(q[0]) for q in pr] + [float((a or {}).get("z_oben") or 0) for a in (D.get("aufsatz") or [])])
        r_d = max([float(D.get("r_traufe") or 0)] + [float(q[1]) for q in pr])
        out.append(dict(teil="dach", name=nm + "_dach", geo=dict(art="rund", achse=[x, y], r=r_d + RAND_R, z0=z_t - RAND_Z[0], z1=z_top + RAND_Z[1])))
    return out


def element_bereich(e, ztop):
    """endmodell_tor.element_bereich, sonst min..max aller 'z <Zahl>' im Text (z. B. 'Traufe z 12.00 ... Spitze z 14.10'); None = kein Bereich."""
    import endmodell_tor as ET
    zb = ET.element_bereich(e, ztop)
    if zb: return zb
    zz = sorted({_f(m.group(1)) for m in RX_Z.finditer(str(e.get("element") or ""))})
    return (zz[0], zz[-1]) if len(zz) >= 2 and zz[-1] - zz[0] >= 0.1 else None


def bauteile(od, bbox, ztop, FA=None, max_anteil=0.5):
    """-> [dict(name, geo, herkunft)] aller gebauten Teile (siehe Kopf). Bereiche hoeher als max_anteil x Modellhoehe (ganze Wand) wie endmodell_tor nicht."""
    import endmodell_tor as ET
    out = []; koerper = []
    kp = os.path.join(od, "audit", "koerper_auto.json")
    if os.path.exists(kp):
        for h in json.load(open(kp)).get("haufen") or []:
            if not h.get("angenommen") or not h.get("kasten"): continue
            T = koerper_teile(h)
            if T:
                for t in T: out.append(dict(name=t["name"], geo=t["geo"], herkunft=f"koerper_auto {h.get('id')} {t['teil']}"))
                koerper.append((str(h.get("id")), T[0]["geo"]))
            else: out.append(dict(name=f"koerper_{h.get('id')}", geo=ET.achsenkasten(h["kasten"]), herkunft=f"koerper_auto {h.get('id')}"))
    ep = os.path.join(od, "elemente.json")
    for i, e in enumerate(json.load(open(ep)) if os.path.exists(ep) else []):
        if not isinstance(e, dict) or e.get("verworfen") is True: continue
        t = str(e.get("element") or "")
        if any(w in t for w in NICHT_GEBAUT): continue
        zb = element_bereich(e, ztop)
        if not zb or zb[1] - zb[0] > max_anteil * max(ztop, 1e-6): continue
        art = ET._art(t); nm = f"{art}_e{i}"
        m = ET.RX_FASSADE.search(t); F = (FA or {}).get(m.group(1)) if m else None
        ids = set(re.findall(r"\b([a-z]+\d+)\b", t)); mxy = RX_XY.search(t); kg = None
        for kid, g in koerper:
            if kid in ids or (mxy and math.hypot(_f(mxy.group(1)) - g["achse"][0], _f(mxy.group(2)) - g["achse"][1]) <= g["r"]): kg = g; break
        if kg: geo = dict(kg, z0=zb[0], z1=zb[1])
        elif F:
            u = F.get("u") or [-50, 50]; u0, u1 = (float(e["u0"]), float(e["u1"])) if isinstance(e.get("u0"), (int, float)) and isinstance(e.get("u1"), (int, float)) else (float(u[0]), float(u[1]))
            geo = dict(art="fassade", o=list(map(float, F["o"][:2])), d=list(map(float, F["d"][:2])), n=list(map(float, F["n"][:2])), u0=u0, u1=u1, w0=-0.5, w1=1.0, z0=zb[0], z1=zb[1])
        else: geo = ET.scheibe(bbox, zb[0], zb[1])
        out.append(dict(name=nm, geo=geo, herkunft=f"elemente.json#{i}: {t[:90]}"))
    for t_ in ET.fenster_teile(od): out.append(dict(name=t_["name"], geo=t_["geo"], herkunft=t_["herkunft"]))   # 30.11.2026: jedes gebaute Fenster ist ein Bauteil
    return out


def _mitte(g):
    if g["art"] == "rund": return np.array(g["achse"][:2], float)
    o, d, n = (np.asarray(g[k][:2], float) for k in ("o", "d", "n"))
    return o + d * (g["u0"] + g["u1"]) / 2 + n * (g.get("w0", 0.0) + g.get("w1", 0.0)) / 2


def _im_grundriss(c, g, spiel=0.1):
    if g["art"] == "rund": return float(np.hypot(*(c - np.asarray(g["achse"][:2], float)))) <= g["r"] + spiel
    rel = c - np.asarray(g["o"][:2], float); u = float(rel @ np.asarray(g["d"][:2], float)); w = float(rel @ np.asarray(g["n"][:2], float))
    return g["u0"] - spiel <= u <= g["u1"] + spiel and g.get("w0", -0.3) - spiel <= w <= g.get("w1", 0.3) + spiel


def _flaeche(g):
    return math.pi * g["r"] ** 2 if g["art"] == "rund" else max(g["u1"] - g["u0"], 1e-6) * max(g.get("w1", 0.3) - g.get("w0", -0.3), 1e-6)


def deckt(zg, bg):
    """Zone zg deckt Bauteil bg? Hoehenueberlapp >= UEBERLAPP_MIN des Bauteils, Bauteilmitte im Zonengrundriss und Anteil des Bauteils am Zonenvolumen
    (Hoehenanteil x Grundrissanteil, gedeckelt 1) >= ANTEIL_MIN - eine Grundriss-Scheibe 10..22 m 'deckt' die 2-m-Haube eines Tuermchens nicht (1,7 %)."""
    hb = max(bg["z1"] - bg["z0"], 1e-6); hz = max(zg["z1"] - zg["z0"], 1e-6); ov = min(zg["z1"], bg["z1"]) - max(zg["z0"], bg["z0"])
    anteil = (max(ov, 0.0) / hz) * min(1.0, _flaeche(bg) / _flaeche(zg))
    return ov >= UEBERLAPP_MIN * hb and anteil >= ANTEIL_MIN and _im_grundriss(_mitte(bg), zg)


def schwelle_gelb(mess):
    f = [v["f1"] for v in mess.values() if v.get("f1") is not None and (v.get("n") or 0) >= MIN_FOTOS]
    if len(f) < 3: return None, dict(n=len(f))
    med = float(np.median(f)); mad = float(np.median(np.abs(np.array(f) - med)))
    return med - K_GELB * 1.4826 * mad, dict(n=len(f), median=round(med, 4), mad=round(mad, 4), k=K_GELB)


def zone_ungemessen_grund(m):
    """Echter Grund, warum eine deckende Zone kein gewertetes f1 hat (05.12.2026, rot_inventar 1204j: Meldung sagte '< 3 gewerteten Fotos (7)', Ursache war
    rueckprojektion 'kein Urteil: 2 Blickrichtungen < 3'). Reihenfolge: keine Messung -> zu wenige Fotos -> Grund/Urteil der Rueckprojektion -> 'kein f1'."""
    if not m: return "keine Messung in endmodell_tor.json"
    n = m.get("n") or 0
    if n < MIN_FOTOS: return f"{n} Fotos < {MIN_FOTOS}"
    g = m.get("grund") or m.get("urteil")
    return f"{n} Fotos, kein f1: {g}" if g else f"{n} Fotos, kein f1 (ohne Grund in der Messung)"


def urteilen(B, Z, mess):
    """B Bauteile, Z {zone: dict(geo)}, mess {zone: dict(f1, n)} -> dict(bauteile, rot, gelb, naechste_teilbau, schwelle_gelb)."""
    sg, sinfo = schwelle_gelb(mess); erg = []; rot = []; gelb = []; groesse = []
    for b in B:
        dz = [z for z, e in Z.items() if e.get("geo") and deckt(e["geo"], b["geo"])]
        gm = [z for z in dz if (mess.get(z) or {}).get("f1") is not None and (mess[z].get("n") or 0) >= MIN_FOTOS]
        e = dict(name=b["name"], herkunft=b["herkunft"], z=[round(b["geo"]["z0"], 2), round(b["geo"]["z1"], 2)], zonen=dz)
        if not gm:
            e["urteil"] = "ROT"; e["grund"] = ("keine Messzone deckt das Bauteil" if not dz else
                                               "deckende Zone(n) ohne Messung: " + ", ".join(f"{z} ({zone_ungemessen_grund(mess.get(z))})" for z in dz))
            rot.append(f"{b['name']} NICHT GEMESSEN ({e['grund']}) - {b['herkunft'][:80]}")
        else:
            z = max(gm, key=lambda z: (mess[z]["n"], -(Z[z]["geo"]["z1"] - Z[z]["geo"]["z0"]))); e.update(zone=z, f1=mess[z]["f1"], n=mess[z]["n"])
            if sg is not None and mess[z]["f1"] < sg:
                e["urteil"] = "GELB"; gelb.append(f"{b['name']}: Zone {z} F1 {mess[z]['f1']:.3f} < {sg:.3f} ({mess[z]['n']} Fotos) - naechste Teilbau-Runde")
            else: e["urteil"] = "GRUEN"
            G = mess[z].get("groesse")   # 29.11.2026 RICHTUNG aus derselben Rueckprojektion (kante_signiert): zu klein / zu gross = Feld, kein eigenes Tor
            if G:
                e["groesse"] = G
                if G.get("urteil") in ("zu klein", "zu gross"):
                    groesse.append(f"{b['name']}: Zone {z} {G['urteil'].upper()} um {abs(G['d_m']):.3f} m ({G['d_px']:+.1f} px, Schwelle {G['schwelle_m']:.3f} m, "
                                   f"Mehrheit {G['mehrheit']:.0%} von {G['n_gut']} guten Fotos) - naechste Teilbau-Runde")
        erg.append(e)
    # 29.11.2026 RUECKKOPPLUNG (Nutzer 21:45): Befunde der einen Rueckprojektion (tools/rueckprojektion: fehlt/erfunden/zu klein/zu gross/verschlechtert) je Bauteil
    for e in erg:
        bf = list((mess.get(e.get("zone")) or {}).get("befunde") or []) if e.get("zone") else []
        if e["urteil"] == "ROT": bf = ["nicht gemessen"] + bf
        if (e.get("groesse") or {}).get("urteil") in ("zu klein", "zu gross"): bf.append(e["groesse"]["urteil"])
        if e["urteil"] == "GELB" and "fehlt" not in bf: bf.append("fehlt")          # F1 klar unter den anderen Bauteilen desselben Modells
        e["befunde"] = list(dict.fromkeys(bf))
    nt = sorted({e["name"] for e in erg if e["befunde"]})
    return dict(bauteile=erg, rot=rot, gelb=gelb, groesse=groesse, naechste_teilbau=nt, schwelle_gelb=None if sg is None else round(sg, 4), schwelle_info=sinfo,
                konstanten=dict(UEBERLAPP_MIN=UEBERLAPP_MIN, ANTEIL_MIN=ANTEIL_MIN, MIN_FOTOS=MIN_FOTOS, K_GELB=K_GELB))


def mess_lesen(a):
    """-> {zone: dict(f1, n)} aus endmodell_tor.json (zonen.f1/n) oder dreiervergleich ergebnis.json (zonen.<z>.modelle.<M>.f1, n_fotos)."""
    if a.dv:
        J = json.load(open(a.dv)); out = {}
        for z, e in (J.get("zonen") or {}).items():
            m = (e.get("modelle") or {}).get(a.modell) or {}; out[z] = dict(f1=m.get("f1"), n=e.get("n_fotos") or 0, groesse=m.get("groesse"), befunde=m.get("befunde") or [])
        return out
    J = json.load(open(a.mess)) if a.mess and os.path.exists(a.mess) else {}
    return {z: dict(f1=e.get("f1"), n=e.get("n") or 0, groesse=e.get("groesse"), befunde=e.get("befunde") or [], urteil=e.get("urteil"), grund=e.get("grund"))
            for z, e in (J.get("zonen") or {}).items()}


def main(argv=None):
    import endmodell_tor as ET, bestand_tor as BT
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--daten"); ap.add_argument("--zonen"); ap.add_argument("--mess"); ap.add_argument("--dv")
    ap.add_argument("--modell"); ap.add_argument("--bbox"); ap.add_argument("--stl"); ap.add_argument("--aus"); ap.add_argument("--bestand")
    ap.add_argument("--modus", choices=["melden", "streng"], default=os.environ.get("RCPARK_ABDECKUNG_MODUS", "melden"))
    a = ap.parse_args(argv)
    op = os.path.abspath(a.objekt); od = os.path.dirname(op); objekt = os.path.basename(od); obj = json.load(open(op))
    daten = a.daten or os.path.join("/media/oem/scan/rc-park_daten", objekt)
    if a.bbox: v = [float(x) for x in a.bbox.split(",")]; bbox, ztop = tuple(v[:4]), v[4]
    else: bbox, ztop = ET.modell_rahmen(a.stl or os.path.join(os.path.dirname(os.path.dirname(od)), obj.get("stl") or f"modelle/stl/{objekt}_1-87.stl"), obj)
    FA = {}
    fj = os.path.join(daten, "fassade", "fassaden.json")
    if os.path.exists(fj): FA = {F["id"]: F for F in json.load(open(fj)).get("fassaden") or [] if F.get("id") and all(k in F for k in ("o", "d", "n"))}
    if a.zonen: Z = json.load(open(a.zonen)); Z = Z.get("zonen", Z)
    else:
        Z = ET.zonen_ableiten(od, daten, bbox, ztop)
        for z, e in ((BT.bestand_lesen(a.bestand or os.path.join(od, "bestand", "endmodell_tor.json")) or {}).get("zonen") or {}).items():
            if e.get("geo"): Z[z] = dict(Z.get(z) or {}, geo=e["geo"])
    a.mess = a.mess or os.path.join(od, "audit", "endmodell_tor.json")
    B = bauteile(od, bbox, ztop, FA)
    if not B: print("ABDECKUNG NICHT GEPRUEFT: keine Bauteile (kein elemente.json/koerper_auto.json)"); return 3
    U = urteilen(B, Z, mess_lesen(a))
    U.update(modus=a.modus, zonen_quelle=a.zonen or "endmodell_tor.zonen_ableiten + Bestand", mess_quelle=a.dv or a.mess, modell=a.modell)
    for r in U["rot"]: print(("(melden) " if a.modus == "melden" else "") + "ABDECKUNG ROT: " + r, flush=True)
    for g in U["gelb"]: print("ABDECKUNG GELB: " + g, flush=True)
    for g in U["groesse"]: print("ABDECKUNG GROESSE: " + g, flush=True)
    n = {k: sum(1 for e in U["bauteile"] if e["urteil"] == k) for k in ("GRUEN", "GELB", "ROT")}
    print(f"ABDECKUNG: {len(B)} Bauteile - gruen {n['GRUEN']}, gelb {n['GELB']}, rot {n['ROT']} (Schwelle gelb {U['schwelle_gelb']})")
    aus = a.aus or os.path.join(od, "audit", "abdeckung_bauteile.json"); os.makedirs(os.path.dirname(aus), exist_ok=True)
    json.dump(U, open(aus, "w"), indent=1, ensure_ascii=False); print("->", aus)
    import rueckprojektion as RP   # 29.11.2026: Auftragsliste fuer tools/bauteil_schleife.py (naechste) - je Bauteil mit Befund, Zone = Messzone
    NR = RP.naechste_runde({e["name"]: dict(befunde=e["befunde"], f1=e.get("f1"), bauteil=e["name"], zone=e.get("zone")) for e in U["bauteile"]}, quelle=aus)
    BB = {x["name"]: x for x in U["bauteile"]}
    for e in NR["auftrag"]: e["zone"], e["zonen"] = BB[e["bauteil"]].get("zone"), BB[e["bauteil"]].get("zonen")
    np_ = os.path.join(os.path.dirname(aus), "naechste_runde.json")
    try: alt_ba = [e for e in (json.load(open(np_)).get("auftrag") or []) if e.get("herkunft") == RP.NR_BAUART] if os.path.exists(np_) else []   # 30.11.: Bauart-Eintraege von endmodell_tor bleiben
    except Exception: alt_ba = []
    NR["auftrag"] = alt_ba + NR["auftrag"]
    json.dump(dict(NR, zeit=time.strftime("%Y-%m-%d %H:%M:%S"), objekt=objekt), open(np_, "w"), indent=1, ensure_ascii=False)
    print(f"NAECHSTE RUNDE: {len(NR['auftrag'])} Bauteile mit Befund -> {np_}")
    return RC_ROT if U["rot"] and a.modus == "streng" else 0


if __name__ == "__main__":
    sys.exit(main())
