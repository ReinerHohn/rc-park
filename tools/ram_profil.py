"""ram_profil.py - Speicherspitze je Funktion MESSEN (Nutzer 01.12.2026: Speicher-Bomben automatisch finden; hohlraum war erst nach 5 OOM-Kills bekannt).
Einschalten: RCPARK_RAMPROFIL=1 (Datei: RCPARK_RAMPROFIL_DATEI, Standard /media/oem/scan/rc-park_daten/ram_profil_<pid>.json). bauteile.py haengt sich beim Import selbst ein.
Messung je Aufruf: VmHWM (Spitze des Prozesses) wird vor dem Aufruf per /proc/self/clear_refs zurueckgesetzt; danach Spitze - (VmRSS+VmSwap davor) = Zuwachs.
Zahlen sind INKLUSIV (innere Aufrufe zaehlen mit). Ausgabe: tools/speicher_bomben.py profil <json>. Ohne die Variable: null Overhead."""
import os, re, time, atexit, json, functools, types


def _kb(feld, status=None):
    s = status if status is not None else open("/proc/self/status").read()
    m = re.search(r"^%s:\s*(\d+)" % feld, s, re.M)
    return int(m.group(1)) if m else 0


def einhaengen(modul, schwelle_mb=100, datei=None):
    daten = {}; tiefe = [0]; maxt = int(os.environ.get("RCPARK_RAMPROFIL_TIEFE", "2"))     # nur die aeusseren Aufrufebenen messen: clear_refs kostet je Aufruf ~ms bei GB-Prozessen
    datei = datei or os.environ.get("RCPARK_RAMPROFIL_DATEI") or "/media/oem/scan/rc-park_daten/ram_profil_%d.json" % os.getpid()

    def umhuellen(name, f):
        @functools.wraps(f)
        def g(*a, **k):
            if tiefe[0] >= maxt: return f(*a, **k)
            tiefe[0] += 1
            try: st = open("/proc/self/status").read(); davor = _kb("VmRSS", st) + _kb("VmSwap", st); open("/proc/self/clear_refs", "w").write("5")
            except OSError: tiefe[0] -= 1; return f(*a, **k)
            t0 = time.time()
            try: return f(*a, **k)
            finally:
                tiefe[0] -= 1
                try:
                    spitze = _kb("VmHWM") + _kb("VmSwap"); delta = (spitze - davor) // 1024
                    if delta >= schwelle_mb:
                        z = daten.setdefault(name, dict(name=name, delta_mb=0, spitze_mb=0, n=0, sek=0.0))
                        z["delta_mb"] = max(z["delta_mb"], delta); z["spitze_mb"] = max(z["spitze_mb"], spitze // 1024); z["n"] += 1; z["sek"] += time.time() - t0
                except OSError: pass
        g._ram_profil = True
        return g
    for n, f in list(vars(modul).items()):
        if isinstance(f, types.FunctionType) and f.__module__ == modul.__name__ and not n.startswith("__") and not getattr(f, "_ram_profil", False): setattr(modul, n, umhuellen(n, f))

    def schreiben():
        try: json.dump(dict(aufrufe=list(daten.values()), schwelle_mb=schwelle_mb), open(datei, "w"), indent=1)
        except OSError: pass
    atexit.register(schreiben); modul._ram_profil_schreiben = schreiben                  # auch von Hand/Test aufrufbar
    return daten
