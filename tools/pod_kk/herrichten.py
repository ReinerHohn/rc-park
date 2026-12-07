#!/usr/bin/env python3
"""herrichten.py - AUF DEM POD: Dateibaum einer Kurzkette mit denselben absoluten Pfaden wie lokal herstellen (tools/pod_kurzkette.sh, 07.12.2026).
Nur Standardbibliothek (laeuft mit dem python3 des Images). Volume ist unter /media/oem eingehaengt.
SCHRITTE: (1) Pruefen, ob das Volume duenne Dateien kann (1 GiB truncate -> belegte Bloecke). (2) Ordner aus kopf 'sys_ersetzen'
(/usr/lib/python3/dist-packages ...) des Images beiseite (<ordner>.image) - die lokalen kommen aus den Paketen. (3) Pakete auspacken: vol_*.tar (Pfade unter
/media/oem, einmal, danach geloescht), lokal_*.tar (alle, in Reihenfolge, auf die Pod-Platte). (4) Je Manifest-Eintrag: echt -> vorhanden + Groesse, mtime_ns
setzen; Verknuepfung -> anlegen/richten; Attrappe -> duenn anlegen (Groesse exakt, wenn das Volume duenn kann oder ein Fingerabdruck sie prueft, sonst 0),
mtime setzen, in <attrappen> notieren (jeder Lesezugriff darauf ist ROT, tools/pod_kk/spur_pruefen.py).
Aufruf: herrichten.py --manifest M --kopf K --pakete DIR --bericht B --attrappen A [--ohne_auspacken]
rc 0 ok; 4 Paket nicht auspackbar; 5 echte Dateien fehlen/falsche Groesse (Liste im Bericht) - nie still weiter.
"""
import os, sys, errno, json, glob, time, shutil, argparse, subprocess


def duenn_moeglich(ordner):
    """MooseFS (Runpod-Network-Volume, 'mfs#...'): st_blocks zeigt die volle Laenge, die Quota zaehlt aber nur Geschriebenes (gemessen 07.12.2026:
    20-GB-truncate bei ~9 GB freier Quota, danach 50 MB schreiben ging) -> duenn. Sonst: belegte Bloecke einer 1-GiB-Datei."""
    try:
        for z in open("/proc/mounts"):
            q, mp = z.split()[:2]; q = q.replace("\\043", "#")             # /proc/mounts schreibt '#' als \043
            if q.startswith("mfs#") and (ordner == mp or ordner.startswith(mp.rstrip("/") + "/")): return True, -1
    except OSError: pass
    p = os.path.join(ordner, ".duenn_test"); os.makedirs(ordner, exist_ok=True)
    try:
        with open(p, "wb") as f: f.truncate(1 << 30)
        b = os.stat(p).st_blocks * 512
        return b < (1 << 24), b
    finally:
        try: os.unlink(p)
        except OSError: pass


def auspacken(pakete, muster, loeschen):
    n = 0
    for t in sorted(glob.glob(os.path.join(pakete, muster))):
        r = subprocess.run(["tar", "--format=posix", "-xpf", t, "-C", "/"], capture_output=True, text=True, env=dict(os.environ, LC_ALL="C"))
        # 08.12. CPU-Probe: Manifest-Pfad durch einen Verzeichnis-Link (lg/bilder -> ../bilder) = dieselbe Datei; tar packte sie als harten Link auf
        # sich selbst -> 'Cannot hard link to' beim Auspacken. Nur DIESE Meldung ist harmlos (die Datei liegt am Ziel; die Pruefung je Eintrag unten
        # - Groesse/mtime - ist das eigentliche Tor). Jede andere Meldung bleibt FEHLER.
        z = [x for x in r.stderr.splitlines() if x.strip() and "Cannot hard link to" not in x and "Exiting with failure status due to previous errors" not in x]
        if r.returncode != 0 and (r.returncode != 2 or z): return n, f"{os.path.basename(t)}: tar rc {r.returncode} {r.stderr[-300:]}"
        if r.returncode: print(f"HINWEIS {os.path.basename(t)}: {r.stderr.count('Cannot hard link to')} harte Links auf sich selbst (Pfad ueber Verzeichnis-Link) uebersprungen", flush=True)
        n += 1
        if loeschen: os.unlink(t)
    return n, None


def _weg(p):
    if os.path.islink(p) or os.path.isfile(p): os.unlink(p)
    elif os.path.isdir(p): shutil.rmtree(p)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--manifest", required=True); ap.add_argument("--kopf", required=True)
    ap.add_argument("--pakete", required=True); ap.add_argument("--bericht", required=True); ap.add_argument("--attrappen", required=True)
    ap.add_argument("--ohne_auspacken", action="store_true"); ap.add_argument("--vol", default="/media/oem", help="Volume-Wurzel (Test)")
    a = ap.parse_args(argv)
    t0 = time.time(); K = json.load(open(a.kopf)); B = dict(fehlt=[], groesse_falsch=[], mtime_gesetzt=0, links=0, attrappen=0)
    ok_d, belegt = duenn_moeglich(a.pakete); B["duenn"] = ok_d; B["duenn_belegt_b"] = belegt
    if not a.ohne_auspacken:
        for d in K.get("sys_ersetzen") or []:
            if os.path.isdir(d) and not os.path.exists(d + ".image"):
                try: os.rename(d, d + ".image")
                except OSError as e:   # 08.12. CPU-Probe: Image-Ordner im unteren overlay-Layer -> EXDEV; dann kopieren + loeschen
                    if e.errno != errno.EXDEV: raise
                    shutil.copytree(d, d + ".image", symlinks=True); shutil.rmtree(d)
                os.makedirs(d)
        n1, f1 = auspacken(a.pakete, "vol_*.tar", True)
        n2, f2 = auspacken(a.pakete, "lokal_*.tar", False)
        B["pakete_vol"], B["pakete_lokal"] = n1, n2
        if f1 or f2:
            B["fehler"] = f1 or f2; json.dump(B, open(a.bericht, "w"), indent=1); print(f"FEHLER Auspacken: {f1 or f2}"); return 4
    B["auspacken_s"] = round(time.time() - t0)
    with open(a.attrappen, "w") as AT:
        for z in open(a.manifest):
            e = json.loads(z); p = e["p"]
            if e["t"] == "l":
                if os.path.islink(p) and os.readlink(p) == e["z"]: continue
                if os.path.lexists(p): _weg(p)
                os.makedirs(os.path.dirname(p), exist_ok=True); os.symlink(e["z"], p); B["links"] += 1; continue
            if e["t"] == "a":
                soll = e["s"] if (ok_d or e.get("x")) else 0
                if os.path.islink(p) or (os.path.exists(p) and not os.path.isfile(p)): _weg(p)
                if not os.path.isfile(p) or os.path.getsize(p) != soll:
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    with open(p, "wb") as f: f.truncate(soll)
                AT.write(p + "\n"); B["attrappen"] += 1
            else:
                q = os.path.join(a.vol, e.get("v") or "-")
                if e.get("v") and q != p and os.path.isfile(q) and os.path.getsize(q) == e["s"] and not (os.path.isfile(p) and os.path.getsize(p) == e["s"]):
                    os.makedirs(os.path.dirname(p), exist_ok=True); shutil.copyfile(q, p); B["direkt_kopiert"] = B.get("direkt_kopiert", 0) + 1
                try: st = os.lstat(p)
                except OSError: B["fehlt"].append(p); continue
                if st.st_size != e["s"]: B["groesse_falsch"].append([p, st.st_size, e["s"]]); continue
            try:
                if os.lstat(p).st_mtime_ns != e["m"]: os.utime(p, ns=(e["m"], e["m"]), follow_symlinks=False); B["mtime_gesetzt"] += 1
            except OSError as x: B["fehlt"].append(f"{p} (utime: {x})")
    B["sekunden"] = round(time.time() - t0); nf, ng = len(B["fehlt"]), len(B["groesse_falsch"])
    B["fehlt"], B["groesse_falsch"] = B["fehlt"][:200], B["groesse_falsch"][:200]; B["n_fehlt"], B["n_groesse_falsch"] = nf, ng
    json.dump(B, open(a.bericht, "w"), indent=1)
    print(f"HERRICHTEN: Pakete vol {B.get('pakete_vol')} lokal {B.get('pakete_lokal')}, Verknuepfungen neu {B['links']}, Attrappen {B['attrappen']} "
          f"(duenn {'ja' if ok_d else 'NEIN - nicht gepruefte Attrappen 0 Byte'}), mtime gesetzt {B['mtime_gesetzt']}, FEHLT {nf}, GROESSE FALSCH {ng}, {B['sekunden']} s")
    for p in (B["fehlt"] + B["groesse_falsch"])[:10]: print(f"  {p}")
    return 5 if (nf or ng) else 0


if __name__ == "__main__":
    sys.exit(main())
