#!/usr/bin/env python3
"""stufen_klassen.py LAUF [LAUF ...] [--aus JSON] [--spur JSONL] - KLASSENTABELLE je Stufe (P-O 16.12.2026, Auftrag: "auf dem Bestand aufsetzen, Klassentabelle
messen, Dispatcher erst danach"). Nur Lesen/Rechnen auf vorhandenen Laufdaten, startet nichts.
Verwandt: tools/laufzeit_bericht.py (GPU-ANTEIL ROT, Auslastung je Stufe), tools/auslastung_messen.py (Proben), tools/stufen_parallel.py (Bedarfsregister
modelle/stufen_bedarf.json), tools/vorziehen.py + tools/ablaufplaner.py (Abhaengigkeiten aus der Datei-Spur), Doku/projekt/betrieb/laufzeit-gpu.md (Belege).

Je Stufe (Kurzlauf-Ordner: daten/gesamtkette_bericht.json + daten/auslastung/*.jsonl + daten/stufen_befehle.jsonl; Auswertung Finder/Bestenliste/Tiefenprobe/
Erfindung aus auswertung_parallel.json + kurzkette.log):
  sekunden je Lauf, Kerne/GPU-% (Mittel der Proben im Stufenfenster), VRAM/RAM der Kette (Spitze der Proben), Bedarf aus dem Register,
  KLASSE aus dem Code der Werkzeuge im Befehl:
    beides   = GPU-Kern mit CPU-Gegenstueck (Schalter RCPARK_*_GPU / geraet_flexibel / --geraet / RENDER_CPU)
    nur_gpu  = nutzt CUDA ohne erkennbaren CPU-Weg
    nur_cpu  = kein GPU-Code; Beleg = Zeile in laufzeit-gpu.md, die das Werkzeug/die Stufe nennt (sonst 'ungeprueft')
  GRENZE: Proben (auslastung_messen) gelten der GANZEN Kette - waehrend einer Stufe laufen Fliessband-Tore/vorgezogene Stufen mit, GPU-%/VRAM im Fenster
  sind darum nicht allein dieser Stufe zuzuordnen; die Auswertung der Kurzkette (Finder ...) liegt NACH dem Probenende (proben 0 = ungemessen).
  GEMESSEN: gpu_genutzt = Mittel GPU >= 5 % oder VRAM der Kette > 300 MiB im Fenster (Proben ~15 s: kurze Stufen ohne Probe = None).
UEBERLAPPUNG (--spur): je zwei Stufen desselben Laufs, die NACHEINANDER liefen, ohne Abhaengigkeit (transitiv, ablaufplaner haengt_an aus der Datei-Spur),
eine CPU-lastig (GPU < 5 %), die andere GPU-faehig (Klasse beides/nur_gpu oder gpu_genutzt), Bedarf RAM+RAM <= RAM-Budget und VRAM+VRAM <= GPU-Budget:
Obergrenze = min(Dauer). Top 3 ohne gemeinsame Stufe. Obergrenze, kein Beleg - erst ein Lauf belegt.
rc 0 = Tabelle geschrieben. Test: tools/test_stufen_klassen.py."""
import os, sys, re, json, glob, argparse, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
T = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(T)
GPU_ARM = 5.0; VRAM_GENUTZT_MB = 300
GPU_CODE = re.compile(r"\.cuda\b|\"cuda\"|'cuda'|import strahl_gpu|import triton|torch\.cuda|kante_gpu|gpu_knn|nanmedian_gpu|morph_gpu|np_summe_gpu")
CPU_WEG = re.compile(r"RCPARK_\w*GPU\w*|geraet_flexibel|--geraet|RENDER_CPU|gpu_slot\.versuchen")


def lesen_jsonl(p):
    out = []
    try:
        for z in open(p):
            try: out.append(json.loads(z))
            except ValueError: pass
    except OSError: pass
    return out


def werkzeuge(argv):
    """Python-Werkzeuge im Befehl (tools/x.py) -> Liste Dateinamen."""
    return sorted({os.path.basename(a) for a in argv or [] if str(a).endswith(".py") and "tools" in str(a)})


_CODE = {}
def code_klasse(wz, tools=T):
    """Werkzeug + transitiv importierte tools-Module (Tiefe <= 3) -> (klasse, gpu_dateien)."""
    if wz in _CODE: return _CODE[wz]
    gpu, weg, gesehen, offen = [], False, set(), [(wz, 0)]
    while offen and len(gesehen) < 120:
        w, tiefe = offen.pop(0)
        if w in gesehen: continue
        gesehen.add(w)
        try: src = open(os.path.join(tools, w), encoding="utf-8", errors="replace").read()
        except OSError: continue
        if GPU_CODE.search(src): gpu.append(w)
        if CPU_WEG.search(src): weg = True
        if tiefe < 3:
            for m in re.findall(r"^\s*import ([\w, ]+)|^\s*from (\w+) import|__import__\(\"(\w+)\"\)", src, re.M):
                for n in (m[0] or m[1] or m[2]).split(","):
                    n = n.strip().split(" as ")[0].strip() + ".py"
                    if n not in gesehen and os.path.exists(os.path.join(tools, n)): offen.append((n, tiefe + 1))
    k = ("beides" if weg else "nur_gpu") if gpu else "nur_cpu"
    _CODE[wz] = (k, gpu); return _CODE[wz]


def beleg_doku(namen, doku=None):
    """Zeilen in laufzeit-gpu.md, die einen der Namen (Werkzeug ohne .py / Stufenkurzname) nennen -> ['laufzeit-gpu.md:N: ...']."""
    p = doku or os.path.join(ROOT, "Doku", "projekt", "betrieb", "laufzeit-gpu.md")
    try: Z = open(p, encoding="utf-8").read().splitlines()
    except OSError: return []
    out = []
    for i, z in enumerate(Z, 1):
        if any(n and len(n) >= 5 and re.search(r"\b" + re.escape(n) + r"\b", z) for n in namen): out.append(f"laufzeit-gpu.md:{i}: {z[:160]}")
    return out[:3]


def stufen_lauf(lauf):
    """-> [dict(stufe, start, sekunden, argv)] eines Kurzlaufs (gesamtkette-Stufen des letzten LAUF_START + Auswertung)."""
    import kette_grenze as KG
    b = os.path.join(lauf, "daten", "gesamtkette_bericht.json")
    St, _ = KG.stufen(b, 1)
    bf = lesen_jsonl(os.path.join(lauf, "daten", "stufen_befehle.jsonl"))
    job = bf[-1].get("job") if bf else None; argv = {}
    for e in bf:
        if e.get("job") == job: argv.setdefault(e["schluessel"].rsplit("#", 1)[0], e.get("argv"))
    out = [dict(stufe=s["stufe"], start=s["start"], sekunden=s["sekunden"], parallel=bool(s.get("parallel")), argv=argv.get(s["stufe"])) for s in St]
    # Auswertung (kurzkette.py, nach der Kette): Startzeit = Logzeile des Finders, Fenster aus auswertung_parallel.json
    try:
        A = json.load(open(os.path.join(lauf, "auswertung_parallel.json"))); log = open(os.path.join(lauf, "kurzkette.log"), errors="replace").read()
        m = re.search(r"^\[(\d\d:\d\d:\d\d)\] abweichungsfinder_liste: (.*)$", log, re.M)
        tag = re.search(r"kurz_(\d{8})_", os.path.basename(lauf.rstrip("/"))).group(1)
        t0 = time.mktime(time.strptime(tag + " " + m.group(1), "%Y%m%d %H:%M:%S"))
        wz = {"finder_liste": ["tools/abweichungsfinder.py"], "bestenliste_pruefung": ["tools/bestenliste_tor.py"], "tiefenprobe_kurz": ["tools/tiefenprobe_flecken.py"],
              "erfindung_pruefung": ["tools/erfindung_tor.py"]}
        for n, (a, e) in (A.get("zeiten_s") or {}).items():
            out.append(dict(stufe="auswertung_" + n, start=t0 + a, sekunden=round(e - a, 1), parallel=n != "finder_liste", argv=wz.get(n)))
    except (OSError, ValueError, AttributeError, TypeError): pass
    return out


def messen(stufen, proben):
    for s in stufen:
        ps = [p for p in proben if s["start"] <= (p.get("t") or 0) <= s["start"] + s["sekunden"]]
        def mit(k):
            v = [p[k] for p in ps if p.get(k) is not None]; return round(sum(v) / len(v), 2) if v else None
        def spitze(k):
            v = [p[k] for p in ps if p.get(k) is not None]; return max(v) if v else None
        s.update(proben=len(ps), kerne=mit("kerne"), gpu=mit("gpu"), vram_kette_mb=spitze("vram_kette_mb"), ram_kette_mb=spitze("ram_kette_mb"))
        s["gpu_genutzt"] = None if not ps else bool((s["gpu"] or 0) >= GPU_ARM or (s["vram_kette_mb"] or 0) > VRAM_GENUTZT_MB)
    return stufen


def tabelle(laeufe):
    import stufen_parallel as SP
    T_ = {}
    for lauf in laeufe:
        st = stufen_lauf(lauf)
        pr = sorted([p for f in glob.glob(os.path.join(lauf, "daten", "auslastung", "*.jsonl")) for p in lesen_jsonl(f)], key=lambda p: p.get("t") or 0)
        for s in messen(st, pr):
            e = T_.setdefault(s["stufe"], dict(stufe=s["stufe"], laeufe={}, werkzeuge=werkzeuge(s.get("argv"))))
            e["laeufe"][os.path.basename(lauf.rstrip("/"))] = {k: s.get(k) for k in ("sekunden", "proben", "kerne", "gpu", "vram_kette_mb", "ram_kette_mb", "gpu_genutzt", "parallel")}
            if not e["werkzeuge"]: e["werkzeuge"] = werkzeuge(s.get("argv"))
    for e in T_.values():
        ks = [code_klasse(w) for w in e["werkzeuge"]]
        e["klasse"] = ("nur_gpu" if any(k == "nur_gpu" for k, _ in ks) else "beides" if any(k == "beides" for k, _ in ks) else "nur_cpu") if ks else "unbekannt (kein Python-Werkzeug im Befehl)"
        e["gpu_code"] = sorted({g for _, gs in ks for g in gs})
        b = SP.bedarf(e["stufe"]); e["bedarf_ram_mb"], e["bedarf_vram_mb"] = (b if b else (None, None))
        L = list(e["laeufe"].values()); e["sekunden_mittel"] = round(sum(x["sekunden"] for x in L) / len(L), 1)
        g = [x["gpu_genutzt"] for x in L if x["gpu_genutzt"] is not None]; e["gpu_genutzt"] = (any(g) if g else None)
        if e["klasse"] == "nur_cpu" and g and all(g):
            e["widerspruch"] = "Code ohne GPU, aber in jedem Lauf GPU/VRAM im Fenster: Unterprozess mit GPU oder mitlaufende Stufe - pruefen"
        if e["klasse"] == "nur_cpu":
            e["beleg"] = beleg_doku([w[:-3] for w in e["werkzeuge"]] + [e["stufe"].replace("bauplan_", "")]) or ["ungeprueft: laufzeit-gpu.md nennt Stufe/Werkzeug nicht"]
    return sorted(T_.values(), key=lambda e: -e["sekunden_mittel"])


def ueberlappungen(lauf, tab, spur, ram_budget=7500, gpu_budget=2500, top=3):
    """Paare nacheinander gelaufener, unabhaengiger Stufen (CPU-lastig x GPU-faehig) -> Top-Liste mit Obergrenze min(Dauer)."""
    import ablaufplaner as AP, kette_grenze as KG
    b = os.path.join(lauf, "daten", "gesamtkette_bericht.json")
    St, _ = KG.stufen(b, 1)
    SP_ = AP.bedingt_ergaenzen(KG.spur_zuordnen(St, spur), AP.STUFEN_GRAPH_JSON)
    R = AP.simulieren(St, SP_, None, None, {}, fliessband=None)
    P = sorted(R["pakete_annahme"], key=lambda p: p["id"]); ix = {p["id"]: i for i, p in enumerate(P)}
    vor = [set() for _ in P]                                                   # transitive Abhaengigkeit
    for i, p in enumerate(P):
        for h in p.get("haengt_an") or []:
            if h in ix: vor[i] |= {ix[h]} | vor[ix[h]]
    K = {e["stufe"]: e for e in tab}
    def cpu_lastig(e, i): x = e["laeufe"].get(os.path.basename(lauf.rstrip("/"))) or {}; return x.get("gpu") is not None and x["gpu"] < GPU_ARM and not x.get("gpu_genutzt")
    def gpu_faehig(e): return e["klasse"] in ("beides", "nur_gpu")          # nur Code: die Proben gelten der ganzen Kette (Fliessband/Vorziehen laufen mit)
    kand = []
    for i, a in enumerate(P):
        for j in range(i + 1, len(P)):
            c = P[j]; ea, ec = K.get(a["stufe"]), K.get(c["stufe"])
            if not ea or not ec or i in vor[j] or a.get("abh") != "spur" or c.get("abh") != "spur": continue
            if not ((cpu_lastig(ea, i) and gpu_faehig(ec)) or (cpu_lastig(ec, j) and gpu_faehig(ea))): continue
            ba, bc = (ea["bedarf_ram_mb"], ea["bedarf_vram_mb"]), (ec["bedarf_ram_mb"], ec["bedarf_vram_mb"])
            if None in ba or None in bc or ba[0] + bc[0] > ram_budget or ba[1] + bc[1] > gpu_budget: continue
            kand.append(dict(a=a["stufe"], b=c["stufe"], a_s=round(a["dauer_s"]), b_s=round(c["dauer_s"]), obergrenze_s=round(min(a["dauer_s"], c["dauer_s"])),
                             ram_mb=ba[0] + bc[0], vram_mb=ba[1] + bc[1], klassen=[ea["klasse"], ec["klasse"]]))
    out, belegt = [], set()
    for k in sorted(kand, key=lambda k: -k["obergrenze_s"]):
        if k["a"] in belegt or k["b"] in belegt: continue
        out.append(k); belegt |= {k["a"], k["b"]}
        if len(out) >= top: break
    return out, len(kand)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("laeufe", nargs="+"); ap.add_argument("--aus", default=""); ap.add_argument("--spur", default="")
    ap.add_argument("--ram_budget", type=int, default=7500); ap.add_argument("--gpu_budget", type=int, default=2500)
    a = ap.parse_args(argv)
    tab = tabelle(a.laeufe)
    D = dict(erzeugt=time.strftime("%Y-%m-%d %H:%M"), werkzeug="tools/stufen_klassen.py", laeufe=[os.path.basename(x.rstrip("/")) for x in a.laeufe],
             regel=dict(gpu_arm_prozent=GPU_ARM, vram_genutzt_mb=VRAM_GENUTZT_MB, klassen="beides/nur_gpu/nur_cpu aus dem Code (siehe Kopf)"), stufen=tab)
    if a.spur:
        D["ueberlappung"], D["ueberlappung_kandidaten"] = ueberlappungen(a.laeufe[-1], tab, a.spur, a.ram_budget, a.gpu_budget)
        D["ueberlappung_budget"] = dict(ram_mb=a.ram_budget, vram_mb=a.gpu_budget)
    if a.aus: json.dump(D, open(a.aus, "w"), indent=1, ensure_ascii=False)
    for e in tab[:25]:
        L = list(e["laeufe"].values())
        print(f"{e['stufe'][:34]:34s} {e['sekunden_mittel']:6.0f} s  {e['klasse']:8s} GPU {'/'.join(str(x['gpu']) for x in L):12s} "
              f"Kerne {'/'.join(str(x['kerne']) for x in L):12s} VRAMk {'/'.join(str(x['vram_kette_mb']) for x in L):10s} Bedarf {e['bedarf_ram_mb']}/{e['bedarf_vram_mb']}")
    for k in D.get("ueberlappung") or []: print(f"UEBERLAPPUNG {k['a']} ({k['a_s']} s) || {k['b']} ({k['b_s']} s): Obergrenze {k['obergrenze_s']} s, RAM {k['ram_mb']} VRAM {k['vram_mb']} {k['klassen']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
