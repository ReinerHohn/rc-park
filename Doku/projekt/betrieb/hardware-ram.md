# Rechner-Hardware, RAM-Ausbau, Systemeinstellungen (Unterast)  ← [betrieb](../betrieb.md) ← [PROJEKT.md](../../../PROJEKT.md)
> Gemessene Werte des Entwicklungsrechners und die Entscheidungsgrundlage für einen RAM-Ausbau (Nutzer 01.12.2026: "Merke dir die Werte in einer md").
> Format: Gilt · Versucht · Offen. Synonyme: Arbeitsspeicher, Speicher, DIMM, SO-DIMM, Swap, Speichermangel, OOM, Aufruesten, Kernel, Microcode, BIOS, Turbo, THP.

## Gilt
- **Gerät:** HP OMEN Gaming Laptop 16-wf1xxx (DMI product_name `OMEN by HP Gaming Laptop 16-wf1xxx`), Intel Core i7-14700HX (28 Threads: P-Kerne 0-15, E-Kerne 16-27), NVIDIA RTX 4060 Laptop 8 GB, Treiber 595.91.07 [Nutzer 01.12., `lscpu`, `nvidia-smi`]
- **RAM verbaut (Nutzer 01.12.2026, `sudo dmidecode -t memory`):** 2 × 8 GB DDR5, beide Steckplätze belegt: `Bottom-slot 1(left)` und `Bottom-slot 2(right)`, je 8 GB, BANK 0, 5600 MT/s (Configured Memory Speed 5600 MT/s). **Maximum Capacity laut Firmware: 64 GB.** Das System meldet davon 15 GB nutzbar (`free`: MemTotal 16 067 552 kB)
- **Daraus:** Zum Aufrüsten müssen beide Module getauscht werden (kein freier Steckplatz). Kompatibel laut Firmware: bis 2 × 32 GB DDR5-5600 SO-DIMM (1,1 V); HP selbst nennt in der Servicedoku für die Familie 16-wf0000 nur 2 × 16 GB als offiziell geprüft, Crucial führt 2 × 32 GB als kompatibel [Quellen unten]
- **Swap:** Swapfile `/media/oem/scan/swapfile` 16 GB (am 01.12. 5,8 GB belegt), zswap an, `vm.swappiness` 60. Das Swapfile liegt auf derselben NVMe-Partition wie die Arbeitsdaten
- **Kernel/Firmware (01.12., nur gelesen):** Kernel 6.17.0-1032-oem; `intel_pstate` + HWP, Governor `powersave` mit EPP `performance` (richtig für HWP), Turbo an (`no_turbo` 0); Microcode `0x133` (Paket `intel-microcode 3.20260210`); BIOS `F.15` vom 08.01.2025; Plattformprofil `performance`; `power-profiles-daemon` aktiv; THP `madvise`; Python 3.12.3, numpy 2.5.4 (scipy-openblas). Last: Paket ca. 85 W bei 83 °C → die Kühlung begrenzt, nicht das Leistungslimit (PL1/PL2 siehe `modelle/CPU_LEISTUNG.md`)
- **x86-64-v4/AVX-512:** nicht verfügbar (der i7-14700HX hat AVX-512 deaktiviert) → kein Hebel [eigene Kenntnis, nicht am Gerät geprüft]

## Versucht
- 01.12. · Kernel-Update als Beschleunigung geprüft → ✗ nicht empfohlen · 6.17 ist neu genug (Hybrid-Scheduling ok), erwarteter Gewinn 0-2 %, Risiko `hp-wmi` (31-W-Deckel 28.-30.11.) und NVIDIA-595-Modul [`modelle/CPU_LEISTUNG.md` §7]
- 01.12. · RAM-Preisrecherche (Markt 2026: DDR5 ca. 4-6× normal, Schenker erwartet das bis 2027) → ℹ · **32 GB (2 × 16 GB, Crucial CT2K16G56C46S5) ca. 550-600 €** im Preisvergleich (undatierte Momentaufnahme; ein ungeprüftes Kingston-Angebot bei eBay 299,90 €); **64 GB (2 × 32 GB)** in den USA ca. 1 025-1 117 USD, kein deutscher Preis gefunden; **Wert der alten 2 × 8 GB: kein verlässlicher Preis gefunden** (Schätzung kleiner zwei- bis niedriger dreistelliger Betrag, per eBay "Verkaufte Artikel" prüfen) [Quellen unten]
- 01.12. · Entscheidung zum Kauf → ⏸ offen · Empfehlung: jetzt keine 64 GB in der Preisspitze; erst messen, wie oft der RAM bremst (Speichermangel rc 3 in 1201b, OOM des Generator-Beweises bei 10,2 GB RAM + 11,3 GB Swap), RAM-hungrige Läufe auf RunPod (125 GB RAM) auslagern; bei weiter regelmäßigem Swap 2 × 16 GB kaufen

## Offen
- BIOS `F.15`: neuere HP-Version prüfen (bei HP nach Seriennummer), erwartet nur Stabilität, kein Tempo
- A/B-Messung `vm.swappiness` 60 → 10 und THP `madvise` → `always` an einer echten Stufe (z. B. `freiraum_tor` 137 s); braucht `sudo`, reversibel
- Kühlung (Staub, Paste, Ständer) als möglicher Gewinn bei Dauerlast; nicht gemessen

## Quellen (Stand 01.12.2026)
- HP Community (RAM-Upgrade 16-wf, HP-Angaben und Nutzerberichte): https://h30434.www3.hp.com/t5/Gaming-Notebooks/RAM-Upgrade/m-p/9720056 und https://h30434.www3.hp.com/t5/Notebook-Hardware-and-Upgrade-Questions/HP-OMEN-16-wf1072ng-RAM-amp-SSD-Upgrade/m-p/9006354
- heise Preisvergleich Crucial CT2K16G56C46S5: https://preisvergleich.heise.de/crucial-so-dimm-kit-32gb-ct2k16g56c46s5-a2871079.html?va=b
- Corsair Vengeance DDR5 SODIMM 64 GB (2 × 32 GB) 5600: https://www.corsair.com/us/en/p/memory/cmsx64gx5m2a5600c48/vengeance-ddr5-sodimm-64gb-2x32gb-ddr5-5600mts-cl48-cmsx64gx5m2a5600c48
- Tom's Hardware (Schenker, DDR5-SO-DIMMs 6× teurer): https://www.tomshardware.com/laptops/laptop-maker-says-ddr5-so-dimms-are-6x-pricier-than-last-year-schenker-says-other-component-costs-are-rising-too-announces-price-hikes
