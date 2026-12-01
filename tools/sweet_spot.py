#!/usr/bin/env python3
"""sweet_spot.py - SWEET-SPOT-AUSWERTUNG einer Kette (Nutzer 01.12.2026: "messe alles, was geht ... RAM-Begrenzung, Temperaturbegrenzung und so weiter").
Aufruf: python3 -I tools/sweet_spot.py <auslastung/kette-....jsonl>
Liest die Auslastungsprobe (tools/auslastung_messen.py: Hardwarefelder) und trennt NUR GEMESSENES in drei Engpaesse: SPEICHER (PSI memory full/some, Swap, tools/ram_messlauf.py),
WAERME (Paket-Temperatur, Drosselzaehler-Zuwachs, Takt unter Last gegen Maximum, Luefter), LEISTUNG (Paket-Watt gegen PL1) - dazu CPU-/IO-Warten und GPU/NVMe-Temperatur.
Last = Probe mit >= 20 belegten Kernen (kerne). Jede Aussage nennt Zahl und Probenanzahl; fehlt ein Feld -> 'nicht gemessen', keine Schaetzung.
GRENZE: Zaehler zaehlen Ereignisse, nicht Sekunden; ein hoher Drosselzaehler beweist Drosselung, aber nicht ihren Zeitverlust - den zeigt nur der Taktvergleich unter Last.
Verwandt: tools/auslastung_messen.py, tools/ram_messlauf.py, tools/kette_grenze.py, Doku/projekt/betrieb/hardware-ram.md."""
import json, sys, argparse, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
LAST_KERNE = 20


def _mittel(L): L = [x for x in L if x is not None]; return round(sum(L) / len(L), 1) if L else None


def auswerten(pfad):
    P = [json.loads(z) for z in open(pfad) if z.strip()]
    if len(P) < 3: return dict(fehler="zu wenige Proben")
    if all(p.get("temp_paket_c") is None for p in P): return dict(fehler="keine Hardwarefelder in der Probe (Lauf vor dem 01.12.2026 12:45 oder Quelle fehlt)")
    dt = P[-1]["t"] - P[0]["t"]; last = [p for p in P if (p.get("kerne") or 0) >= LAST_KERNE]
    r = dict(dauer_min=round(dt / 60, 1), proben=len(P), proben_unter_last=len(last))
    T = [p["temp_paket_c"] for p in P if p.get("temp_paket_c") is not None]
    r["temp_paket"] = dict(mittel=_mittel(T), max=max(T), anteil_ab_90c=round(sum(1 for x in T if x >= 90) / len(T), 3), anteil_ab_95c=round(sum(1 for x in T if x >= 95) / len(T), 3))
    for k in ("drossel_paket", "drossel_kerne"):
        v = [p[k] for p in P if p.get(k) is not None]; r[k + "_zuwachs"] = (v[-1] - v[0]) if len(v) > 1 else None
    r["takt_mhz"] = dict(unter_last_mittel=_mittel([p.get("mhz_mittel") for p in last]), unter_last_max_kern=_mittel([p.get("mhz_max") for p in last]),
                         max_gesehen=max([p["mhz_max"] for p in P if p.get("mhz_max")], default=None))
    E = [p for p in P if p.get("energie_uj") is not None]; W = []
    for a, b in zip(E, E[1:]):
        d = b["energie_uj"] - a["energie_uj"]
        if d >= 0 and b["t"] > a["t"] and (b.get("kerne") or 0) >= LAST_KERNE: W.append(d / 1e6 / (b["t"] - a["t"]))
    pl1 = _mittel([p.get("pl1_w") for p in P])
    r["leistung_w"] = dict(unter_last_mittel=_mittel(W), unter_last_max=round(max(W), 1) if W else None, pl1=pl1, anteil_nahe_pl1=round(sum(1 for w in W if pl1 and w >= 0.95 * pl1) / len(W), 3) if W and pl1 else None)
    r["luefter_rpm_unter_last"] = _mittel([p.get("fan1_rpm") for p in last]), _mittel([p.get("fan2_rpm") for p in last])
    r["nvme_max_c"] = max([p["temp_nvme_c"] for p in P if p.get("temp_nvme_c") is not None], default=None)
    r["gpu"] = dict(temp_max=max([p["gpu_temp_c"] for p in P if p.get("gpu_temp_c") is not None], default=None), watt_max=max([p["gpu_w"] for p in P if p.get("gpu_w") is not None], default=None))
    def psi(k):
        v = [p[k] for p in P if p.get(k) is not None]; return round((v[-1] - v[0]) / 1e6 / 60, 1) if len(v) > 1 else None
    r["warten_min"] = dict(speicher_full=psi("psi_full_us"), speicher_some=psi("psi_some_us"), cpu_some=psi("psi_cpu_some_us"), io_some=psi("psi_io_some_us"), io_full=psi("psi_io_full_us"))
    sw = [p["swap_mb"] for p in P if p.get("swap_mb") is not None]; r["swap_spitze_mb"] = max(sw, default=None)
    r["ram_frei_min_mb"] = min([p["ram_frei_mb"] for p in P if p.get("ram_frei_mb") is not None], default=None)
    return r


def urteil(r):
    z = []; t = r["temp_paket"]; tk = r["takt_mhz"]
    z.append(f"WAERME: Paket Mittel {t['mittel']} C, Spitze {t['max']} C, {round(100 * t['anteil_ab_90c'])} % der Zeit ab 90 C; Drosselzaehler +{r['drossel_paket_zuwachs']} (Paket) / +{r['drossel_kerne_zuwachs']} (Kerne); Takt unter Last Mittel {tk['unter_last_mittel']} MHz (schnellster Kern {tk['unter_last_max_kern']}, Maximum gesehen {tk['max_gesehen']})")
    l = r["leistung_w"]; z.append(f"LEISTUNG: unter Last Mittel {l['unter_last_mittel']} W, Spitze {l['unter_last_max']} W, Grenze PL1 {l['pl1']} W, {None if l['anteil_nahe_pl1'] is None else round(100 * l['anteil_nahe_pl1'])} % der Lastzeit ab 95 % von PL1")
    w = r["warten_min"]; z.append(f"SPEICHER: alle warten {w['speicher_full']} min, mindestens eine {w['speicher_some']} min; Swap-Spitze {r['swap_spitze_mb']} MB; RAM frei Minimum {r['ram_frei_min_mb']} MB; CPU-Warten {w['cpu_some']} min, IO-Warten {w['io_some']} min (voll {w['io_full']})")
    z.append(f"GERAET: NVMe max {r['nvme_max_c']} C, GPU max {r['gpu']['temp_max']} C / {r['gpu']['watt_max']} W, Luefter unter Last {r['luefter_rpm_unter_last']} U/min")
    return z


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("probe"); a = ap.parse_args(); r = auswerten(a.probe)
    print(json.dumps(r, indent=1, ensure_ascii=False))
    if "fehler" in r: sys.exit(2)
    print("\n".join(urteil(r)))
