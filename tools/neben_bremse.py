#!/usr/bin/env python3
"""neben_bremse.py - Bremse fuer EINEN Nebenjob (JOB_KLASSE=neben in tools/job_start.sh): bei Speicherdruck wird der Nebenjob eingeengt,
angehalten und ausgelagert statt dass irgendein Job abstuerzt; wird es wieder frei, laeuft er weiter (22.11.2026).

Nutzer 22.11.2026: "dass die nicht abstuerzen, sondern dass die sich halt ein bisschen einschraenken, dass es stabil nebeneinander laeuft".
Laeuft als eigener Dienst rcpark-NAME-bremse (startet job_start.sh), endet mit dem Nebenjob - KEIN wiederkehrender Cron.
Fasst NUR den eigenen Nebenjob an (seine cgroup-Dateien, systemctl --user freeze/thaw dieses Dienstes), nie den Hauptjob.

Stufen (Messgroessen: MemAvailable und SwapFree aus /proc/meminfo, 'full avg10' aus memory.pressure der Jobs mit Hauptbuchung):
  0 FREI    memory.high = Startwert (JOB_RAM_MB des Nebenjobs)
  1 ENG     MemAvailable < ENG_MB (2000), oder PSI full eines HAUPTjobs (memory.pressure seiner cgroup) > 10 % bei MemAvailable < FREI_MB: memory.high auf belegt - Fehlbetrag senken (Kernel lagert SOFORT aus, Nebenjob wird langsamer)
  2 HALT    MemAvailable < HALT_MB (1000), oder Haupt-PSI full > 30 % bei MemAvailable < ENG_MB: Nebenjob einfrieren (cgroup-Freezer) und per memory.reclaim auslagern -> RAM frei fuer den Hauptjob
  3 RAUS    im HALT und SwapFree < SWAP_MIN_MB (1500): Nebenjob beenden (SIGKILL an seine Prozessgruppe), Marke <LOG>.verdraengt -> tools/neben_lauf.sh meldet
            rc 75 'NEBEN_VERDRAENGT' oder startet neu, wenn Speicher frei ist
  zurueck   MemAvailable > FREI_MB (3500) fuer 10 s: eine Stufe zurueck (auftauen, dann memory.high schrittweise wieder bis zum Startwert)
Schwellen per Umgebung: BREMSE_ENG_MB, BREMSE_HALT_MB, BREMSE_FREI_MB, BREMSE_SWAP_MIN_MB, BREMSE_MIN_HIGH_MB (256), BREMSE_TAKT_S (1).
Jede Stufenaenderung steht in <LOG>.bremse (tools/neben_lauf.sh haengt sie am Ende ans Job-Log) und in /media/oem/scan/rc-park_daten/neben_bremse.log.
Aufruf: neben_bremse.py --unit rcpark-NAME --log LOG [--high-mb MiB]   |  Test: tools/test_neben_bremse.py (Entscheidungsregel ohne cgroup)."""
import os, re, sys, time, signal, argparse, subprocess

CG = "/sys/fs/cgroup"; ZENTRAL = "/media/oem/scan/rc-park_daten/neben_bremse.log"
E = lambda k, d: int(os.environ.get(k, d))


def meminfo():
    t = open("/proc/meminfo").read(); g = lambda f: int(re.search(rf"^{f}:\s+(\d+)", t, re.M).group(1)) // 1024
    return g("MemAvailable"), g("SwapFree")


def psi_full(pfad="/proc/pressure/memory"):
    try: return float(re.search(r"full avg10=([\d.]+)", open(pfad).read()).group(1))
    except Exception: return 0.0


def haupt_cgroups(eigen, buch="/media/oem/scan/rc-park_daten/.ram_buchung"):
    """cgroup-Ordner der Jobs mit HAUPTbuchung (nicht der Nebenjobs) - deren Speicherdruck (PSI) zaehlt. Die System-PSI taugt nicht:
    ein an seinem memory.high gebremster Nebenjob erzeugt selbst Druck und wuerde sich so immer weiter einfrieren."""
    d = []
    for z in (open(buch).read().splitlines() if os.path.exists(buch) else []):
        n = z.split()[0] if z.split() else ""
        if not n or "rcpark-" + n == eigen: continue
        p = subprocess.run(["systemctl", "--user", "show", "-p", "ControlGroup", "--value", "rcpark-" + n], capture_output=True, text=True).stdout.strip()
        if p and os.path.isdir(CG + p): d.append(CG + p)
    return d


def entscheiden(stufe, avail, swapfrei, psi, frei_seit, jetzt, S):
    """Naechste Stufe (0..3) aus Messwerten - reine Regel, getestet ohne cgroup. frei_seit = Zeitpunkt, seit dem avail > FREI (None = nicht frei)."""
    if stufe >= 2 and swapfrei < S["swap_min"] and avail < S["halt"]: return 3
    if avail < S["halt"] or (psi > 30 and avail < S["eng"]): return max(stufe, 2)       # PSI nur zusammen mit knappem Speicher: die Kette allein zeigte am 22.11.
    if avail < S["eng"] or (psi > 10 and avail < S["frei"]): return max(stufe, 1)        # bis 42 % PSI bei 10 GB frei (Seitencache/Verdichtung), das ist kein Mangel
    if stufe > 0 and frei_seit is not None and jetzt - frei_seit >= 10: return stufe - 1
    return stufe


class Bremse:
    def __init__(self, unit, log, high_mb, S, takt=1.0, buchung=None):
        self.unit, self.log, self.S, self.takt, self.buchung = unit, log, S, takt, buchung or "/media/oem/scan/rc-park_daten/.ram_buchung"
        self.d = self._cg(); self.h0 = high_mb or self._lies_mb("memory.high") or 2048; self.stufe = 0; self.frei_seit = None; self.high = self.h0
        self.haupt = []; self.haupt_t = 0.0

    def _cg(self):
        for _ in range(30):
            p = subprocess.run(["systemctl", "--user", "show", "-p", "ControlGroup", "--value", self.unit], capture_output=True, text=True).stdout.strip()
            if p and os.path.isdir(CG + p): return CG + p
            time.sleep(1)
        return ""

    def _lies_mb(self, f):
        try:
            v = open(os.path.join(self.d, f)).read().strip()
            return 0 if v == "max" else int(v) >> 20
        except Exception: return 0

    def _schreib(self, f, wert):
        try:
            with open(os.path.join(self.d, f), "w") as h: h.write(str(wert))
            return True
        except OSError: return False

    def melden(self, text):
        z = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} NEBEN_BREMSE {self.unit}: {text}"
        for p in (self.log + ".bremse", ZENTRAL):                       # nicht ins Job-Log selbst: dessen Schreiber (Umleitung '>') wuerde angehaengte Zeilen ueberschreiben
            try: open(p, "a").write(z + "\n")
            except Exception: pass
        print(z, flush=True)

    def high_setzen(self, mb):
        mb = max(self.S["min_high"], min(self.h0, int(mb)))
        if mb != self.high: self._schreib("memory.high", mb << 20); self.high = mb      # Kernel reclaimt beim Schreiben synchron bis unter den neuen Wert (Auslagerung)

    def auslagern(self, ziel_mb):
        """Frozen Nebenjob per memory.reclaim in 256-MiB-Schritten bis ziel_mb auslagern (Kernel >= 5.19)."""
        for _ in range(200):
            if self._lies_mb("memory.current") <= ziel_mb or not self._schreib("memory.reclaim", "256M"): break

    def payload_pgid(self):
        try: return int(open(self.log + ".pid").read().split()[0])
        except Exception: return 0

    def schritt(self):
        avail, swapfrei = meminfo(); jetzt = time.time()
        if jetzt - self.haupt_t > 30: self.haupt = haupt_cgroups(self.unit, self.buchung); self.haupt_t = jetzt
        psi = max([psi_full(os.path.join(d, "memory.pressure")) for d in self.haupt] or [0.0])     # Druck, unter dem die HAUPTjobs leiden
        self.frei_seit = (self.frei_seit or jetzt) if avail > self.S["frei"] else None
        neu = entscheiden(self.stufe, avail, swapfrei, psi, self.frei_seit, jetzt, self.S); cur = self._lies_mb("memory.current")
        if neu == 1 or (neu == 0 and self.stufe == 0 and self.high < self.h0):
            if neu == 1:                                                  # Fehlbetrag zur ENG-Schwelle beim Nebenjob holen (mindestens 256 MiB je Takt)
                self.high_setzen(min(self.high, cur) - max(256, self.S["eng"] - avail))
            elif self.frei_seit is not None: self.high_setzen(self.high + max(256, (avail - self.S["frei"]) // 2))    # wieder lockern, schrittweise, nur wenn frei
        if neu >= 2 and self.stufe < 2:
            subprocess.run(["systemctl", "--user", "freeze", self.unit], capture_output=True)
            self.high_setzen(self.S["min_high"]); self.auslagern(self.S["min_high"])
        if neu < 2 <= self.stufe:
            self.high_setzen(cur + max(0, avail - self.S["frei"])); subprocess.run(["systemctl", "--user", "thaw", self.unit], capture_output=True)
        if neu == 3:
            pg = self.payload_pgid(); open(self.log + ".verdraengt", "w").write(f"{time.strftime('%FT%T')} SwapFree {swapfrei} MiB, MemAvailable {avail} MiB\n")
            subprocess.run(["systemctl", "--user", "thaw", self.unit], capture_output=True)
            if pg > 1:
                try: os.killpg(pg, signal.SIGKILL)
                except ProcessLookupError: pass
            self.melden(f"Stufe {self.stufe}->3 (RAUS): Nebenjob beendet (Prozessgruppe {pg}), MemAvailable {avail} MiB, SwapFree {swapfrei} MiB, belegt {cur} MiB")
            self.stufe = 0; self.high_setzen(self.h0); return
        if neu != self.stufe or (neu == 1 and abs(self.high - cur) > 512):
            self.melden(f"Stufe {self.stufe}->{neu} ({['FREI', 'ENG', 'HALT', 'RAUS'][neu]}), MemAvailable {avail} MiB, SwapFree {swapfrei} MiB, PSI full Hauptjobs {psi:.1f}, Nebenjob belegt {cur} MiB, memory.high {self.high} MiB")
        self.stufe = neu

    def laufen(self):
        if not self.d: print(f"{self.unit}: keine cgroup", file=sys.stderr); return 2
        self.melden(f"aktiv, memory.high Start {self.h0} MiB, Schwellen {self.S}")
        while os.path.isdir(self.d) and subprocess.run(["systemctl", "--user", "is-active", "--quiet", self.unit]).returncode == 0:
            try: self.schritt()
            except Exception as e: print("Bremse-Fehler:", e, flush=True)
            time.sleep(self.takt)
        return 0


def schwellen():
    return dict(eng=E("BREMSE_ENG_MB", 2000), halt=E("BREMSE_HALT_MB", 1000), frei=E("BREMSE_FREI_MB", 3500), swap_min=E("BREMSE_SWAP_MIN_MB", 1500), min_high=E("BREMSE_MIN_HIGH_MB", 256))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--unit", required=True); ap.add_argument("--log", required=True); ap.add_argument("--high-mb", type=int, default=0); ap.add_argument("--buchung")
    a = ap.parse_args()
    sys.exit(Bremse(a.unit, a.log, a.high_mb, schwellen(), float(os.environ.get("BREMSE_TAKT_S", "1")), a.buchung).laufen())
