"""ram_profil.py - Speicherspitze je Funktion MESSEN (Nutzer 01.12.2026: Speicher-Bomben automatisch finden; hohlraum war erst nach 5 OOM-Kills bekannt).
Verwandt: tools/speicher_bomben.py (Auswertung: profil <json>), tools/gpu_messen.py (VRAM-Spitze je Befehl), tools/speicher_wache.py; Vorlaeufer: keiner.
Einschalten: RCPARK_RAMPROFIL=1 (Datei: RCPARK_RAMPROFIL_DATEI, Standard /media/oem/scan/rc-park_daten/ram_profil_<pid>.json). bauteile.py haengt sich beim Import selbst ein.
Messung je Aufruf: VmHWM (Spitze des Prozesses) wird vor dem Aufruf per /proc/self/clear_refs zurueckgesetzt; danach Spitze - (VmRSS+VmSwap davor) = Zuwachs.
Zahlen sind INKLUSIV (innere Aufrufe zaehlen mit). Ausgabe: tools/speicher_bomben.py profil <json>. Ohne die Variable: null Overhead."""
import os, re, time, atexit, json, functools, types, threading


SPUR = [None]


def marke(text):
    """Messmarke mitten in einer Funktion (nur wirksam mit RCPARK_RAMPROFIL=1): Zeile 'MARKE <GB RAM+Swap> <text>' in die Spur."""
    if SPUR[0]:
        try: SPUR[0].write('%.0f MARKE %5.1f GB %s\n' % (time.time() % 100000, (_kb('VmRSS') + _kb('VmSwap')) / 1048576, text))
        except Exception: pass


def _kb(feld, status=None):
    s = status if status is not None else open("/proc/self/status").read()
    m = re.search(r"^%s:\s*(\d+)" % feld, s, re.M)
    return int(m.group(1)) if m else 0


def einhaengen(modul, schwelle_mb=100, datei=None):
    daten = {}; stapel = []; spur = open(datei_ + '.spur', 'a', buffering=1) if (datei_ := (datei or os.environ.get('RCPARK_RAMPROFIL_DATEI') or '/media/oem/scan/rc-park_daten/ram_profil_%d.json' % os.getpid())) else None; tiefe = [0]; wachs = {"max_kb": 0, "stapel": [], "verlauf": []}; maxt = int(os.environ.get("RCPARK_RAMPROFIL_TIEFE", "2"))     # nur die aeusseren Aufrufebenen messen: clear_refs kostet je Aufruf ~ms bei GB-Prozessen
    datei = datei or os.environ.get("RCPARK_RAMPROFIL_DATEI") or "/media/oem/scan/rc-park_daten/ram_profil_%d.json" % os.getpid()

    def umhuellen(name, f):
        @functools.wraps(f)
        def g(*a, **k):
            if tiefe[0] >= maxt: return f(*a, **k)
            tiefe[0] += 1; stapel.append(name)
            try: spur.write('%.0f EIN  %5.1f GB %s\n' % (time.time() % 100000, (_kb('VmRSS') + _kb('VmSwap')) / 1048576, '>'.join(stapel)))
            except Exception: pass
            try: st = open("/proc/self/status").read(); davor = _kb("VmRSS", st) + _kb("VmSwap", st); open("/proc/self/clear_refs", "w").write("5")
            except OSError: tiefe[0] -= 1; stapel.pop(); return f(*a, **k)
            t0 = time.time()
            try: return f(*a, **k)
            finally:
                try: spur.write('%.0f AUS  %5.1f GB %s\n' % (time.time() % 100000, (_kb('VmRSS') + _kb('VmSwap')) / 1048576, '>'.join(stapel)))
                except Exception: pass
                tiefe[0] -= 1; stapel.pop()
                try:
                    spitze = _kb("VmHWM") + _kb("VmSwap"); delta = (spitze - davor) // 1024
                    if delta >= schwelle_mb:
                        z = daten.setdefault(name, dict(name=name, delta_mb=0, spitze_mb=0, n=0, sek=0.0))
                        z["delta_mb"] = max(z["delta_mb"], delta); z["spitze_mb"] = max(z["spitze_mb"], spitze // 1024); z["n"] += 1; z["sek"] += time.time() - t0
                        schreiben()
                except OSError: pass
        g._ram_profil = True
        return g
    for n, f in list(vars(modul).items()):
        if isinstance(f, types.FunctionType) and f.__module__ == modul.__name__ and not n.startswith("__") and not getattr(f, "_ram_profil", False): setattr(modul, n, umhuellen(n, f))

    def schreiben():
        try: json.dump(dict(aufrufe=list(daten.values()), schwelle_mb=schwelle_mb, hoechster_stand=dict(gb=round(wachs["max_kb"] / 1048576, 2), aktiv=wachs["stapel"]), verlauf=wachs["verlauf"][-40:]), open(datei, "w"), indent=1)
        except OSError: pass

    def sampler():                                                      # ueberlebt auch einen harten Kill: schreibt bei jedem neuen Hoechststand (+0,5 GB) den aktiven Funktionsstapel
        letzt = 0
        while True:
            time.sleep(1.0)
            try: st = open("/proc/self/status").read(); g = _kb("VmRSS", st) + _kb("VmSwap", st)
            except OSError: continue
            if g > wachs["max_kb"]: wachs["max_kb"] = g; wachs["stapel"] = list(stapel)
            if g - letzt >= 512 * 1024: letzt = g; wachs["verlauf"].append(dict(t=round(time.time() % 100000), gb=round(g / 1048576, 1), aktiv=list(stapel))); schreiben()
    threading.Thread(target=sampler, daemon=True).start()
    SPUR[0] = spur
    atexit.register(schreiben); modul._ram_profil_schreiben = schreiben                  # auch von Hand/Test aufrufbar
    return daten
