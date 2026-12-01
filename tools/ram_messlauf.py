#!/usr/bin/env python3
"""ram_messlauf.py - wie viel brachte/braechte mehr RAM (16 -> 32 GB)? Wertet die Auslastungsprobe einer Kette aus (tools/auslastung_messen.py, Felder psi_*_us,
swap_mb, pswpin/pswpout). Aufruf: python3 -I tools/ram_messlauf.py <auslastung/kette-....jsonl> [--laufzeit-min 140]
Ausgabe (nur gemessen, keine Schaetzung ohne Beleg): Laufzeit, Sekunden 'full' (ALLE Aufgaben warten auf Speicher = verlorene Zeit, harte Untergrenze des Gewinns)
und 'some' (mindestens eine wartet = Obergrenze fuer Aufgaben, die nicht parallel laufen konnten), Swap-Spitze, Seiten ein/aus, Anteil der Proben mit RAM-frei < 1500 MB.
GRENZE: PSI misst Wartezeit, nicht was mit mehr RAM zusaetzlich parallel haette laufen koennen -> der Gewinn liegt zwischen full-Sekunden und some-Sekunden.
Verwandt: tools/auslastung_messen.py, tools/kette_grenze.py, Doku/projekt/betrieb/hardware-ram.md."""
import json, sys, argparse


def auswerten(pfad, laufzeit_min=None):
    P = [json.loads(z) for z in open(pfad) if z.strip()]
    P = [p for p in P if p.get("psi_full_us") is not None]
    if len(P) < 3: return dict(fehler="keine PSI-Felder in der Probe (Lauf vor dem 01.12.2026 oder Kernel ohne PSI)")
    dt = P[-1]["t"] - P[0]["t"]
    full = (P[-1]["psi_full_us"] - P[0]["psi_full_us"]) / 1e6; some = (P[-1]["psi_some_us"] - P[0]["psi_some_us"]) / 1e6
    swp = [p["swap_mb"] for p in P if p.get("swap_mb") is not None]
    knapp = sum(1 for p in P if p.get("ram_frei_mb") is not None and p["ram_frei_mb"] < 1500) / len(P)
    return dict(dauer_min=round(dt / 60, 1), full_s=round(full), some_s=round(some), full_min=round(full / 60, 1), some_min=round(some / 60, 1),
                anteil_full=round(full / dt, 3), anteil_some=round(some / dt, 3), swap_spitze_mb=max(swp, default=None),
                seiten_ein=P[-1]["pswpin"] - P[0]["pswpin"], seiten_aus=P[-1]["pswpout"] - P[0]["pswpout"], anteil_proben_ram_unter_1500mb=round(knapp, 3), proben=len(P))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("probe"); a = ap.parse_args()
    r = auswerten(a.probe); print(json.dumps(r, indent=1, ensure_ascii=False))
    if "fehler" in r: sys.exit(2)
    print(f"RAM-MESSLAUF: {r['full_min']} min in {r['dauer_min']} min warteten ALLE Aufgaben auf Speicher (Untergrenze Gewinn), {r['some_min']} min mindestens eine (Obergrenze); Swap-Spitze {r['swap_spitze_mb']} MB")
