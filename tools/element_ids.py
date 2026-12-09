#!/usr/bin/env python3
"""element_ids.py - ELEMENT-ID JE DREIECK aus den Bauschritten des Generators (09.12.2026, Planschritt S3, Befund AF1 / Klasse K3 abb12a28).
Verwandt: tools/abweichungsfinder.py (element_ids_laden, id_zuordnung, bauteil_beschriftung = alter Kasten-Weg), tools/endmodell_tor.py (zonen_ableiten),
  tools/abdeckung_bauteile.py, modelle/schwabentor-1122_gen.py (Schritte.merken in beleg), tools/test_abweichung_zuordnung.py.

Warum: der Abweichungsfinder beschriftete Flecken ueber Zonen-Kaesten (Befundmitte in Kasten, kleinste Messflaeche zuerst). Zonen ohne Lage
('grundriss_scheibe': eckquader, umgang, feinrelief) enthalten jeden Befund ihres Hoehenbands, Elemente ohne Zone (Uhr, Wand, Traufkasten) fehlen ganz -
Fleck 'Uhr Sued' hiess ortsteine_f01, die Nord-Galerie eckquader_z100-267 (Methoden-Review 05.12. W5: "fid ist vorhanden, aber das STL hat keine
Zuordnung Dreieck -> Element. Das ist eine Generatoraenderung").

Verfahren (generisch, ohne Namen/Orte):
  Generator  Schritte.merken(koerper, i) in beleg(): jedes Mal, wenn sich der Koerper seit dem letzten beleg() geaendert hat, wird sein Netz (m) als
             Bauschritt gespeichert; die folgenden beleg()-Eintraege (Index in elemente.json) gehoeren zu diesem Schritt. Am Ende
             Schritte.schreiben(<stl>.schritte.npz, Endkoerper). Form unveraendert (nur gelesen).
  Finder     flaechen_ids(mesh_m, schritte): je Dreieck des End-STL der Bauschritt, der seine Flaeche ERZEUGT hat = frueheste Stufe s, ab der der
             Dreiecks-Schwerpunkt ununterbrochen bis zum Endkoerper auf der Oberflaeche liegt (Embree-Strahl entlang der Normalen, +-EPS_M).
             Im Schritt mehrere Elemente -> das Element, dessen seite_name der Dreiecksnormalen entspricht (sonst das erste Bauteil des Schritts).
  Fleck      befund_bauteil(): Fleckpixel (3D-Punkte auf der Modelloberflaeche aus dem Render) -> Dreieck darunter -> Element; Mehrheit ueber alle
             Pixelproben aller Fotos. Punkte neben dem Modell (fehlt_umriss) -> naechstes Dreieck (Abstand im Ergebnis).
Grenzen: Schritte, die mehrere Elemente derselben Seite in einem Zug bauen (z. B. alle Fenster einer Fassade), liefern das erste davon + Kandidatenliste.
Quelle der Gestalt: unberuehrt (nur Beschriftung).
"""
import os, re, json
import numpy as np

EPS_M = 0.02        # B Dreieck liegt auf der Schritt-Oberflaeche, wenn sie <= EPS_M entlang der Normalen entfernt ist (Vereinfachung/Verschweissen im STL <= 7 mm)
MAX_PROBE = 400     # A hoechstens so viele Pixelproben je Befund fuer die Mehrheit (Rechenzeit)
NICHT_BAUTEIL = ("vorgang", "bericht")   # rolle: Arbeitsschritte (aushoehlen, Splitter) und reine Berichte sind kein Bauteil
FASSADE_W_M = 1.5   # B Dreieck gehoert zur Fassade, wenn <= so weit vor/hinter ihrer Ebene (Vorbau/Relief vor der Wand, Galerie-Ausladung ~1,4 m) und im u/z-Bereich
FASSADE_COS = 0.7   # B ... und die Normale <= 45 Grad von der Fassadennormalen abweicht
FASSADE_ID = re.compile(r"\b[fw](\d\d)\b")    # Fassaden-Kennung im Elementnamen (Generator-Konvention 'f00'/'w00' = Fassade 00)


class Schritte:
    """Generator-Seite: Bauschritte mitschreiben. Nur numpy + manifold3d (Generator-Umgebung)."""
    def __init__(self):
        self.letzter = None; self.netze = []; self.gruppen = []

    @staticmethod
    def aus_umgebung():
        return None if os.environ.get("ELEMENT_IDS", "1") == "0" else Schritte()

    def _netz(self, k):
        m = k.to_mesh(); return np.asarray(m.vert_properties)[:, :3].astype(np.float32), np.asarray(m.tri_verts).astype(np.int32)

    def merken(self, koerper, idx):
        if koerper is None: return
        if koerper is not self.letzter:
            try: V, F = self._netz(koerper)
            except Exception: return
            self.letzter = koerper; self.netze.append((V, F)); self.gruppen.append([])
        self.gruppen[-1].append(int(idx))

    def schreiben(self, pfad, koerper_ende):
        V, F = self._netz(koerper_ende); self.netze.append((V, F)); self.gruppen.append([])
        d = {"gruppen": np.asarray(json.dumps(self.gruppen))}
        for i, (V_, F_) in enumerate(self.netze): d[f"V{i}"] = V_; d[f"F{i}"] = F_
        np.savez_compressed(pfad, **d)
        return pfad


def sidecar(stl):
    p = stl + ".schritte.npz"
    return p if os.path.exists(p) else None


def laden(pfad):
    z = np.load(pfad, allow_pickle=False)
    gr = json.loads(str(z["gruppen"])); n = len(gr)
    return dict(gruppen=gr, netze=[(z[f"V{i}"].astype(np.float64), z[f"F{i}"].astype(np.int64)) for i in range(n)])


def _auf_flaeche(V, F, C, N, eps=EPS_M):
    """Bool je Punkt: Oberflaeche (V, F) liegt <= eps entlang der Normalen N (beide Richtungen)."""
    import trimesh
    try: from trimesh.ray.ray_pyembree import RayMeshIntersector
    except Exception: from trimesh.ray.ray_triangle import RayMeshIntersector
    m = trimesh.Trimesh(V, F, process=False, validate=False); ray = RayMeshIntersector(m)
    O = np.vstack([C + eps * N, C - eps * N]); D = np.vstack([-N, N])
    loc, ir, _ = ray.intersects_location(O, D, multiple_hits=False)
    ok = np.zeros(len(O), bool)
    if len(ir):
        dist = np.einsum("ij,ij->i", loc - O[ir], D[ir]); ok[ir[(dist >= -1e-6) & (dist <= 2 * eps)]] = True
    n = len(C); return ok[:n] | ok[n:]


def fassade_je_dreieck(C, N, fassaden):
    """Fassaden-Kennung (z. B. '00') je Dreieck aus fassaden.json (n, d, o, u, z, id): Normale ~ n, Schwerpunkt im u/z-Bereich, naechste Ebene; sonst ''."""
    out = np.full(len(C), "", object); best = np.full(len(C), np.inf)
    for f in fassaden or []:
        try:
            n = np.asarray(f["n"][:2], float); d = np.asarray(f["d"][:2], float); o = np.asarray(f["o"][:2], float); (u0, u1), (z0, z1) = f["u"], f["z"]
            m_ = re.search(r"(\d\d)", str(f.get("id") or "")); fid = m_.group(1) if m_ else None
        except Exception: continue
        if fid is None: continue
        q = C[:, :2] - o; u = q @ d; w = q @ n
        ok = ((N[:, :2] @ n) >= FASSADE_COS) & (u >= u0 - 0.5) & (u <= u1 + 0.5) & (C[:, 2] >= z0 - 0.5) & (C[:, 2] <= z1 + 0.5) & (np.abs(w) <= FASSADE_W_M) & (np.abs(w) < best)
        out[ok] = fid; best[ok] = np.abs(w[ok])
    return out


def flaechen_ids(mesh_m, sch, elemente, konv=None, fassaden=None, zonen=None):
    """Je Dreieck von mesh_m (Rahmen der Schritt-Netze, m): Schritt (int, -1 unbekannt) und Element-Index in elemente.json (-1).
    elemente = Liste aus elemente.json (fuer rolle/seite_name); fassaden = fassaden.json-Liste (Wahl im Schritt: Element derselben Fassade);
    zonen = {Element-Index: Funktion(C) -> bool je Punkt} (Zone des Elements, z. B. endmodell_tor.zonen_ableiten) - nur WAHL INNERHALB eines Bauschritts:
    Zone enthaelt das Dreieck > Element ohne Zone > Zone enthaelt es nicht (die Zone allein bestimmt nie das Bauteil)."""
    import fotokanten_tor as FK
    C = np.asarray(mesh_m.triangles_center, float); N = np.asarray(mesh_m.face_normals, float)
    S = len(sch["netze"]); da = np.zeros((S, len(C)), bool)
    for s, (V, F) in enumerate(sch["netze"]): da[s] = _auf_flaeche(V, F, C, N)
    schritt = np.full(len(C), -1, int); lauf = np.ones(len(C), bool)
    for s in range(S - 1, -1, -1):                                                   # trailing run: frueheste Stufe, ab der die Flaeche ununterbrochen da ist
        lauf &= da[s]; schritt[lauf] = s
    # Elementwahl je Schritt + Normalenseite
    seite = np.array([FK.seite_von(n_[0], n_[1], konv or {}) if np.hypot(n_[0], n_[1]) >= 0.5 else "oben" for n_ in N])
    el = np.full(len(C), -1, int); fas = fassade_je_dreieck(C, N, fassaden)
    fid_el = [(FASSADE_ID.search(str(e.get("element") or "")) or [None, None])[1] for e in elemente]
    gr = sch["gruppen"]
    for s in np.unique(schritt[schritt >= 0]):
        kand = [i for i in (gr[s] if s < len(gr) else []) if i < len(elemente) and (elemente[i].get("rolle") not in NICHT_BAUTEIL)]
        if not kand: continue                                                         # Arbeitsschritt (aushoehlen, Splitter, Endkoerper): unten vom Nachbarn
        m_ = schritt == s
        for fa in np.unique(fas[m_]):
            for sn in np.unique(seite[m_ & (fas == fa)]):
                k_ = ([i for i in kand if fa and fid_el[i] == fa] or [i for i in kand if elemente[i].get("seite_name") == sn]
                      or [i for i in kand if fid_el[i] is None] or kand)                # gleiche Fassade > gleiche Seite > ohne Fassade > irgendeins
                sel = np.flatnonzero(m_ & (fas == fa) & (seite == sn)); el[sel] = k_[0]
                if zonen and len(k_) > 1:                                              # Wahl im Schritt nach Zone: drin (0) > ohne Zone (1) > draussen (2)
                    rang = np.full((len(k_), len(sel)), 1)
                    for r_, i in enumerate(k_):
                        if i in zonen:
                            try: rang[r_] = np.where(np.asarray(zonen[i](C[sel]), bool), 0, 2)
                            except Exception: pass
                    el[sel] = np.asarray(k_)[np.argmin(rang, 0)]
    # Flaechen aus Arbeitsschritten (Hohlraum, durchgebrochene Laibung, Splitter-Rand): Element des naechsten beschrifteten Dreiecks (gleiche Normalenseite
    # zuerst) - der vorige Bauschritt waere falsch (09.12.: 2161 m2 Hohlraum hiessen sonst 'Umgang')
    los = el < 0
    if los.any() and (~los).any():
        from scipy.spatial import cKDTree
        for sn in np.unique(seite[los]):
            q = los & (seite == sn); b_ = (~los) & (seite == sn)
            if not b_.any(): b_ = ~los
            _, j = cKDTree(C[b_]).query(C[q]); el[q] = el[np.flatnonzero(b_)[j]]
    return schritt, el, seite


def befund_punkte(b):
    """Pixelproben eines Befunds (Modellrahmen): Teilpunkte des Teilflecks, sonst alle Fleckproben."""
    tp = b.get("_teilpunkte")
    if tp is not None and len(tp): P = np.asarray(tp, float)
    else:
        L = [x["P"] for x in b.get("_flecken") or [] if x.get("P") is not None and len(x["P"])]
        if not L: return None
        P = np.concatenate(L).astype(float)
    if len(P) > MAX_PROBE: P = P[np.random.default_rng(5).choice(len(P), MAX_PROBE, replace=False)]
    return P


def befund_bauteil(befunde, mesh_rahmen, el, elemente, seite_tri=None):
    """Je Befund Mehrheit der Element-IDs unter den Fleckpixeln. mesh_rahmen = Finder-Netz im Modellrahmen der Fleckpunkte (gleiche Dreiecksreihenfolge
    wie el). Schreibt bauteil, bauteil_id, bauteil_anteil, bauteil_abstand_m, bauteile (Kandidaten), bauteil_quelle='id_render', seite_normale.
    Rueckgabe: Zahl beschrifteter Befunde."""
    import trimesh
    n = 0
    for b in befunde:
        if b.get("art") == "ungeprueft": continue
        P = befund_punkte(b)
        if P is None: continue
        _, d_, tri = trimesh.proximity.closest_point(mesh_rahmen, P)
        e_ = el[tri]; ok = e_ >= 0
        if not ok.any():
            b["bauteil_vermerk"] = "id_render: kein Bauteil unter den Fleckpixeln"; continue
        ids, cnt = np.unique(e_[ok], return_counts=True); o = np.argsort(-cnt)
        i0 = int(ids[o[0]])
        b["bauteil_lage"] = b.get("bauteil")                                          # alte Kasten-Beschriftung bleibt zum Vergleich
        b["bauteil"] = str(elemente[i0].get("element"))[:120]; b["bauteil_id"] = i0
        b["bauteil_anteil"] = round(float(cnt[o[0]]) / int(ok.sum()), 2)
        b["bauteil_abstand_m"] = round(float(np.median(d_[e_ == i0])), 3)
        b["bauteile"] = [str(elemente[int(i)].get("element"))[:80] for i in ids[o][:4]]
        b["bauteil_quelle"] = "id_render"; b.pop("bauteil_vermerk", None)
        if seite_tri is not None:
            s_, c_ = np.unique(seite_tri[tri], return_counts=True); s_ = [(int(c), str(s)) for s, c in zip(s_, c_) if s != "oben"]
            if s_ and max(s_)[0] * 2 > len(tri): b["seite_normale"] = max(s_)[1]
        n += 1
    return n
