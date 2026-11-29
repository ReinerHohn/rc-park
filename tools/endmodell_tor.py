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
import sys, os, re, json, argparse, tempfile, time
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(HIER); sys.path.insert(0, HIER)
import bestand_tor as BT

RC_ROT = 5
RX_BEREICH = re.compile(r"\bz\s*(-?\d+(?:[.,]\d+)?)\s*(?:\.\.|-|bis)\s*(-?\d+(?:[.,]\d+)?)")
RX_AB = re.compile(r"\bab z\s*(-?\d+(?:[.,]\d+)?)")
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
    if m and _f(m.group(2)) > _f(m.group(1)): return _f(m.group(1)), _f(m.group(2))
    m = RX_AB.search(t)
    if m and ztop > _f(m.group(1)): return _f(m.group(1)), float(ztop)
    return None


def zonen_ableiten(od, daten, bbox, ztop, min_hoehe=0.1, max_anteil=0.5):
    """-> {zone: dict(geo, fassade, herkunft)} aus koerper_auto.json + elemente.json (siehe Kopf). bbox/ztop = Grundriss/Oberkante des fertigen Modells.
    Nicht als Zone: Bereiche hoeher als max_anteil x Modellhoehe (ganze Wand/ganzes Gebaeude = Stufe fototor) und Elemente, die einen schon gezonten
    Koerper (band0, kasten0, rund0 ...) nur beschreiben (der Koerperkasten ist genauer)."""
    out = {}; koerper_ids = set()
    FA = {}
    fj = os.path.join(daten or "", "fassade", "fassaden.json")
    if daten and os.path.exists(fj):
        for F in json.load(open(fj)).get("fassaden") or []:
            if F.get("id") and all(k in F for k in ("o", "d", "n")): FA[F["id"]] = F
    def dazu(nm, geo, fas, herkunft):
        if geo["z1"] - geo["z0"] < min_hoehe or geo["z1"] - geo["z0"] > max_anteil * max(ztop, 1e-6): return
        nm = re.sub(r"[^a-z0-9_-]+", "_", nm.lower())
        if nm not in out: out[nm] = dict(geo=geo, fassade=fas, herkunft=herkunft)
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
            dazu(f"{fo}_x{c[0]:.0f}y{c[1]:.0f}z{k[2]:.0f}", geo, None, f"koerper_auto {h.get('id')}"); koerper_ids.add(str(h.get("id")))
            # 29.11.2026 (Nutzer: Tuermchen-Kegel 1129a unentdeckt): die Koerperzone oben ist der WOLKENKASTEN (z bis 10,94), das gebaute Dach/die Haube des Koerpers
            # (Block 'dach': Traufe..Spitze/Aufsatz, z 12,0..14,1) lag in KEINER Zone und das Kegeldach-Element wurde als 'beschreibt rund0' uebersprungen.
            # Eigene Zone aus der GEBAUTEN Geometrie (abdeckung_bauteile.koerper_teile), Messung getrennt vom Schaft (kleines Teil ertrinkt sonst in der Schaftzone).
            for t_ in __import__("abdeckung_bauteile").koerper_teile(h):
                if t_["teil"] != "schaft": dazu(t_["name"], t_["geo"], None, f"koerper_auto {h.get('id')} {t_['teil']} (gebaute Geometrie)")
    ep = os.path.join(od, "elemente.json")
    if os.path.exists(ep):
        for i, e in enumerate(json.load(open(ep)) or []):
            if not isinstance(e, dict) or e.get("verworfen") is True: continue
            zb = element_bereich(e, ztop)
            if not zb or set(re.findall(r"\b([a-z]+\d+)\b", str(e.get("element") or ""))) & koerper_ids: continue
            m = RX_FASSADE.search(str(e.get("element") or "")); F = FA.get(m.group(1)) if m else None
            art = _art(e.get("element"))
            if F:
                u = F.get("u") or [-50, 50]; u0, u1 = (float(e["u0"]), float(e["u1"])) if isinstance(e.get("u0"), (int, float)) and isinstance(e.get("u1"), (int, float)) else (float(u[0]), float(u[1]))
                aus = float(e.get("ausladung") or 0) if isinstance(e.get("ausladung"), (int, float)) else 0.0; w = float(e.get("wand_w") or 0) if isinstance(e.get("wand_w"), (int, float)) else 0.0
                geo = dict(art="fassade", o=list(map(float, F["o"][:2])), d=list(map(float, F["d"][:2])), n=list(map(float, F["n"][:2])), u0=u0, u1=u1,
                           w0=w - 0.5, w1=w + max(1.0, aus + 0.5), z0=zb[0], z1=zb[1])
                dazu(f"{art}_{F['id']}_z{_dm(zb[0])}-{_dm(zb[1])}", geo, F["id"], f"elemente.json#{i}")
            else:
                dazu(f"{art}_z{_dm(zb[0])}-{_dm(zb[1])}", scheibe(bbox, zb[0], zb[1]), None, f"elemente.json#{i}")
    return out


def fotos_waehlen(od, daten, zonen, n=8):
    """Fotos je Zone mit Messkamera (messprotokoll/K-<foto>.json): Wandzone -> Fotos dieser Fassade (meiste Zellen zuerst); Kasten/Rund/Scheibe -> Fassade,
    vor der der Zonenmittelpunkt liegt, sonst reihum die besten Fotos aller Fassaden (Rundum-Sicht fuer Dach/Traufe/Turm)."""
    fj = os.path.join(daten or "", "fassade", "fassaden.json"); FA = json.load(open(fj)).get("fassaden") or [] if daten and os.path.exists(fj) else []
    hat_k = lambda f: os.path.exists(os.path.join(od, "messprotokoll", "K-" + f + ".json"))
    FF = {F.get("id"): [f for f, _ in sorted((F.get("fotos") or {}).items(), key=lambda kv: -kv[1].get("zellen", 0)) if hat_k(f)] for F in FA}
    reihum = []
    for r in range(n):
        for F in FA:
            l_ = FF.get(F.get("id")) or []
            if r < len(l_) and l_[r] not in reihum: reihum.append(l_[r])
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


def urteilen(neu_m, bestand, praez_min=0.5, min_fotos=3, k=2.0):
    """REINE Urteilslogik (ohne GPU). neu_m = teil_fotoform-Bericht {'teile': {zone: {foto: {praez, recall, groesse, blick}}}}, bestand = endmodell_tor.json oder None.
    29.11.2026: Rechnung = tools/rueckprojektion (DIE EINE Rueckprojektion): je Zone nur GUTE Fotos (nah+scharf, >= 3 Richtungen), je Foto fehlt/erfunden,
    Toleranz aus der Foto-Streuung, Befunde fehlt/erfunden/zu klein/zu gross; gegen den Bestand GEPAART (rueckprojektion.gepaart ueber bestand_tor.urteil).
    -> dict(zonen={zone: dict(urteil, praez, f1, fehlt, erfunden, befunde, n, ...)}, rot=[...], verschlechtert=[...] (nur gepaart -> merge_sperre), alle_mindestens)."""
    import rueckprojektion as RP
    erg = {}; rot = []
    NULL = RP.nullniveau(neu_m.get("teile") or {})   # Nullkontrolle der Richtung je Foto (Mess-/Rahmenversatz ueber alle Zonen)
    for z, je in (neu_m.get("teile") or {}).items():
        R = RP.bauteil(je, null=NULL)
        if R["urteil"] == "kein Urteil": erg[z] = dict(urteil="kein Urteil", n=R["n"], n_gut=R["n_gut"], richtungen=R["richtungen"], grund=R["grund"], befunde=[]); continue
        pm = R["praez"]; erg[z] = dict(R, urteil="BELEGT" if pm >= praez_min and "erfunden" not in R["befunde"] else "NICHT BELEGT")
        erg[z].pop("je_foto", None); erg[z].pop("konstanten", None)
        if erg[z]["urteil"] == "NICHT BELEGT":
            rot.append(f"{z} NICHT BELEGT: Praezision {pm:.3f} < {praez_min} ({R['n_gut']} gute Fotos, Toleranz {R['toleranz']['erfunden']:.3f}) - gebaute Kanten liegen nicht auf Fotokanten")
    schw = RP.ausreisser({z: e for z, e in erg.items() if e.get("fehlt") is not None})
    alle = True; vs = []
    if bestand:
        U = BT.urteil(bestand, BT.zonen_f1(neu_m), k=k, min_fotos=min_fotos); alle = U["alle_mindestens"]
        for z, u in U["zonen"].items():
            if z in erg:
                erg[z]["bestand"] = u.get("urteil"); erg[z].update({f"bestand_{q}": u[q] for q in ("alt", "d", "schwelle") if q in u})
                if u.get("urteil") == "RUECKSCHRITT": erg[z].setdefault("befunde", []).append("verschlechtert")
                pr = ((bestand.get("zonen") or {}).get(z) or {}).get("pr")   # Bestand mit praez/recall je Foto (seit 29.11.): RICHTUNG der Aenderung
                if pr:
                    G = RP.gepaart({f: dict(praez=v[0], recall=v[1]) for f, v in pr.items()}, (neu_m.get("teile") or {}).get(z) or {}, k=k, min_fotos=min_fotos)
                    if G.get("richtung"): erg[z]["bestand_richtung"] = G["richtung"]   # + = mehr fehlt / mehr erfunden als im Bestand
        vs = [f"{r} RUECKSCHRITT gegen Bestand" for r in U["rueckschritt"]]; rot += vs
    return dict(zonen=erg, rot=rot, verschlechtert=vs, alle_mindestens=alle and not rot, schwellen_ausreisser=schw, metrik="rueckprojektion_v1")


def modell_rahmen(stl, obj):
    import neben_details as ND
    fk = float(obj.get("stl_massstab", 87)) / 1000.0 if obj.get("stl_einheit_mm", True) else 1.0
    T = ND.stl_laden(stl, fk).reshape(-1, 3); lo, hi = T.min(0), T.max(0)
    return (float(lo[0]), float(lo[1]), float(hi[0]), float(hi[1])), float(hi[2])


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--stl"); ap.add_argument("--daten"); ap.add_argument("--aus"); ap.add_argument("--bestand")
    ap.add_argument("--messung", help="teil_fotoform-Bericht statt GPU-Messung (Tests)"); ap.add_argument("--nur_zonen", action="store_true", help="nur Zonen + Fotos ableiten und ausgeben")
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
    Z_ = zonen_ableiten(od, daten, bbox, ztop); fotos_z = fotos_waehlen(od, daten, Z_, a.fotos)
    B = BT.bestand_lesen(bp)
    for z, e in ((B or {}).get("zonen") or {}).items():                          # eingefrorene Zonen/Fotos des Bestands haben Vorrang
        if e.get("geo") and e.get("fotos"): Z_[z] = dict(Z_.get(z) or {}, geo=e["geo"]); fotos_z[z] = e["fotos"]
    print(f"Zonen aus dem Modell: {len(Z_)} (" + ", ".join(sorted(Z_)) + ")")
    if a.nur_zonen:
        json.dump(dict(zonen={z: dict(e, fotos=fotos_z.get(z)) for z, e in Z_.items()}), sys.stdout, indent=1, ensure_ascii=False); return 0
    if a.messung: M = json.load(open(a.messung))
    else:
        import teil_fotoform as TF
        with __import__("pfade").arbeitsordner("endmodell_zonen_") as td:   # 29.11.2026: Datenplatte + immer aufraeumen (vorher /tmp, 2,45 GB je Abbruch liegengeblieben)
            nt = BT.teile_ausschneiden(stl, obj, Z_, td); print(f"im fertigen Modell ausgeschnitten: {nt} Zonen")
            gruppen = {}
            for z, ff in fotos_z.items():
                if ff and os.path.exists(os.path.join(td, z + ".stl")): gruppen.setdefault(tuple(ff), []).append(z)
            M = dict(teile={})
            for ff, zz in gruppen.items():
                M["teile"].update((TF.main([op, "--teile_dir", td, "--nur", ",".join(zz), "--fotos", ",".join(ff), "--stl", stl]) or {}).get("teile") or {})
            for z in Z_:
                if z not in M["teile"]: M["teile"][z] = {}                            # Zone ohne Dreiecke/Fotos = kein Urteil, aber sichtbar im Bericht
    U = urteilen(M, B, a.praez_min, a.min_fotos)
    for z, e in U["zonen"].items(): e["herkunft"] = (Z_.get(z) or {}).get("herkunft")
    bericht = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), stl=stl, modus=a.modus, praez_min=a.praez_min, sollwert_quelle="tools/vorbau_fototor.py praez_min 0,5", **U)
    for z, e in sorted(U["zonen"].items()):
        print(f"  {z}: {e['urteil']}" + (f"  Praez {e['praez']:.3f} F1 {e['f1']:.3f} ({e['n']} Fotos)" if "praez" in e else f"  {e.get('grund', '')}") + (f"  Bestand {e['bestand']}" if e.get("bestand") else ""))
    for r in U["rot"]: print("ENDMODELL ROT: " + r, flush=True)
    beurteilt = {z: v for z, v in BT.zonen_f1(M).items() if U["zonen"].get(z, {}).get("urteil") in ("BELEGT", "NICHT BELEGT")}
    if beurteilt and not U["rot"] and U["alle_mindestens"]:
        B2 = dict(B or {}); B2.setdefault("zonen", {})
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
