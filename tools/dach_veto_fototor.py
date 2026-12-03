#!/usr/bin/env python3
"""dach_veto_fototor.py - FOTO-TOR DES DOM1-VETO-ZUGS der Foto-Dachflaeche + RAHMENBEFUND (Hoehenversatz bei gleicher Gestalt), 25.11.2026 nachts.
Verwandt/Vorlaeufer: tools/dachflaeche_aus_umriss.py (knoten_dom1_veto, veto_block, foto_segmente - dieses Modul wird aus dessen main() aufgerufen),
bauteile.flaeche_aus_foto (baut den Fotozug, wenn knoten.foto_tor.abgelehnt), tools/massstab_hoehe_tor.py (Massstab/Hoehe), tools/hoehe_gegen_dom1.py (Hoehen-Tor).
Eigenes Modul, weil code_stand (fein) jede Aenderung in dachflaeche_aus_umriss.py der Fassaden-Stufe zuschreibt (bauteile importiert dort 6 Namen, deren Huelle
fast die ganze Datei ist) - sonst verweigert die Teilbau-Schleife. ÜBERHOLT seit code_stand ERREICHBARKEIT (26.11.): geprüft 29.11., die Fassaden-Stufen erreichen
dachflaeche_aus_umriss.py nicht mehr (tools/test_dach_fuss_knick.py T7; Plan zeltdach_ueberstand auf stand_20261129_032940 nach Änderung frei).

ANLASS: Lauf 1122zh (Stand 20261125_202029). Das Knotenveto (knoten_dom1_veto, 99c8f0792) legte den Knick des Foto-Polygonzugs von t 0,36 / z 39,88
(Neigung 43/59 Grad) auf t 0,56 / z 40,08 (33/67 Grad): flacher Kragen bis zur halben Dachhoehe; die Fotos zeigen ein steiles gerades Zeltdach mit schmalem Knick.
URSACHE (gemessen am eingefrorenen Stand): der Laser widerspricht dem Fotozug nicht in der GESTALT, sondern in der HOEHE.
 - Fotozug und Laser-Isolinien (volle Breite je Achse, Lageversatz faellt heraus) sind nach einem reinen Hoehenversatz dz +1,1 m (bzw. Massstab k 0,975) bis auf
   0,09-0,11 m rms gleich (ohne Versatz 0,7-0,8 m); 2. Segment Foto 59 Grad, Laser 60 Grad.
 - Die ROHE dichte Wolke ist so breit wie der Fotozug (volle Breite z 40: Foto 8,86/8,74 m, Wolke 8,98/8,71 m, Laser 7,7/7,1 m). "Wolke und Laser einig" war
   zirkulaer: die Scheiben in dach_profil.json sind schon von dach_profil_wolke.dom1_veto gekappt (Rohwerte stehen in dom1_veto.eingriffe 'wolke_m').
 - Fotos: Veto-Zug Restfehler Median 0,22 -> 0,44 m; Fernfotos (> 40 m, sehen die Dachmitte) sehen ihn 0,9-1,0 m zu schmal, Nahfotos (Traufe verdeckt) gleich.
 - Mit Traufring UND Fuss aus den Fotos fest kann ein Zug mit <= 3 Segmenten einen Hoehenversatz nur durch Umformen erfuellen (Knick nach innen/oben,
   unten flach, oben steiler) = Hoehenfeld als Gestalt.
REGEL (Laser nur Veto, Gestalt aus Fotokanten): ein Veto-Zug gilt nur, wenn die guten Fotos ihn nicht ablehnen - je Foto Restfehler Veto-Zug minus Fotozug
(knoten_fehler, gleiche Rechnung wie foto_segmente); schlechter = mehr als das Kantenrauschen DIESES Fotos (gewinn_m, sonst SEG_GEWINN_M). Abgelehnt, wenn
>= MIN_FOTOS Fotos schlechter sehen und das >= SEG_KONSENS der unterscheidenden Fotos (schlechter + besser) sind. Dann bleibt der Fotozug, Beleg WIDERSPRUCH +
rahmen_versatz (Hinweis an Hoehen-/Massstab-Tor: ein Rahmenfehler wird dort behoben, nicht durch Umformen eines Bauteils).
Test: tools/test_dach_veto_fototor.py.
"""
import os as _os
if __name__ == "__main__": _os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # 03.12.2026 (Befund LZ1/KET37/KET38): OpenBLAS startet sonst 28 Faeden, die nach jedem
#   kleinen BLAS-Aufruf spinnen (freiraum_tor: CPU 731 -> 57 s, Wand 82 -> 72 s, JSON bitgleich) - die GPU-Wache sah "viele Kerne ohne GPU". Vor numpy setzen.
import os, sys, numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import dachflaeche_aus_umriss as DU


def knoten_fehler(maske, proj, A, C, eave, fuss, z_f, unterbau, hz, kn, zz=None):
    """Restfehler EINES Fotos (m) fuer den Polygonzug kn - dieselbe Rechnung wie die innere Fehlerfunktion von DU.foto_segmente (gerenderte Hypothese:
    Dachflaeche an den Knoten + Aufsatz + Unterbau, gleichmaessiger Maskenrand bis SEG_RAND_M heraus, Ausreisser bei 1,5 m gedeckelt).
    zz: Vergleichshoehen (Standard z_t + 0,3 .. z_f + 0,8). -> Mittel |Rest| oder inf (< 70 % der Hoehen gerendert)."""
    if zz is None: zz = np.array([z for z in hz if kn[0][1] + 0.3 <= z <= z_f + 0.8])
    if len(zz) == 0: return np.inf
    hs = DU.breite_messen(DU.hypothese_maske(maske.shape, proj, DU.ringe_knoten(eave, fuss, kn), list(unterbau) + [DU.aufsatz(fuss[0], fuss[1], z_f)]), proj, A, zz, C)
    d_ = np.array([hz[round(float(z), 2)] - hs[round(float(z), 2)] for z in zz if round(float(z), 2) in hs])
    if len(d_) < 0.7 * len(zz): return np.inf
    b_ = float(np.clip(np.median(d_), -DU.SEG_RAND_M, DU.SEG_RAND_M))
    return float(np.mean(np.minimum(np.abs(d_ - b_), 1.5)))


def veto_foto_tor(kn_foto, kn_veto, fotos, A, eave, fuss, z_f, unterbau):
    """fotos: Liste (name, maske, proj, C, hz, gewinn_m | None). -> dict(abgelehnt, fotos, schlechter, besser, gleich, median_delta_m, je_foto, grund)."""
    je = []; auf = []
    for nm, mk, pj, C, hz, g in fotos:
        zz = np.array([z for z in hz if kn_foto[0][1] + 0.3 <= z <= z_f + 0.8])
        auf += [(mk, pj, A, C, eave, fuss, z_f, unterbau, hz, kn, zz) for kn in (kn_foto, kn_veto)]
    ff = DU.je_foto_parallel(knoten_fehler, auf)        # 30.11.2026 (Befund LZ1): je Foto und Zug parallel, bitgleich
    for i, (nm, mk, pj, C, hz, g) in enumerate(fotos):
        f0, f1 = ff[2 * i], ff[2 * i + 1]
        if not (np.isfinite(f0) and np.isfinite(f1)): continue
        je.append((nm, f1 - f0, DU.SEG_GEWINN_M if g is None else float(g), f0, f1))
    s = sum(1 for q in je if q[1] > q[2]); b = sum(1 for q in je if q[1] < -q[2]); n = len(je)
    ab = bool(s >= DU.MIN_FOTOS and s > b and s >= DU.SEG_KONSENS * (s + b))
    out = dict(abgelehnt=ab, fotos=n, schlechter=s, besser=b, gleich=n - s - b, median_delta_m=round(float(np.median([q[1] for q in je])), 3) if je else None,
               fehler_foto_median_m=round(float(np.median([q[3] for q in je])), 3) if je else None, fehler_veto_median_m=round(float(np.median([q[4] for q in je])), 3) if je else None,
               je_foto=[dict(foto=q[0], delta_m=round(q[1], 3), grenze_m=round(q[2], 3)) for q in je],
               regel=f"abgelehnt, wenn >= {DU.MIN_FOTOS} gute Fotos den Veto-Zug um mehr als ihr Kantenrauschen schlechter sehen und das >= {DU.SEG_KONSENS:.0%} der unterscheidenden Fotos sind")
    out["grund"] = (f"Fotos lehnen den Veto-Zug ab: {s} schlechter / {b} besser / {n - s - b} gleich (Restfehler Median {out['fehler_foto_median_m']} -> {out['fehler_veto_median_m']} m)"
                    if ab else f"Fotos lehnen den Veto-Zug nicht ab: {s} schlechter / {b} besser / {n - s - b} gleich")
    return out


def rahmen_versatz(kn, eave, fuss, iso, z_lo, z_hi, tol=None, dz_max=3.0, schritt=0.02):
    """Hoehenversatz dz, um den der Fotozug bei GLEICHER Gestalt ueber dem Laser liegt (Fotoflaeche in z + dz gegen Laser-Isolinie in z). Verglichen wird die VOLLE
    Breite je Achse (-d/+d bzw. -n/+n gemittelt: ein waagrechter Lageversatz faellt heraus); Laserhoehen auf einem Plateau (Klemmung 'nach oben nicht breiter',
    Laterne) zaehlen nicht. gleiche_gestalt: Rest <= tol (Vetogrenze aus den Laserdaten, sonst DU.VETO_TOL) und <= halber Rest ohne Versatz.
    -> dict(dz_m, rms_m, rms_ohne_m, hoehen, k_hinweis, gleiche_gestalt, text) | None (zu wenig Hoehen). Nur Befund, aendert nichts."""
    sa = DU.seiten_abstaende(eave, fuss); zk = sorted(iso); t_von_z = lambda z: np.interp(z, [q[1] for q in kn], [q[0] for q in kn], left=np.nan, right=np.nan)
    def L(z, j):
        zz = min(zk, key=lambda q: abs(q - z)); v = iso[zz][j] if abs(zz - z) < 0.06 else None; return np.nan if v is None else float(v)
    pr = []
    for z in zk:
        if not (z_lo - 1e-6 <= z <= z_hi + 1e-6): continue
        for a, b in ((0, 1), (2, 3)):
            la, lb, la0, lb0 = L(z, a), L(z, b), L(z - 0.5, a), L(z - 0.5, b)
            if np.isfinite([la, lb, la0, lb0]).all() and abs(la - la0) > 0.05 and abs(lb - lb0) > 0.05: pr.append((z, a, b, 0.5 * (la + lb)))
    if len(pr) < 8: return None
    def rest(dz):
        r = []
        for z, a, b, l_ in pr:
            t = t_von_z(z + dz)
            if np.isfinite(t): r.append(0.5 * ((sa[a][0] + t * (sa[a][1] - sa[a][0])) + (sa[b][0] + t * (sa[b][1] - sa[b][0]))) - l_)
        return np.array(r)
    r0 = rest(0.0); best = None
    for dz in np.arange(-dz_max, dz_max + 1e-9, schritt):
        r = rest(dz)
        if len(r) >= max(8, 0.7 * len(pr)):
            q = float(np.sqrt(np.mean(r ** 2)))
            if best is None or q < best[0]: best = (q, float(dz), len(r))
    if best is None: return None
    zm = float(np.median([p[0] for p in pr])); k_ = zm / (zm + best[1]); r0q = float(np.sqrt(np.mean(r0 ** 2))) if len(r0) else float("nan")
    gl = bool(best[0] <= (DU.VETO_TOL if tol is None else tol) and best[0] <= 0.5 * r0q)
    tx = (f"Fotozug = Laserform nach Hoehenversatz {best[1]:+.2f} m (Rest {best[0]:.2f} m rms, ohne {r0q:.2f} m; bei z {zm:.1f} entspricht das Massstab k {k_:.3f}) - "
          f"Rahmen/Hoehe pruefen (tools/massstab_hoehe_tor.py), nicht die Dachform" if gl else
          f"kein reiner Hoehenversatz: bester Versatz {best[1]:+.2f} m laesst {best[0]:.2f} m rms (ohne {r0q:.2f} m) - Form weicht vom Laser ab")
    return dict(dz_m=round(best[1], 2), rms_m=round(best[0], 3), rms_ohne_m=round(r0q, 3) if len(r0) else None, hoehen=best[2], k_hinweis=round(k_, 4), gleiche_gestalt=gl, text=tx)


def foto_tor_anwenden(V, SG, eave, fuss, z_t, z_f, fotos, unterbau):
    """Block dom1_veto V (aus DU.veto_block) um Foto-Tor und Rahmenbefund ergaenzen (an Ort und Stelle). SG = Block 'segmente' (Fotozug). Der Veto-Zug wird mit
    DU.knoten_dom1_veto aus denselben Isolinien neu bestimmt (deterministisch, wie bauteile.flaeche_aus_foto). -> V."""
    VK = V.get("knoten")
    if not (V.get("aktiv") and isinstance(VK, dict) and SG.get("gueltig") and SG.get("knoten")): return V
    iso = {round(float(q[0]), 2): q[1:5] for q in V.get("isolinien") or []}
    kn_f = [(0.0, z_t)] + [(float(t), float(z)) for t, z in SG["knoten"][1:-1]] + [(1.0, z_f)]
    kv, _ = DU.knoten_dom1_veto(kn_f, eave, fuss, iso)
    if VK.get("foto_minus_laser_median_m") is not None or kv:
        rv = rahmen_versatz(kn_f, eave, fuss, iso, VK.get("z_ab", z_t), z_f, tol=VK.get("tol_m"))
        if rv: VK["rahmen_versatz"] = rv
    if kv and fotos:
        ft = veto_foto_tor(kn_f, kv, fotos, fuss[0], eave, fuss, z_f, unterbau or []); VK["foto_tor"] = ft
        if ft["abgelehnt"]:
            VK.update(angewandt=False, knoten_veto_abgelehnt=kv, grund=f"WIDERSPRUCH Foto gegen Laser - {ft['grund']}; Fotozug bleibt"
                      + (f"; {VK['rahmen_versatz']['text']}" if VK.get("rahmen_versatz") else ""))
        V["quelle"] = str(V.get("quelle", "")) + "; Foto-Tor tools/dach_veto_fototor.py (bauteile.flaeche_aus_foto baut den Fotozug bei knoten.foto_tor.abgelehnt)"
        print(f"DOM1-VETO FOTO-TOR: {ft['grund']}" + (" -> Fotozug bleibt (WIDERSPRUCH)" if ft["abgelehnt"] else " -> Veto-Zug gilt"))
    if VK.get("rahmen_versatz"): print(f"DOM1 RAHMEN-BEFUND: {VK['rahmen_versatz']['text']}")
    return V


def main(argv=None):
    """Kettenstufe bauplan_dachflaeche_foto: fuehrt dachflaeche_aus_umriss.main (gleiche Argumente, gleiche Ausgabe) aus und haengt das Foto-Tor an dessen veto_block.
    Die Foto-Daten (Masken, Projektion, Halbbreiten je gutem Foto, Unterbau) sind genau die, die main an segmente_block uebergibt - sie werden dort abgegriffen,
    nicht ein zweites Mal aufgebaut. DACH_VETO_OHNE_FOTOTOR=1: nur dachflaeche_aus_umriss (Vergleichslauf). rc wie dachflaeche_aus_umriss."""
    if os.environ.get("DACH_VETO_OHNE_FOTOTOR") == "1": return DU.main(argv)
    erf = {}; sb0, vb0 = DU.segmente_block, DU.veto_block
    def sb(je, sicht, A, eave, fuss, z_t, z_f, unterbau, n_max, k_max=DU.K_MAX):
        erf.update(sicht=sicht, unterbau=unterbau); return sb0(je, sicht, A, eave, fuss, z_t, z_f, unterbau, n_max, k_max=k_max)
    def vb(D, obj, eave, fuss, z_t, E, hoehe=None):
        out = vb0(D, obj, eave, fuss, z_t, E, hoehe=hoehe); V = out.get("dom1_veto"); SG = E.get("segmente") or {}
        if V and erf:
            fot = [(q["foto"], *erf["sicht"][q["foto"]], q.get("gewinn_m")) for q in SG.get("je_foto", []) if q.get("gut") and q["foto"] in erf["sicht"]]
            foto_tor_anwenden(V, SG, eave, fuss, z_t, float(E["z_fuss"]), fot, erf["unterbau"])
        return out
    DU.segmente_block, DU.veto_block = sb, vb
    try: return DU.main(argv)
    finally: DU.segmente_block, DU.veto_block = sb0, vb0


if __name__ == "__main__": sys.exit(main())
