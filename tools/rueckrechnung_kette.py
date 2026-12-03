#!/usr/bin/env python3
"""rueckrechnung_kette.py - Kettenseite von tools/rueckrechnung.py (03.12.2026, "Rueckrechnung baut Mass"): Massliste-Parameter am ECHTEN Objekt
messen -> Korrektur -> Massliste anpassen -> neu bauen -> erneut messen, bis |Korrektur| < 2 SE. Aufruf ueber `tools/rueckrechnung.py kette ...`.

Verwandt: tools/rueckrechnung.py (Schleife), tools/bauteil_korrektur.py (FotoDiffKosten Probe-Bau), tools/versuche/dreiervergleich_1128/dreiervergleich.py (--zonen_datei), tools/pod_dreiervergleich.sh (--messer pod). Vorlaeufer: tools/bauteil_korrektur.py (F1-Suche statt signierter Wirkprobe).
Bausteine (wiederverwendet, nichts dupliziert):
- Parameter + Zone: tools/bauteil_korrektur.parameter_kandidaten (Masslisten audit/*_auto.json, Familie, Fassadenrahmen o/d/n + Kasten u0..z1).
- Fotos: bauteil_korrektur.fotos_fuer_zone OHNE die Fotos der Tore (bestand.json, neben_details, konvergenz_fotosatz, neben_fotos) - das Bestand-Tor bleibt
  ein unabhaengiger Richter (Lehre 25.11. zirkulaere Messung).
- Probe-Bau: bauteil_korrektur.FotoDiffKosten._bau (Schattenkopie, Objekt unberuehrt, Waechter mtime) fuer p und p + delta; gleiche STL = 'wirkungslos'.
- Messung: tools/versuche/dreiervergleich_1128/dreiervergleich.py --zonen_datei (Parameter-Zone + Nullniveau-Zonen, fester Fotosatz, Fotokanten fest aus dem
  STARTMODELL r0a = sigma_ref, Stoermaske, Bildbereich = Vereinigung des Paars) -> Feld 'groesse' (kante_signiert.messen) je Zone und Foto.
- Nullniveau je Foto und Richtung: Median ueber die Nullniveau-Zonen (andere, unveraenderte Bauteile derselben Fassade aus --saat zonen.json, >= NULL_MIN
  Zonen); Wirkprobe wird MIT und OHNE Nullniveau gerechnet und beides protokolliert (Schleife nimmt --null an|aus).
- Uebernahme (--uebernehmen, nur Status 'konvergiert'): Wert in die Massliste, Sicherung <datei>.vor_rueckrechnung, Eintrag 'foto_korrektur' (quelle
  'rueckrechnung', Weg, SE) - nie still; NUR die Zahl aendert sich (kein Teil geloescht/hinzugefuegt, KET52-Lehre).
Ausgaben: <aus>/<param-id>/ (zonen.json, mess_r<i>a/b.json, Bilder), <aus>/rueckrechnung.json (je Parameter Status, Weg, vorher/nachher).
rc 0 = gelaufen (mind. ein Parameter konvergiert), 2 = keiner konvergiert, 3 = kein Parameter, 1 = Absturz.
"""
import os, sys, json, re, glob, time, hashlib, subprocess, shutil
HIER = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HIER)
if HIER not in sys.path: sys.path.insert(0, HIER)
import numpy as np
import rueckrechnung as RR

NULL_MIN = 2          # Nullniveau je Foto/Richtung erst ab 2 Zonen (eine Zone allein = deren eigener Fehler; wie nullniveau_richtung, kleiner wegen Zonenzahl)
NULL_ABSTAND_M = 0.5   # Nullniveau-Zone mindestens 0,5 m neben dem Parameter-Kasten (u oder z), damit die Probe sie nicht beruehrt
NULL_MIN_FOTOS = 3     # wie MIN_FOTOS der Wirkprobe: eine Nullniveau-Zone zaehlt nur, wenn sie in >= 3 Fotos des Parameters im Bild liegt
DV = os.path.join(HIER, "versuche", "dreiervergleich_1128", "dreiervergleich.py")
PY = "/media/oem/scan/venv-seg/bin/python"


def _pid(p):
    return "rr_" + hashlib.md5((p["datei"] + ":" + p["pfad"]).encode()).hexdigest()[:8]


def _sicht_anteil(k, g, n=60):
    """Anteil der Proben einer Fassadenzone (Ebene w = 0), die Kamera k VOR der Wand im Bild hat (ohne Verdeckung; ANNAHME: Nachbarzone derselben Wand
    ist in den Fotos des Parameters nicht staerker verdeckt als er selbst - die Messung verwirft unbelegte Fotos ohnehin)."""
    o, d = np.array(g["o"][:2], float), np.array(g["d"][:2], float); nn = np.array(g.get("n") or [d[1], -d[0]], float)[:2]
    rg = np.random.default_rng(0); uu = rg.uniform(g["u0"], g["u1"], n); zz = rg.uniform(max(g["z0"], 0.0), g["z1"], n)
    VF = np.c_[o[0] + uu * d[0], o[1] + uu * d[1], zz]; C = np.array(k["C"], float); v = C[None] - VF
    vorn = (v[:, :2] @ nn) > 0; X = VF @ np.array(k["Rn"], float).T + np.array(k["tn"], float); zc = X[:, 2]; ok = vorn & (zc > 0.5)
    uc = k["f"] * X[:, 0] / np.maximum(zc, 0.5) + k["cx"]; vc = k["f"] * X[:, 1] / np.maximum(zc, 0.5) + k["cy"]
    return float((ok & (uc >= 0) & (uc < k["W"]) & (vc >= 0) & (vc < k["H"])).mean())


def _nr(f):
    import bauteil_korrektur as BK_; return BK_._nr(f)


def null_zonen(p, saat_zonen, n=8, fotos=None, K=None):
    """Zonen der Saat derselben Fassade (gleiches o/d), deren Kasten den Parameter-Kasten (+ NULL_ABSTAND_M) nicht schneidet. -> {name: geo}
    Mit fotos + K (Fotosatz des Parameters, Kameras): nur Zonen, die in >= NULL_MIN_FOTOS dieser Fotos zu >= 80 % im Bild liegen, meiste Fotos zuerst, dann Abstand -
    03.12.2026 echter Lauf: nur nach Abstand gewaehlt lagen fenster_f00_2 / linien_verdachung_f00 in 0-1 der 8 Fotos -> Nullniveau 0 Fotos (Lagefehler unkorrigiert)."""
    z = p["zone"]; o, d = np.array(z["o"], float), np.array(z["d"], float); u0, u1, z0, z1 = z["zone"]; out = []
    kf = {}
    if fotos is not None and K:
        for f, k in K.items():
            if "C" in k and "Rn" in k: kf.setdefault(_nr(f), k)
    for nm, e in (saat_zonen or {}).items():
        g = e.get("geo") or {}
        if g.get("art") != "fassade" or not g.get("o") or not g.get("d"): continue
        if np.linalg.norm(np.array(g["o"][:2], float) - o) > 0.05 or np.linalg.norm(np.array(g["d"][:2], float) - d) > 0.01: continue
        if not all(isinstance(g.get(k), (int, float)) for k in ("u0", "u1", "z0", "z1")): continue
        if g["u1"] - g["u0"] > 8.0 or g["z1"] - g["z0"] > 8.0: continue                       # ganze Fassade/Turmhoehe = enthaelt den Parameter
        frei = g["u0"] > u1 + NULL_ABSTAND_M or g["u1"] < u0 - NULL_ABSTAND_M or g["z0"] > z1 + NULL_ABSTAND_M or g["z1"] < z0 - NULL_ABSTAND_M
        if not frei: continue
        gem = sum(1 for f in fotos if f in kf and _sicht_anteil(kf[f], g) >= 0.8) if kf else 0
        if kf and gem < NULL_MIN_FOTOS: continue
        out.append((-gem, abs((g["z0"] + g["z1"]) / 2 - (z0 + z1) / 2), nm, g))
    return {nm: g for _, _, nm, g in sorted(out, key=lambda t: t[:3])[:n]}


def nullniveau(mess, zonen, fotos):
    """{foto: {richtung: Median d_m}} ueber die Nullniveau-Zonen (je Richtung >= NULL_MIN Zonen)."""
    T = mess.get("teile") or mess; out = {}
    for f in fotos:
        d = {}
        for z in zonen:
            e = (T.get(z) or {}).get(f)
            for r, v in RR.null_aus_messung((e or {}).get("groesse") if isinstance(e, dict) else None).items(): d.setdefault(r, []).append(v)
        nl = {r: float(np.median(v)) for r, v in d.items() if len(v) >= NULL_MIN}
        if nl: out[f] = nl
    return out



# EINE Fotowahl (03.12.2026, tools/fotowahl.py; Waechter tools/test_eine_fotowahl.py): echt 03.12. zaehlte das verwackelte 113432 in der Durchfahrt mit,
# weil fotos_fuer_zone nur nach Geometrie waehlt. Die geometrische Vorauswahl bleibt, die zentrale Fotowahl (Schaerfe relativ zum Satz, Blick,
# Aufloesung, Kamera-Lage, Stoermaske) streicht danach - Grund je Foto im info. Schalter RCPARK_RR_FOTOWAHL=0 = alter Weg (Vergleich).
FOTOWAHL_AN = os.environ.get("RCPARK_RR_FOTOWAHL", "1") != "0"
_KAMS = {}


def fotowahl_filter(fotos, geo, objp, daten, info=None):
    """fotos [name] (geordnet) + dreiervergleich-Zone geo -> (fotos ohne die von tools/fotowahl.py ausgeschlossenen, info + fotowahl_aus {name: Grund}).
    Reihenfolge bleibt. Fehler werden laut gemeldet (nie still), dann alter Weg."""
    import fotowahl as FW, foto_suche as FS
    info = dict(info or {})
    try:
        if objp not in _KAMS: _KAMS[objp] = FS.kameras_objekt(objp, daten)
        kams, bl, ml = _KAMS[objp]
        zone = FW.zone_fassade(geo["o"], geo["d"], geo["n"], geo["u0"], geo["u1"], geo["z0"], geo["z1"], geo["w0"], geo["w1"], 0.0)
        r = FW.fotowahl({n: kams[n] for n in fotos if n in kams}, zone, bl, ml)
    except Exception as e:
        print(f"  WARNUNG Fotowahl fehlgeschlagen ({type(e).__name__}: {e}) - alter Weg (nur Geometrie)", flush=True)
        info["fotowahl_fehler"] = f"{type(e).__name__}: {e}"; return fotos, info
    aus = {n: g for n, g in r["ausgeschlossen"].items() if n in fotos}
    info["fotowahl_aus"] = aus
    if aus: print(f"  Fotowahl: {len(aus)} von {len(fotos)} Fotos raus: " + "; ".join(f"{n} ({g})" for n, g in list(aus.items())[:6]), flush=True)
    return [f for f in fotos if f not in aus], info

def kette(a):
    import bauteil_korrektur as BK
    objp = os.path.abspath(a.objekt); od = os.path.dirname(objp); obj = json.load(open(objp)); nm_obj = os.path.basename(od); t0 = time.time()
    daten = getattr(a, "daten", None) or os.path.join("/media/oem/scan/rc-park_daten", nm_obj)
    K = json.load(open(os.path.join(daten, "kanten", "kam.json"))); gesperrt = BK.tor_fotos(od, obj)
    hat_k = lambda nr: os.path.exists(os.path.join(od, "messprotokoll", f"K-{nr}.json"))
    P = []
    for d in sorted(os.path.relpath(q, od) for q in glob.glob(os.path.join(od, "audit", "*_auto.json"))):
        try: J = json.load(open(os.path.join(od, d)))
        except Exception: continue
        P += [p for p in BK.parameter_kandidaten(J, d)[0] if re.search(a.nur, f"{p['datei']}:{p['pfad']}")]
    P = P[:a.max_param]
    if a.saat: saat = json.load(open(os.path.join(a.saat, "zonen.json")))["zonen"]
    else:                                                                                  # Kette: Nullniveau-Zonen aus dem Bestand (eingefrorene Zonen mit geo)
        try: saat = {z: e for z, e in (json.load(open(os.path.join(od, "bestand", "bestand.json"))).get("zonen") or {}).items() if isinstance(e, dict) and e.get("geo")}
        except Exception: saat = {}
    os.makedirs(a.aus, exist_ok=True)
    print(f"rueckrechnung kette: {len(P)} Parameter ({a.nur}), Tor-Fotos gesperrt {len(gesperrt)}, delta {a.delta} m, Nullniveau {a.null}", flush=True)
    if not P: return 3
    plan = []
    for p in P:
        # Fotowahl an: doppelter geometrischer Vorrat, zentrale Fotowahl streicht, dann auf a.fotos auffuellen (sonst schrumpft der Satz 8 -> 6 und
        # die Nullniveau-Zonen fallen weg - Trockenlauf 03.12. Ausladung: 0 Nullniveau-Zonen bei 7 Fotos).
        s, h, info = BK.fotos_fuer_zone(K, p["zone"], gesperrt, (2 if FOTOWAHL_AN else 1) * a.fotos, hat_k); fotos = [f for pair in zip(s, h) for f in pair] + s[len(h):] + h[len(s):]
        if FOTOWAHL_AN: fotos, info = fotowahl_filter(fotos, RR.zone_von_parameter(p), objp, daten, info); fotos = fotos[:a.fotos]
        nz = null_zonen(p, saat, fotos=fotos, K=K)
        Z = {_pid(p): dict(geo=RR.zone_von_parameter(p), fotos=fotos)}
        for nm, g in nz.items(): Z[nm] = dict(geo=g, fotos=fotos)
        plan.append(dict(p=p, fotos=fotos, zonen=Z, null=list(nz), info=info))
        print(f"  {p['datei']}:{p['pfad']} = {p['wert']} ({p['familie']}): Zone {_pid(p)} {Z[_pid(p)]['geo']['u0']}..{Z[_pid(p)]['geo']['u1']} / "
              f"z {Z[_pid(p)]['geo']['z0']}..{Z[_pid(p)]['geo']['z1']}, {len(fotos)} Fotos, Nullniveau-Zonen {list(nz)}", flush=True)
    if a.trocken:
        json.dump([dict(datei=x["p"]["datei"], pfad=x["p"]["pfad"], wert=x["p"]["wert"], fotos=x["fotos"], null=x["null"], zonen=x["zonen"]) for x in plan],
                  open(os.path.join(a.aus, "plan.json"), "w"), indent=1, ensure_ascii=False)
        print(f"TROCKEN: Plan {os.path.join(a.aus, 'plan.json')} - nichts gebaut/gemessen", flush=True); return 0
    B = BK.FotoDiffKosten(objp, os.path.join(a.aus, "bau"), n_bau=2)
    erg = []
    try:
        for x in plan:
            p = x["p"]; pid = _pid(p); pa = os.path.join(a.aus, pid); os.makedirs(pa, exist_ok=True)
            zp = os.path.join(pa, "zonen_eingabe.json"); json.dump(dict(zonen=x["zonen"]), open(zp, "w"), indent=1, ensure_ascii=False)
            B.parameter(p); runde = [0]; stl0 = {}; protokoll = []

            def bau(w):
                if w not in B.stl: B._baue([w])
                return B.stl.get(w)

            def mess(pw, d):
                i = runde[0]; runde[0] += 1
                B._baue([w_ for w_ in (pw, round(pw + d, 4)) if w_ not in B.stl])                 # beide Probe-Bauten parallel (2 Schattenkopien)
                sa, sb = bau(pw), bau(round(pw + d, 4))
                if not sa or not sb: return dict(urteil="bau fehlgeschlagen")
                ha, hb = (hashlib.sha1(open(q, "rb").read()).hexdigest() for q in (sa, sb))
                if ha == hb: return dict(urteil="wirkungslos (Probe-STL gleich - Baustein liest den Wert nicht)")
                if not stl0: stl0["r0a"] = sa
                na, nb = f"r{i}a", f"r{i}b"; md = pa
                stla = ["--stl", f"{na}={sa}", "--stl", f"{nb}={sb}"] + (["--stl", f"r0a={stl0['r0a']}"] if na != "r0a" else [])
                dv_arg = ["--sigma_ref", "r0a", "--nur_messen", f"{na},{nb}", "--vereinigt_aus", f"{na},{nb}"]   # Fotokanten fest aus dem STARTMODELL r0a
                if a.messer == "pod":   # 03.12.2026: Messung auf einem Runpod-Pod (tools/pod_dreiervergleich.sh, Pfade 1:1 gespiegelt); Bau bleibt lokal
                    md = os.path.join(pa, f"pod_r{i}"); os.makedirs(md, exist_ok=True)
                    for q in ("zonen.json", "zonen_eingabe.json"): shutil.copy(zp, os.path.join(md, q))
                    cmd = ["bash", os.path.join(HIER, "pod_dreiervergleich.sh"), "--aus", md, "--objekt", objp, "--werkzeug", HIER, "--max_usd", str(a.max_usd),
                           "--gpu", a.pod_gpu, "--stoermaske", a.pod_stoermaske] + stla + (["--trocken"] if a.pod_trocken else []) + \
                          ["--", "--zonen_datei", os.path.join(md, "zonen_eingabe.json"), "--stoermaske", a.stoermaske] + dv_arg
                else:
                    cmd = [PY, "-u", "-W", "ignore", "-I", DV, "--objekt", objp, "--aus", pa, "--zonen_datei", zp, "--stoermaske", a.stoermaske] + stla + dv_arg
                print(f"    Runde {i}: {p['pfad']} = {pw:+.4f} / {pw + d:+.4f} -> dreiervergleich {a.messer} [{time.time() - t0:.0f} s]", flush=True)
                env = dict(os.environ, RCPARK_BAUART_KANTEN="an") if getattr(a, "bauart_kanten", "an") == "an" else dict(os.environ, RCPARK_BAUART_KANTEN="")
                r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=env)   # 03.12.: Bauart-Kanten je Probe-STL (<stl>.audit)
                open(os.path.join(pa, f"dv_r{i}.log"), "w").write(r.stdout + r.stderr)
                ma, mb = (os.path.join(md, f"mess_{n_}.json") for n_ in (na, nb))
                if r.returncode != 0 or not (os.path.exists(ma) and os.path.exists(mb)):
                    print(f"    dreiervergleich rc {r.returncode}{' (POD TROCKEN: keine Messung)' if a.pod_trocken else ''}: {(r.stdout + r.stderr)[-600:]}", flush=True)
                    return dict(urteil="messung fehlgeschlagen")
                MA, MB = json.load(open(ma)), json.load(open(mb))
                paare = RR.paare_aus_messung(MA, MB, pid, set(x["fotos"]))
                nl = nullniveau(MA, x["null"], list(paare)) if x["null"] else None
                w_ohne = RR.wirkprobe(paare, d); w_mit = RR.wirkprobe(paare, d, null=nl) if nl else None
                protokoll.append(dict(runde=i, wert=pw, probe=round(pw + d, 4), fotos=len(paare), null_fotos=len(nl or {}), ohne_null=w_ohne, mit_null=w_mit))
                print(f"      Fotos {len(paare)}, Nullniveau {len(nl or {})}: ohne {w_ohne} | mit {w_mit}", flush=True)
                return (w_mit if (a.null == "an" and w_mit) else w_ohne)
            fam = p["familie"]; m = float(p["wert"]); groesse = fam in ("ausladung", "querschnitt") or re.search(r"(^|/)(breite|b|r|radius|ra|ri|d_aussen|d_innen)$", p["pfad"])
            r = RR.schleife(mess, m, a.delta, unten=(0.005 if (groesse and m > 0) else None), schritte=a.schritte)
            e = dict(id=pid, datei=p["datei"], pfad=p["pfad"], familie=fam, wert_vorher=m, wert_nachher=r["p_end"], status=r["status"], grund=r["grund"],
                     angenommen=r["status"] == "konvergiert", weg=r["weg"], messungen=protokoll, fotos=x["fotos"], null_zonen=x["null"], quelle="rueckrechnung",
                     zone=RR.zone_von_parameter(p))
            erg.append(e)
            print(f"  -> {p['pfad']}: {r['status']} {m} -> {r['p_end']} ({r['grund']})", flush=True)
            json.dump(dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), parameter=erg), open(os.path.join(a.aus, "rueckrechnung.json"), "w"), indent=1, ensure_ascii=False)
    finally:
        B.ende()
    n_an = sum(1 for e in erg if e["angenommen"])
    if a.uebernehmen and n_an:
        n_ue = uebernehmen(od, erg)
        print(f"UEBERNOMMEN: {n_ue} Werte in die Masslisten (Sicherung *.vor_rueckrechnung)", flush=True)
    R = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), stufe="rueckrechnung", sekunden=round(time.time() - t0), parameter=erg, angenommen=n_an,
             konstanten=dict(K_SE=RR.K_SE, SE_MAX_M=RR.SE_MAX_M, SPRUNG_MAX=RR.SPRUNG_MAX, SCHRITTE_MAX=a.schritte, NULL_MIN=NULL_MIN, delta=a.delta, null=a.null),
             regel="nur Masse aendern; Endwert nur mit |Korrektur| < 2 SE und SE <= SE_MAX_M am Endwert selbst gemessen; sonst Start bleibt")
    json.dump(R, open(os.path.join(a.aus, "rueckrechnung.json"), "w"), indent=1, ensure_ascii=False)
    print(f"ERGEBNIS rueckrechnung: {n_an} von {len(erg)} konvergiert ({round(time.time() - t0)} s)", flush=True)
    return 0 if n_an else 2


def uebernehmen(od, erg):
    """Konvergierte Werte in die Masslisten: Sicherung <datei>.vor_rueckrechnung (einmal), Liste 'foto_korrektur' an der Wurzel. -> Anzahl"""
    import bauteil_korrektur as BK, shutil
    n = 0
    for datei in sorted({e["datei"] for e in erg if e.get("angenommen")}):
        p = os.path.join(od, datei); J = json.load(open(p))
        if not os.path.exists(p + ".vor_rueckrechnung"): shutil.copy2(p, p + ".vor_rueckrechnung")
        for e in erg:
            if e.get("angenommen") and e["datei"] == datei:
                BK.pfad_setzen(J, e["pfad"], e["wert_nachher"]); n += 1
                J.setdefault("foto_korrektur", []).append(dict(id=e["id"], pfad=e["pfad"], wert_vorher=e["wert_vorher"], wert_nachher=e["wert_nachher"], quelle="rueckrechnung",
                                                               se_m=(e["weg"][-1] or {}).get("se_m"), weg=[w["p"] for w in e["weg"]], fotos=e["fotos"],
                                                               zeit=time.strftime("%Y-%m-%d %H:%M:%S")))
        json.dump(J, open(p, "w"), indent=1, ensure_ascii=False)
    return n
