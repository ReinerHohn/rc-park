#!/usr/bin/env python3
"""test_strahl_gpu.py - Laufzeit-Port 05.12.2026 (LZ1: fenster_ortho_fein 'fotos' 77 s Embree auf der CPU, GPU 0 %): tools/strahl_gpu.py (Triton: Kachelliste +
Moeller-Trumbore) liefert den ersten Treffer je Sichtstrahl wie der Embree-Kern in fassade_ortho.erster_treffer.
  1. Synthetische Szene (Wandvierecke, DECKUNGSGLEICHE Doppel, kleine Zufallsdreiecke, ein Dreieck HINTER der Kamera, ein grosses Dreieck, das die Naheebene schneidet, Boden)
     und 300 000 Strahlen im Bildkegel + 2 000 Strahlen weit ausserhalb (Rueckfall: eine Kachel): gleiche Dreiecksnummer bei >= 99,99 % (Szene ohne Doppel), und dort, wo sie abweicht
     (Kante/Deckung), derselbe Ebenenabstand (das einzige, was fassade_ortho von der Nummer nutzt) bei >= 99,995 % aller Strahlen.
  2. Stuecke gleich Ganzes (Blockhalbierung in fassade_ortho darf das Ergebnis nicht aendern): Ebenenabstand je Strahl gleich.
  3. VRAM-Spitze < 300 MiB bei 1 Mio. Strahlen und 7500 Dreiecken (Schwabentor-Szene).
  4. beste_je_zelle (Sortierung + beste k je Zelle fuer fassade_ortho.verschmelzen, vorher np.lexsort((-G, I)) auf der CPU): 30 Fotos mit aufsteigenden Zellnummern, viele Gleichstaende
     der Guete und dieselbe Zelle in mehreren Fotos, k = 3: Auswahl (sel, Reihenfolge) und Zaehler GLEICH zur CPU, in jeder Blockgroesse (auch winzig), Speichermangel-Haken, leere Fotos.
  5. fassade_ortho ruft strahl_gpu (Schalter RCPARK_ORTHO_STRAHLEN_GPU, laute Rueckfallzeile) - Quelltextpruefung.
Ohne CUDA-Karte nur Punkt 5. rc 0 = gut."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FEHLER = []
def pruef(ok, txt):
    print(("    ok " if ok else "    FEHLER ") + txt)
    if not ok: FEHLER.append(txt)


def szene(r, n_klein=1500, dup=True):
    t = []
    for k in range(40):                                                                             # Wandvierecke (je 2 Dreiecke) + deckungsgleiche Doppel bei jedem 4.
        c = np.array([r.uniform(-30, 30), r.uniform(-8, 8), r.uniform(15, 80)]); a = r.normal(size=3) * 6; b = np.cross(a, r.normal(size=3)); b = b / np.linalg.norm(b) * 8
        q = [c, c + a, c + a + b, c + b]; t += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
        if dup and k % 4 == 0: t += [[q[0], q[1], q[2]]]
    t += (r.normal(size=(n_klein, 3, 3)) * 1.5 + np.c_[r.uniform(-40, 40, n_klein), r.uniform(-12, 12, n_klein), r.uniform(10, 90, n_klein)][:, None, :]).tolist()
    t += [[[-5, -5, -3], [5, -5, -4], [0, 5, -6]]]                                                    # hinter der Kamera
    t += [[[-200, -30, 3], [200, -30, 120], [0, 40, 60]]]                                             # grosses Dreieck: schneidet die Naheebene
    t += [[[-100, -2, 0], [100, -2, 0], [100, -2, 150]], [[-100, -2, 0], [100, -2, 150], [-100, -2, 150]]]    # Boden (2 Dreiecke, ueberlappungsfrei)
    return np.asarray(t, np.float64)


def strahlen(r, n, weit):
    d = r.normal(size=(n, 3)) * np.array([0.75, 0.55, 1.0]); d[:, 2] = np.abs(d[:, 2]) + 0.5
    if weit: d[:weit] = r.normal(size=(weit, 3))                                                    # auch seitlich/nach hinten
    return (d / np.linalg.norm(d, axis=1)[:, None])


def ebene(tri, C, d, q):
    """Ebenenabstand wie fassade_ortho (inf = kein Treffer)."""
    P0 = tri[:, 0]; nn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); l = np.linalg.norm(nn, axis=1); nn = nn / np.where(l > 0, l, 1)[:, None]
    out = np.full(len(d), np.inf); h = q >= 0; nen = (d[h] * nn[q[h]]).sum(1); out[h] = ((P0[q[h]] - C) * nn[q[h]]).sum(1) / np.where(np.abs(nen) < 1e-12, 1e-12, nen); return out


def main():
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fassade_ortho.py"), encoding="utf-8").read()
    pruef("import strahl_gpu as SG" in src and "RCPARK_ORTHO_STRAHLEN_GPU" in src and "Strahlen auf der GPU gescheitert" in src and "SG.beste_je_zelle" in src and "RCPARK_ORTHO_VERSCHMELZEN_GPU" in src and "einzelbild" in src,
          "fassade_ortho nutzt strahl_gpu (Strahlen, beste k je Zelle), Schalter RCPARK_ORTHO_STRAHLEN_GPU / RCPARK_ORTHO_VERSCHMELZEN_GPU, meldet den Rueckfall laut, Einzelbilder parallel")
    import torch
    if not torch.cuda.is_available():
        print("KEINE CUDA-Karte sichtbar - nur Punkt 5"); print("ROT: %d FEHLER" % len(FEHLER) if FEHLER else "alle Pruefungen bestanden"); return 1 if FEHLER else 0
    import strahl_gpu as SG
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import fassade_ortho as FO, trimesh
    r = np.random.default_rng(7); tri = szene(r); C = np.array([3.0, 1.0, 0.0]); d = strahlen(r, 300000, 2000)
    m = trimesh.Trimesh((tri - 0).reshape(-1, 3), np.arange(len(tri) * 3).reshape(-1, 3), process=False)
    RI = trimesh.ray.ray_pyembree.RayMeshIntersector if hasattr(trimesh.ray, "ray_pyembree") else trimesh.ray.ray_triangle.RayMeshIntersector
    ref = FO.erster_treffer(RI(m), C, d.astype(np.float32), roh=True).astype(np.int64)
    print("1. GPU gegen Embree (%d Dreiecke, %d Strahlen, %d weit)" % (len(tri), len(d), 2000))
    q = SG.erster_treffer(C, d.astype(np.float32), tri).cpu().numpy().astype(np.int64)
    pruef(int((ref >= 0).sum()) > 100000, f"Szene nicht leer ({int((ref >= 0).sum())} Treffer Embree)")
    pruef(float((q == ref).mean()) >= 0.99, f"gleiche Dreiecksnummer {100 * float((q == ref).mean()):.2f} % (>= 99 %; Rest = deckungsgleiche Doppel, die Nummer waehlt jeder Kern anders)")
    ea, eb = ebene(tri, C, d, ref), ebene(tri, C, d, q); schlecht = ~((ea == eb) | np.isclose(ea, eb, atol=2e-3, rtol=1e-5))
    pruef(float(schlecht.mean()) <= 5e-5, f"gleicher Ebenenabstand (verschieden bei {int(schlecht.sum())} von {len(d)} = {100 * float(schlecht.mean()):.4f} %, <= 0,005 %)")
    pruef(int(((q >= 0) != (ref >= 0)).sum()) <= 10, f"Treffer/Fehlschuss gleich bis auf {int(((q >= 0) != (ref >= 0)).sum())} Kantenstrahlen (<= 10)")
    tri_o = szene(np.random.default_rng(8), dup=False); m_o = trimesh.Trimesh(tri_o.reshape(-1, 3), np.arange(len(tri_o) * 3).reshape(-1, 3), process=False)
    ref_o = FO.erster_treffer(RI(m_o), C, d.astype(np.float32), roh=True).astype(np.int64); q_o = SG.erster_treffer(C, d.astype(np.float32), tri_o).cpu().numpy().astype(np.int64)
    pruef(float((q_o == ref_o).mean()) >= 0.9999, f"ohne Doppel: gleiche Dreiecksnummer {100 * float((q_o == ref_o).mean()):.4f} % (>= 99,99 %)")
    print("2. Stuecke = Ganzes")
    h = len(d) // 3; qs = np.concatenate([SG.erster_treffer(C, d[s:e].astype(np.float32), tri).cpu().numpy() for s, e in ((0, h), (h, 2 * h), (2 * h, len(d)))]).astype(np.int64)
    ec = ebene(tri, C, d, qs); schlecht2 = ~((ea == ec) | np.isclose(eb, ec, atol=2e-3, rtol=1e-5)) & ~(eb == ec)
    pruef(float(schlecht2.mean()) <= 5e-5, f"in 3 Stuecken gleicher Ebenenabstand (verschieden bei {int(schlecht2.sum())})")
    print("3. VRAM")
    t2 = np.concatenate([tri, r.normal(size=(7500 - len(tri), 3, 3)) * 2 + np.array([0, 0, 40.0])]); d2 = strahlen(r, 1_000_000, 0).astype(np.float32)
    torch.cuda.synchronize(); torch.cuda.reset_peak_memory_stats(); q2 = SG.erster_treffer(C, d2, t2); torch.cuda.synchronize(); sp = torch.cuda.max_memory_allocated() / 2 ** 20
    pruef(sp < 300, f"VRAM-Spitze {sp:.0f} MiB < 300 bei 1 Mio. Strahlen / 7500 Dreiecken"); pruef(int((q2 >= 0).sum()) > 0, "Treffer vorhanden")
    print("4. beste_je_zelle gegen np.lexsort")
    rb = np.random.default_rng(11); N = 5000; xs, gs = [], []
    for f in range(30):
        n = 0 if f == 7 else int(rb.integers(200, 3000)); xs.append(np.sort(rb.choice(N, n, replace=False)).astype(np.int32)); gs.append(rb.integers(0, 6, n).astype(np.float32) * 0.5 + 0.25)      # viele Gleichstaende
    I = np.concatenate(xs); G = np.concatenate(gs); o_ = np.lexsort((-G, I)); Is = I[o_]; st = np.r_[0, np.where(np.diff(Is))[0] + 1, len(Is)]
    rang = np.arange(len(Is), dtype=np.int32) - np.repeat(st[:-1].astype(np.int32), np.diff(st)); ref_sel = o_[rang < 3]; ref_cnt = np.zeros(N, np.int32); ref_cnt[Is[st[:-1]]] = np.diff(st)
    for B in (10 ** 7, 20000, 3000, 1):
        sel, cnt = SG.beste_je_zelle(xs, gs, N, 3, B)
        pruef(np.array_equal(sel, ref_sel) and np.array_equal(cnt, ref_cnt), f"Block {B}: Auswahl (Reihenfolge, Gleichstand = frueher aufgenommen) und Zaehler gleich ({len(sel)} Proben)")
    def oom(B): raise RuntimeError("CUDA out of memory (Test)")
    try: SG.beste_je_zelle(xs, gs, N, 3, 1000, vor=oom); pruef(False, "vor-Haken wird gerufen")
    except RuntimeError as ex: pruef("out of memory" in str(ex), "vor-Haken (Speichermangel-Test) wird je Block gerufen")
    try: SG.beste_je_zelle([np.array([5, 3], np.int32)], [np.ones(2, np.float32)], 10, 3, 100); pruef(False, "nicht aufsteigende Zellnummern erkannt")
    except ValueError: pruef(True, "nicht aufsteigende Zellnummern -> ValueError (Aufrufer: CPU, laut)")
    print("ROT: %d FEHLER" % len(FEHLER) if FEHLER else "alle Pruefungen bestanden"); return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
