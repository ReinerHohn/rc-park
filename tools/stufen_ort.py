#!/usr/bin/env python3
"""stufen_ort.py - MERKER "welche Stufe wo, wie lange, was kostet es": Laeufe je Stufe/Messung mit Ort (lokal | pod:<gpu>), Rechenzeit, Uebertragung, Preis
(29.11.2026, Nutzer 13:15: "Haben wir einen Merker, welche Stufe, wo, wie viel kostet, damit wir wissen, fuer diese Stufe ist der Pod 6-mal schneller?").
Synonyme: Runpod, Pod, Cloud-GPU, Rechenort, Auslagern, Uebertragung, Upload, Kosten je Lauf, Faktor Pod.
Verwandt: tools/laufzeit_bericht.py (audit/laufzeit.json je Kettenlauf), tools/kette_grenze.py (Schranke der Wandzeit), /media/oem/rcdaten/tmp/pod_mess_1129/pod_messen.sh
(Messplatz, gehoert dem Messplatz-Agenten - hier nur gelesen), Memory reference-runpod-zugang.

REGISTER modelle/stufen_ort.json (Text, klein): 'laeufe' = [dict(stufe, ort, rechen_s, anzahl, par, hoch_s, runter_s, hoch_mb, runter_mb, preis_h, datum, beleg,
schaetzung=[Feldnamen, die geschaetzt sind], gpu, kerne, notiz)]. rechen_s = Wandzeit fuer 'anzahl' Einheiten (z. B. 4 Messungen nebeneinander).
AUSWERTUNG je Stufe mit >= 1 Lauf an BEIDEN Orten (sonst 'ungemessen'): Zeit je Einheit (Median), Faktor lokal/pod OHNE und MIT Uebertragung, Kosten je Lauf (USD,
Pod laeuft auch beim Hoch-/Runterladen), Urteil 'Pod lohnt' wenn Faktor MIT Uebertragung >= FAKTOR_MIN = 1/(1 - Streuung) (Streuung = Median der relativen Spanne
gleichzeitiger Pod-Messungen je zeiten.txt, pod_streuung(); Fallback POD_STREUUNG), sonst 'lohnt nicht'. Mindest-Upload-Rate, ab der es kippt:
hoch_mb / (lokal/FAKTOR_MIN - pod_rechnen - runter). Kandidaten-Liste fuer Kettenstufen ohne Pod-Messung: SCHAETZUNG mit dem gemessenen GPU-Faktor, nur GPU-lastige
Stufen (gpu-Mittel >= laufzeit_bericht.LEER_GPU), 'sicher nicht' unter den kleinsten gemessenen Pod-Nebenkosten (Hochladen + Vorstufe + Runterladen).
CLI:
  stufen_ort.py einlesen [--laufzeit modelle/<obj>/audit/laufzeit.json] [--pod_mess DIR] [--pod_fotos DIR] [--lokal_mess DIR]   (Quellen -> Register, Dubletten je beleg+stufe ersetzt)
  stufen_ort.py pod_lauf <aus-Ordner von pod_messen.sh> --stufe dreiervergleich [--preis_h 0.89] [--gpu rtx4090] [--start_s N]   (eine Zeile je Lauf; fuer pod_messen.sh nach JOB_ENDE)
  stufen_ort.py eintragen --stufe S --ort O --rechen_s N [--anzahl --par --hoch_s --runter_s --hoch_mb --runter_mb --preis_h --beleg --notiz]
  stufen_ort.py bericht [--spur stufen_spur.jsonl]      (sortiert nach moeglicher Ersparnis)
  ort_waehlen(stufe) -> 'lokal' | 'pod:<gpu>' (Schnittstelle fuer Kette/pod_messen, NICHT eingeschaltet)
Test: tools/test_stufen_ort.py. Nur Standardbibliothek.
"""
import os, re, sys, json, glob, time, argparse, statistics

T = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(T); sys.path.insert(0, T)
REGISTER = os.path.join(ROOT, "modelle", "stufen_ort.json")
POD_STREUUNG = 0.05            # Fallback: vk0/vk1 gleiche Messung 359/378 s nebeneinander (pod_mess_1129/fenster/dv2/_pod/zeiten.txt) = 5,2 % Spanne


def laden(pfad=None):
    try: return json.load(open(pfad or REGISTER))
    except (OSError, ValueError): return dict(laeufe=[])


def speichern(R, pfad=None):
    p = pfad or REGISTER; os.makedirs(os.path.dirname(p), exist_ok=True)
    R["laeufe"].sort(key=lambda e: (e["stufe"], e["ort"], e.get("datum") or "", e.get("beleg") or ""))
    json.dump(R, open(p + ".tmp", "w"), indent=1, ensure_ascii=False); os.replace(p + ".tmp", p)


def dazu(R, neu):
    """Laeufe ersetzen gleiche (stufe, ort, beleg, nr) - erneutes Einlesen verdoppelt nichts."""
    k = lambda e: (e["stufe"], e["ort"], e.get("beleg"), e.get("nr", 0))
    schl = {k(e) for e in neu}; R["laeufe"] = [e for e in R["laeufe"] if k(e) not in schl] + list(neu); return R


def _zahl(s): return float(str(s).replace(",", "."))


def pod_kopf(liesmich):
    """(gpu, preis_h, upload_mb_s) aus LIESMICH.md des Messplatzes (eingelesen, nicht abgetippt)."""
    t = open(liesmich, errors="replace").read() if os.path.exists(liesmich) else ""
    g = re.search(r"RTX\s*(\d{4})", t); p = re.search(r"(\d+[,.]\d+)\s*USD/h", t); u = re.search(r"~?\s*(\d+[,.]\d+)\s*MB/s", t)
    return (f"rtx{g.group(1)}" if g else "gpu"), (_zahl(p.group(1)) if p else None), (_zahl(u.group(1)) if u else None)


def liesmich_suchen(aus):
    """LIESMICH.md des Messplatzes: im <aus>-Ordner oder darueber (pod_messen.sh liegt neben ihr)."""
    d = os.path.abspath(aus)
    while d != os.path.dirname(d):
        if os.path.exists(os.path.join(d, "LIESMICH.md")): return os.path.join(d, "LIESMICH.md")
        d = os.path.dirname(d)
    return ""


def zeiten_lesen(p):
    """zeiten.txt -> (vorstufe_s, [(name, s, par)])."""
    vor, L = 0.0, []
    for z in open(p, errors="replace"):
        m = re.match(r"^(\S+)\s+(\d+(?:\.\d+)?)\s*s\b(?:.*?par=(\d+))?", z.strip())
        if not m: continue
        if m.group(1) == "vorstufe": vor = float(m.group(2))
        else: L.append((m.group(1), float(m.group(2)), int(m.group(3)) if m.group(3) else 1))
    return vor, L


def pod_lauf(aus, stufe, gpu, preis, upload, nr=0, start_s=None):
    """Ein Lauf von pod_messen.sh (Ordner <aus> mit _pod/zeiten.txt, optional pod_messen.log) -> Register-Zeile."""
    zp = os.path.join(aus, "_pod", "zeiten.txt") if os.path.isdir(os.path.join(aus, "_pod")) else os.path.join(aus, "zeiten.txt")
    vor, L = zeiten_lesen(zp)
    if not L: return None
    wand = vor + max(s for _, s, _ in L); hoch = runter = None; sch = []
    lg = os.path.join(aus, "pod_messen.log")
    if os.path.exists(lg):
        t = open(lg, errors="replace").read(); h = re.search(r"hochgeladen \((\d+) s\)", t); g = re.search(r"gesamt (\d+) s", t)
        hoch = float(h.group(1)) if h else None
        if g and hoch is not None: runter = max(0.0, float(g.group(1)) - hoch - wand)
    hmb = round(hoch * upload, 1) if (hoch and upload) else None
    if hmb is not None: sch.append("hoch_mb")
    st = os.stat(zp); return dict(stufe=stufe, ort=f"pod:{gpu}", rechen_s=wand, anzahl=len(L), par=max(p for _, _, p in L), hoch_s=hoch, runter_s=runter, hoch_mb=hmb,
                                  runter_mb=None, preis_h=preis, datum=time.strftime("%Y-%m-%d", time.localtime(st.st_mtime)), beleg=zp, schaetzung=sch, nr=nr,
                                  je_einheit=[round(s) for _, s, _ in L], start_s=start_s)


def einlesen(laufzeit=None, pod_mess=None, pod_fotos=None, lokal_mess=None, pfad=None):
    R = laden(pfad); neu = []
    if laufzeit and os.path.exists(laufzeit):
        L = json.load(open(laufzeit)); d = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(laufzeit)))
        for i, s in enumerate(L.get("stufen") or []):
            neu.append(dict(stufe=s["stufe"], ort="lokal", rechen_s=float(s.get("sekunden") or 0), anzahl=1, par=1, preis_h=0.0, datum=d, beleg=laufzeit, nr=i,
                            gpu=s.get("gpu"), kerne=s.get("kerne"), schaetzung=[]))
    gpu, preis, upl = pod_kopf(os.path.join(pod_mess or "", "LIESMICH.md"))
    if pod_mess and os.path.isdir(pod_mess):
        for zp in sorted(glob.glob(os.path.join(pod_mess, "**", "_pod", "zeiten.txt"), recursive=True)):
            aus = os.path.dirname(os.path.dirname(zp)); e = pod_lauf(aus, aufgabe_name(os.path.relpath(aus, pod_mess)), gpu, preis, upl)
            if e: neu.append(e)
        sl = os.path.join(pod_mess, "stm", "stm.log")
        if os.path.exists(sl):
            t = open(sl, errors="replace").read(); m = re.search(r"Dauer (\d+) s", t); n = len(re.findall(r": maskiert ", t))
            if m: neu.append(dict(stufe="stoermaske", ort=f"pod:{gpu}", rechen_s=float(m.group(1)), anzahl=max(n, 1), par=1, hoch_s=None, runter_s=None, preis_h=preis,
                                  datum=time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(sl))), beleg=sl, schaetzung=[], notiz="lokal ungemessen (Gewichte fehlen lokal)"))
    if pod_fotos and os.path.isdir(pod_fotos):
        for zp in sorted(glob.glob(os.path.join(pod_fotos, "**", "zeiten.txt"), recursive=True)):
            vor, L = zeiten_lesen(zp); hd = os.path.join(pod_fotos, "hoch")
            hmb = round(sum(os.path.getsize(os.path.join(w, f)) for w, _, fs in os.walk(hd) for f in fs) / 2**20, 1) if os.path.isdir(hd) else None
            for j, (nm, s, p) in enumerate(L):
                neu.append(dict(stufe=f"fotos_{nm}", ort=f"pod:{gpu}", rechen_s=s, anzahl=1, par=p, hoch_s=(round(hmb / upl) if (j == 0 and hmb and upl) else None),
                                runter_s=None, hoch_mb=hmb if j == 0 else None, preis_h=preis, datum=time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(zp))), beleg=zp, nr=j,
                                schaetzung=(["hoch_s"] if j == 0 and hmb and upl else []), notiz="Foto-Einordnung; Befund dort: SIFT allein 39/40 = Hybrid 39/40 (GPU ohne Mehrwert)" if j == 0 else None))
    if lokal_mess and os.path.isdir(lokal_mess):
        ms = sorted(glob.glob(os.path.join(lokal_mess, "mess_*.json")), key=os.path.getmtime); t0 = os.path.join(lokal_mess, "teile")
        if ms and os.path.exists(t0):
            wand = os.path.getmtime(ms[-1]) - os.path.getmtime(t0)
            neu.append(dict(stufe=aufgabe_name("eich/mess"), ort="lokal", rechen_s=round(wand), anzahl=len(ms), par=1, preis_h=0.0, datum=time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(ms[-1]))),
                            beleg=lokal_mess + " (Dateizeiten teile/ -> letzte mess_*.json)", schaetzung=[], notiz="nacheinander"))
    return dazu(R, neu)


def aufgabe_name(rel):
    """Gleiche Arbeit = gleicher Stufenname. eich/mess ist die Eichprobe = lokal agent_dach_1129/mess (LIESMICH: alle 388 Foto-F1 gleich; Dach/Traufe, 71 Fotos, 4 STL).
    Andere Messplatz-Laeufe (Fenster-Zonen, 2 STL, Stoermaske) sind andere Arbeit und bekommen den Ordnernamen - nie mit der Eichprobe mitteln."""
    return "dreiervergleich_dach_traufe_4stl" if rel.strip("/") == "eich/mess" else "dreiervergleich_" + rel.strip("/").replace("/", "_")


def pod_streuung(R):
    """Median der relativen Spanne (max - min) / Mittel gleichzeitiger Pod-Messungen je Lauf (je_einheit, >= 2 Werte). -> (Anteil, Herleitung)."""
    sp = [(max(v) - min(v)) / (sum(v) / len(v)) for e in R["laeufe"] if e["ort"].startswith("pod") for v in [e.get("je_einheit") or []] if len(v) >= 2 and sum(v) > 0 and max(v) > min(v)]   # gleiche Werte = gemeinsamer Endstempel, keine unabhaengige Zeit
    if len(sp) >= 2: return statistics.median(sp), f"hergeleitet: Median der Spanne gleichzeitiger Pod-Messungen ({len(sp)} Laeufe)"
    return POD_STREUUNG, f"ANNAHME POD_STREUUNG {POD_STREUUNG}"


def _je(e, mit=False):
    t = e["rechen_s"] + ((e.get("hoch_s") or 0) + (e.get("runter_s") or 0) + (e.get("start_s") or 0) if mit else 0)   # start_s: Pod je Lauf neu (01.12.)
    return t / max(1, e.get("anzahl") or 1)


def stufe_urteil(R, stufe):
    """-> dict(stufe, urteil 'Pod lohnt'|'lohnt nicht'|'ungemessen', faktor_ohne, faktor_mit, kosten_usd, upload_min_mb_s, ...)."""
    lo = [e for e in R["laeufe"] if e["stufe"] == stufe and e["ort"] == "lokal"]; po = [e for e in R["laeufe"] if e["stufe"] == stufe and e["ort"].startswith("pod")]
    s, herl = pod_streuung(R); fmin = 1.0 / (1.0 - s)
    out = dict(stufe=stufe, n_lokal=len(lo), n_pod=len(po), faktor_min=round(fmin, 3), schwellen_herleitung=dict(faktor_min=dict(wert=round(fmin, 3), quelle=herl)))
    if not lo or not po:
        out.update(urteil="ungemessen", grund=("lokal" if not lo else "pod") + " ohne Messung -> Probe noetig"); return out
    tl = statistics.median(_je(e) for e in lo)
    pm = [e for e in po if e.get("hoch_s") is not None and e.get("runter_s") is not None]
    tp = statistics.median(_je(e) for e in (pm or po))
    lat = [x for e in po for x in (e.get("je_einheit") or [])]
    out.update(lokal_s=round(tl), pod_s=round(tp), faktor_ohne=round(tl / tp, 2), ort=po[0]["ort"],
               faktor_latenz=(round(tl / statistics.median(lat), 2) if lat else None))   # je Prozess (ohne Nebeneinander-Gewinn) = Mass fuer eine einzelne Kettenstufe
    if not pm:
        out.update(urteil="ungemessen", grund="Uebertragung am Pod ungemessen (hoch_s/runter_s fehlen)"); return out
    e = sorted(pm, key=lambda x: _je(x, True))[len(pm) // 2]; tpm = _je(e, True); fm = tl / tpm
    kost = (e["rechen_s"] + e["hoch_s"] + e["runter_s"] + (e.get("start_s") or 0)) / 3600.0 * (e.get("preis_h") or 0.0)
    rest = tl * (e.get("anzahl") or 1) / fmin - e["rechen_s"] - e["runter_s"] - (e.get("start_s") or 0)
    umin = (round(e["hoch_mb"] / rest, 2) if rest > 0 else None) if e.get("hoch_mb") else None
    out.update(pod_mit_s=round(tpm), faktor_mit=round(fm, 2), kosten_usd_lauf=round(kost, 3), anzahl_lauf=e.get("anzahl"), hoch_mb=e.get("hoch_mb"), schaetzung=e.get("schaetzung") or [],
               upload_min_mb_s=umin, kippt=("nie (Pod schon ohne Upload nicht schneller)" if rest <= 0 else None),
               urteil="Pod lohnt" if fm >= fmin else "lohnt nicht", beleg=e.get("beleg"))
    return out


def ort_waehlen(stufe, R=None):
    """Schnittstelle (nicht eingeschaltet): 'pod:<gpu>' nur bei Urteil 'Pod lohnt', sonst 'lokal' (auch ungemessen)."""
    u = stufe_urteil(R or laden(), stufe); return u.get("ort", "lokal") if u["urteil"] == "Pod lohnt" else "lokal"


def _spur_mb(spur):
    """{stufe: (hoch_mb, runter_mb)} aus einer Stufen-Spur: Eingaben (ohne Bibliotheken) bzw. Ausgaben, heutige Dateigroessen. SCHAETZUNG (Dateien koennen sich geaendert haben)."""
    out = {}
    if not spur or not os.path.exists(spur): return out
    for z in open(spur, errors="replace"):
        try: e = json.loads(z)
        except ValueError: continue
        g = lambda L: sum(os.path.getsize(p) for p in L if os.path.isfile(p) and not any(x in p for x in ("/venv", "site-packages", "/usr/", "/.venvs/"))) / 2**20
        a, b = out.get(e.get("stufe"), (0.0, 0.0)); out[e.get("stufe")] = (a + g(e.get("eingaben") or []), b + g(e.get("ausgaben") or []))
    return out


def bericht(R=None, spur=None):
    import laufzeit_bericht as LB
    R = R or laden(); zeilen, nur_pod = [], []
    stufen = sorted({e["stufe"] for e in R["laeufe"]})
    gem = [stufe_urteil(R, s) for s in stufen if any(e["ort"].startswith("pod") for e in R["laeufe"] if e["stufe"] == s)]
    for u in sorted(gem, key=lambda u: -((u.get("lokal_s") or 0) - (u.get("pod_mit_s") or u.get("lokal_s") or 0))):
        if u["urteil"] == "ungemessen":
            ps = statistics.median(_je(e, True) for e in R["laeufe"] if e["stufe"] == u["stufe"] and e["ort"].startswith("pod"))
            nz = next((e.get("notiz") for e in R["laeufe"] if e["stufe"] == u["stufe"] and e.get("notiz")), None)
            nur_pod.append(f"UNGEMESSEN {u['stufe']}: {u['grund']} (Pod {ps:.0f} s je Einheit)" + (f"; {nz}" if nz else "")); continue
        zeilen.append(f"{u['urteil'].upper()} {u['stufe']}: lokal {u['lokal_s']} s, Pod {u['pod_s']} s (x{u['faktor_ohne']}), mit Uebertragung {u['pod_mit_s']} s (x{u['faktor_mit']}) je Einheit; "
                      f"{u['kosten_usd_lauf']} USD je Lauf ({u['anzahl_lauf']} Einheiten); Schwelle x{u['faktor_min']}; "
                      + (f"kippt unter {u['upload_min_mb_s']} MB/s Upload" + (" (hoch_mb SCHAETZUNG)" if "hoch_mb" in u.get("schaetzung", []) else "") if u.get("upload_min_mb_s") else f"kippt {u.get('kippt') or 'ungemessen (hoch_mb fehlt)'}"))
    # Kettenstufen ohne Pod-Messung (letzter lokaler Laufzeit-Beleg)
    ref = [u for u in gem if u.get("faktor_latenz") and u.get("n_lokal")]; f_ref = min((u["faktor_latenz"] for u in ref), default=None)   # vorsichtig: kleinster gemessener Faktor je Prozess
    neben = [(e.get("hoch_s") or 0) + (e.get("runter_s") or 0) + 0 for e in R["laeufe"] if e["ort"].startswith("pod") and e.get("hoch_s") is not None and e.get("runter_s") is not None]
    nk = min(neben) if neben else None; nk_med = statistics.median(neben) if neben else None; mb = _spur_mb(spur)   # min = 'sicher nicht' (vorsichtig), Median = Schaetzung
    lok = [e for e in R["laeufe"] if e["ort"] == "lokal" and str(e.get("beleg", "")).endswith("laufzeit.json")]
    je = {}
    for e in lok: je.setdefault(e["stufe"], []).append(e)
    kand, nicht, cpu = [], [], []
    for s, L in je.items():
        if any(x["ort"].startswith("pod") for x in R["laeufe"] if x["stufe"] == s): continue
        t = sum(x["rechen_s"] for x in L); g = max((x.get("gpu") or 0) for x in L); dm = mb.get(s)
        dtxt = f"hoch {dm[0]:.0f} MB / runter {dm[1]:.0f} MB (Spur, SCHAETZUNG)" if dm else "Datenmenge ungemessen (Stufen-Spur fehlt)"
        if nk is not None and t <= nk: nicht.append((t, f"SICHER NICHT {s}: {t:.0f} s lokal <= kleinste gemessene Pod-Nebenkosten {nk:.0f} s")); continue
        if g >= LB.LEER_GPU and f_ref:
            spar = t * (1 - 1 / f_ref) - (nk_med or 0)
            kand.append((spar, f"{'KANDIDAT' if spar > 0 else 'LOHNT NICHT (SCHAETZUNG)'} {s}: {t:.0f} s lokal ({len(L)} Lauf/Laeufe), GPU {g:.0f} %; SCHAETZUNG Pod {t / f_ref + (nk_med or 0):.0f} s (Faktor je Prozess x{f_ref} gemessen + Median-Nebenkosten {nk_med or 0:.0f} s), "
                               f"Ersparnis {spar / 60:.1f} min; {dtxt}{'; ungemessen -> Probe noetig' if spar > 0 else ''}"))
        elif t > (nk or 0): cpu.append((t, s))
    fo = [z for z in nur_pod if z.startswith("UNGEMESSEN fotos_")]
    if len(fo) > 1:
        fs = [u["stufe"] for u in gem if u["stufe"].startswith("fotos_")]; ges = sum(e["rechen_s"] for e in R["laeufe"] if e["stufe"] in fs and e["ort"].startswith("pod"))
        nur_pod = [z for z in nur_pod if z not in fo] + [f"UNGEMESSEN fotos_* ({len(fs)} Stufen Foto-Einordnung): lokal ohne Messung -> Probe noetig (Pod {ges:.0f} s gesamt); "
                                                         "Befund dort: SIFT allein 39/40 = Hybrid 39/40 (GPU ohne Mehrwert)"]
    if cpu: cpu.sort(reverse=True); kand.append((-1.0, f"UNGEMESSEN {len(cpu)} CPU-lastige Stufen (GPU < {LB.LEER_GPU:.0f} %, Pod-CPU nicht gemessen -> Probe noetig): "
                                                 + ", ".join(f"{n} {t:.0f} s" for t, n in cpu[:6]) + (" ..." if len(cpu) > 6 else "")))
    zeilen += [t for _, t in sorted(kand, key=lambda x: -x[0])] + nur_pod + [t for _, t in sorted(nicht, key=lambda x: -x[0])[:3]]
    if nicht: zeilen.append(f"... {len(nicht)} Stufen SICHER NICHT (kuerzer als die Pod-Nebenkosten)")
    return zeilen


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv: print(__doc__); return 2
    cmd, rest = argv[0], argv[1:]; ap = argparse.ArgumentParser(); ap.add_argument("--register", default=None)
    if cmd == "einlesen":
        ap.add_argument("--laufzeit", default=os.path.join(ROOT, "modelle", "schwabentor-1122", "audit", "laufzeit.json")); ap.add_argument("--pod_mess", default="/media/oem/rcdaten/tmp/pod_mess_1129")
        ap.add_argument("--pod_fotos", default="/media/oem/rcdaten/tmp/pod_fotos_1129"); ap.add_argument("--lokal_mess", default="/media/oem/rcdaten/tmp/agent_dach_1129/mess"); a = ap.parse_args(rest)
        R = einlesen(a.laufzeit, a.pod_mess, a.pod_fotos, a.lokal_mess, a.register); speichern(R, a.register); print(f"{len(R['laeufe'])} Laeufe im Register {a.register or REGISTER}"); return 0
    if cmd == "pod_lauf":
        ap.add_argument("aus"); ap.add_argument("--stufe", required=True); ap.add_argument("--preis_h", type=float); ap.add_argument("--gpu"); ap.add_argument("--upload_mb_s", type=float)
        ap.add_argument("--start_s", type=float, help="01.12.: Pod je Lauf neu angelegt - Start bis SSH + Loeschen (zaehlt zu Zeit und Kosten)"); a = ap.parse_args(rest); g0, p0, u0 = pod_kopf(liesmich_suchen(a.aus))
        e = pod_lauf(a.aus, a.stufe, a.gpu or g0, a.preis_h if a.preis_h is not None else p0, a.upload_mb_s or u0, start_s=a.start_s)
        if not e: print(f"keine zeiten.txt unter {a.aus}"); return 3
        R = dazu(laden(a.register), [e]); speichern(R, a.register); print(f"eingetragen: {e['stufe']} {e['ort']} {e['rechen_s']:.0f} s fuer {e['anzahl']}"); return 0
    if cmd == "eintragen":
        for k in ("stufe", "ort"): ap.add_argument("--" + k, required=True)
        ap.add_argument("--rechen_s", type=float, required=True)
        for k in ("anzahl", "par"): ap.add_argument("--" + k, type=int, default=1)
        for k in ("hoch_s", "runter_s", "hoch_mb", "runter_mb", "preis_h"): ap.add_argument("--" + k, type=float)
        ap.add_argument("--beleg", required=True); ap.add_argument("--notiz"); ap.add_argument("--schaetzung", default=""); a = ap.parse_args(rest)
        e = {k: v for k, v in vars(a).items() if k not in ("register",)}; e["schaetzung"] = [x for x in a.schaetzung.split(",") if x]; e["datum"] = time.strftime("%Y-%m-%d")
        R = dazu(laden(a.register), [e]); speichern(R, a.register); print("eingetragen"); return 0
    if cmd == "bericht":
        ap.add_argument("--spur"); a = ap.parse_args(rest)
        for z in bericht(laden(a.register), a.spur): print(z)
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main())
