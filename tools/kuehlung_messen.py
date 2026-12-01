#!/usr/bin/env python3
"""kuehlung_messen.py - KUEHLUNG LIVE MESSEN (Nutzer 01.12.2026: "ob, wenn ich das Ding anhebe und einen Luefter mache, ob es dann was verbessert").
Verwandt: tools/auslastung_messen.py (Probe je Kettenlauf, 10 s), tools/sweet_spot.py (Engpass-Urteil), tools/cpu_deckel_waechter.py, tools/leistung_messen.py; Vorlaeufer: keiner.
Keine eigene Last: misst mit, was gerade laeuft (Kette). Vergleich nur bei GLEICHER Leistung (Temperatur haengt an den Watt) und erst nach der Einschwingzeit.
  lauf  [--takt 3] [--aus datei.jsonl]      Probe alle T s: Paket-Watt (RAPL), Paket-Temperatur, Takt mittel/max, Luefter 1/2, belegte Kerne, GPU-Temp/W
  marke <text> [--aus datei.jsonl]          Zeitmarke "ab jetzt anders" (z. B. 'angehoben', 'luefter extern')
  auswerten [--aus datei.jsonl] [--einschwingen 90] [--w 45 70]   je Abschnitt zwischen Marken: Temperatur-Median/90 %/Spitze bei Paket-Watt im Bereich, Grad je 10 W
GRENZE: Kettenlast schwankt; Unterschiede unter ~2 C sind nicht belegt. Thermische Traegheit: erst >= 90 s nach der Marke zaehlt (--einschwingen)."""
import os, sys, json, time, glob, subprocess, statistics as st

DEF = "/media/oem/scan/rc-park_daten/kuehlung_live.jsonl"


def _lies(p, f=lambda s: s):
    try: return f(open(p).read().strip())
    except Exception: return None


def messen(vor=None):
    t = time.time(); d = {"t": t}
    d["uj"] = _lies("/sys/class/powercap/intel-rapl:0/energy_uj", int)
    for h in glob.glob("/sys/class/hwmon/hwmon*"):
        n = _lies(h + "/name")
        if n == "coretemp": d["temp"] = _lies(h + "/temp1_input", lambda s: int(s) / 1000)
        if n == "hp": d["fan1"] = _lies(h + "/fan1_input", int); d["fan2"] = _lies(h + "/fan2_input", int)
    mh = [int(z.split()[3].split(".")[0]) for z in open("/proc/cpuinfo") if z.startswith("cpu MHz")]
    d["mhz_mittel"] = sum(mh) // len(mh); d["mhz_max"] = max(mh)
    cpu = [int(x) for x in open("/proc/stat").readline().split()[1:]]; d["jiffies"] = (sum(cpu), cpu[3] + cpu[4])
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu,power.draw", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3).stdout.split(",")
        d["gpu_c"], d["gpu_w"] = float(o[0]), float(o[1])
    except Exception: pass
    if vor:
        dt = d["t"] - vor["t"]
        if d["uj"] is not None and vor.get("uj") is not None and d["uj"] >= vor["uj"] and dt > 0: d["w"] = (d["uj"] - vor["uj"]) / 1e6 / dt
        dj, di = d["jiffies"][0] - vor["jiffies"][0], d["jiffies"][1] - vor["jiffies"][1]
        if dj > 0: d["kerne"] = round(os.cpu_count() * (1 - di / dj), 1)
    return d


def abschnitte(zeilen):
    """-> Liste (name, [Proben]) - eine Zeile {'marke': text, 't': ..} beginnt einen neuen Abschnitt; Start heisst 'vorher'."""
    A = [("vorher", [])]
    for z in zeilen:
        if "marke" in z: A.append((z["marke"], []))
        elif "w" in z and z.get("temp") is not None: A[-1][1].append(z)
    return A


def bewerten(proben, t_marke, einschwing, wlo, whi):
    S = [p for p in proben if p["t"] >= t_marke + einschwing and wlo <= p["w"] < whi]
    if len(S) < 5: return None
    T = sorted(p["temp"] for p in S)
    sl = None
    if len(S) >= 10 and max(p["w"] for p in S) - min(p["w"] for p in S) > 5:
        mw, mt = st.mean(p["w"] for p in S), st.mean(p["temp"] for p in S)
        sl = 10 * sum((p["w"] - mw) * (p["temp"] - mt) for p in S) / sum((p["w"] - mw) ** 2 for p in S)
    return dict(n=len(S), temp_median=st.median(T), temp_p90=T[int(0.9 * (len(T) - 1))], temp_max=T[-1], w_mittel=st.mean(p["w"] for p in S),
                mhz_mittel=st.mean(p["mhz_mittel"] for p in S), fan=st.mean((p.get("fan1") or 0) for p in S), grad_je_10w=sl)


def auswerten(pfad, einschwing=90, wlo=45, whi=70):
    Z = [json.loads(z) for z in open(pfad)]; marken = [z["t"] for z in Z if "marke" in z]; t0 = Z[0]["t"]; out = []
    for i, (name, P) in enumerate(abschnitte(Z)):
        tm = marken[i - 1] if i else t0
        out.append((name, bewerten(P, tm, einschwing if i else 0, wlo, whi)))
    return out


def main(a):
    c = a[0] if a else ""; aus = a[a.index("--aus") + 1] if "--aus" in a else DEF
    if c == "lauf":
        takt = float(a[a.index("--takt") + 1]) if "--takt" in a else 3.0; vor = messen()
        with open(aus, "a") as f:
            while True:
                time.sleep(takt); d = messen(vor); vor = d; f.write(json.dumps(d) + "\n"); f.flush()
    if c == "marke":
        open(aus, "a").write(json.dumps({"t": time.time(), "marke": " ".join(x for x in a[1:] if x != "--aus" and x != aus)}) + "\n"); print("Marke gesetzt:", a[1:2]); return 0
    if c == "auswerten":
        e = int(a[a.index("--einschwingen") + 1]) if "--einschwingen" in a else 90
        lo, hi = (float(a[a.index("--w") + 1]), float(a[a.index("--w") + 2])) if "--w" in a else (45, 70)
        for name, r in auswerten(aus, e, lo, hi):
            print("%-22s " % name + ("zu wenige Proben im Bereich %g-%g W (nach %d s Einschwingen)" % (lo, hi, e) if not r else
                  "n=%3d  %4.1f W  Temp Median %4.1f C  p90 %4.1f  max %4.1f  Takt %4.0f MHz  Luefter %4.0f  %s" % (r["n"], r["w_mittel"], r["temp_median"], r["temp_p90"], r["temp_max"], r["mhz_mittel"], r["fan"],
                  "" if r["grad_je_10w"] is None else "%.1f C je 10 W" % r["grad_je_10w"])))
        return 0
    print(__doc__); return 2


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
