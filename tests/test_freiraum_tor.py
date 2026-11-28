#!/usr/bin/env python3
"""test_freiraum_tor.py - fester synthetischer Test des FREIRAUM-/DURCHSCHAU-TORS je Bauteil (25.11.2026, tools/freiraum_tor.py; Befund Kette 1122zd: Fremdquader
am Vorbau, kein Tor meldet sie). CPU, ohne GPU, < 60 s. Werte sind Testgeometrie, kein Objektmass.
Szene: Gebaeudekasten, Erker vorn (echt), Pfosten vor der Wand (echt, im Modell FEHLEND); 24 Kameras im Bogen, Tiefenkarten per Strahl-Kasten-Schnitt + 0,3 % Rauschen.
  1 NULLKONTROLLE   korrektes Modell (Erker liegt auf der Tiefe) -> alle Zonen gruen, rc-Urteil gruen.
  2 ROTE PROBE A    Erker 0,5 m in den Freiraum verschoben -> Zone 'erker' ROT mit Anteil, Kameragruppen, Bild.
  3 ROTE PROBE B    Fremdquader unter dem Erker (in keiner Zone) -> 'ohne_zone@...' ROT; korrekte Zonen bleiben gruen.
  4 KEIN URTEIL     vertauschte Posen (Tiefenkarte von Kamera j mit Pose von Kamera j+12) -> KEIN URTEIL, keine rote Zeile.
  5 FEHLVOLUMEN     der fehlende Pfosten wird als Meldung gefunden (Lage), nicht gebaut; ohne Pfosten in den Karten keine Meldung dort.
  6 TAUSCHTEST      rote Zone traegt Block 'tauschtest' (Marge verdoppelt / Fusionstoleranz) im Format von tools/tauschtest.py.
  7 DATEIEBENE      colmap_kameras liest geschriebene cameras.bin/images.bin; main() mit synthetischem Objekt -> freiraum_tor.json, rc 7 bzw. 0.
  8 MERGE-SPERRE    freiraum_tor.json mit 'rot' -> merge_sperre.sh Exit 1 'FREIRAUM'; ohne -> kein Freiraum-Sperrgrund.
  9 VERDECKUNG      Verdecker vor dem Modell sind kein Widerspruch (Kameraguete).
  10 INNENFLAECHEN  verdeckte Innenflaechen (hohles Modell) zaehlen nicht; rote Probe Erker bleibt ROT."""
import sys, os, json, math, struct, subprocess, shutil, io, contextlib
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.dirname(HIER); TOOLS = os.path.join(R0, "tools"); sys.path.insert(0, TOOLS)
from pfade import temp_ordner
import freiraum_tor as FT

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

W, H = 160, 120; K = (140.0, 140.0, 80.0, 60.0)
HAUS = ([-4, -4, 0], [4, 4, 8]); ERKER = ([-1, -6, 3], [1, -4, 5]); PFOSTEN = ([2.4, -5.6, 0], [2.8, -5.2, 6])
ERKER_VERSCH = ([-1, -6.5, 3], [1, -4.5, 5]); FREMD = ([-1, -5.8, 1.0], [1, -4.4, 2.3])


def blick(C, ziel):
    f = np.asarray(ziel, float) - C; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); d = np.cross(f, r)
    return np.stack([r, d, f])                                                   # Zeilen = Kamera x (rechts), y (unten), z (vorn) in Welt -> R Welt->Kamera


def tiefe(C, R, kaesten):
    u, v = np.meshgrid(np.arange(W) + 0.0, np.arange(H) + 0.0); dc = np.stack([(u - K[2]) / K[0], (v - K[3]) / K[1], np.ones_like(u)], -1)
    dw = dc @ R; best = np.full((H, W), np.inf)                                  # Welt-Richtung mit Kamera-z = 1 -> t = z-Tiefe
    for lo, hi in kaesten:
        with np.errstate(divide="ignore", invalid="ignore"):
            t1 = (np.asarray(lo) - C) / dw; t2 = (np.asarray(hi) - C) / dw
        t1 = np.nan_to_num(t1, nan=-np.inf); t2 = np.nan_to_num(t2, nan=np.inf)
        tn = np.minimum(t1, t2).max(-1); tx = np.maximum(t1, t2).min(-1); hit = (tx >= np.maximum(tn, 0)) & (tn > 0); best[hit] = np.minimum(best[hit], tn[hit])
    best[~np.isfinite(best)] = 0; return best.astype(np.float32)


def kasten_dreiecke(lo, hi):
    x0, y0, z0 = lo; x1, y1, z1 = hi
    P = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], float)
    F = [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]]
    return P[np.array(F)]


def szene(echt, pose_tausch=0, seed=3):
    rng = np.random.default_rng(seed); kams = []
    for j, a in enumerate(np.radians(np.linspace(205, 335, 24))):
        C = np.array([16 * math.cos(a), 16 * math.sin(a), 3.0]); R = blick(C, [0, 0, 4]); dm = tiefe(C, R, echt)
        dm = np.where(dm > 0, dm * (1 + 0.003 * rng.standard_normal(dm.shape)), 0).astype(np.float32); kams.append((C, R, dm))
    out = []
    for j, (C, R, dm) in enumerate(kams):
        C2, R2, _ = kams[(j + pose_tausch) % len(kams)]
        out.append(dict(name=f"k{j:02d}.jpg", K=K, R=R2, t=-R2 @ C2, W=W, H=H, laden=(lambda dm=dm: dm), bild=None))
    return out


ZONEN = [("erker", dict(art="fassade", o=[0.0, -4.0], d=[1.0, 0.0], n=[0.0, -1.0], u0=-1.0, u1=1.0, z0=3.0, z1=5.0, w0=-0.3, w1=2.2)),
         ("wand", dict(art="fassade", o=[0.0, -4.0], d=[1.0, 0.0], n=[0.0, -1.0], u0=-4.0, u1=4.0, z0=0.0, z1=8.0, w0=-0.3, w1=0.3))]
ECHT = [HAUS, ERKER, PFOSTEN]


def lauf(modell, kams, aus=None):
    T = np.concatenate([kasten_dreiecke(*k) for k in modell]); M = FT.messen(T, ZONEN, kams, log=lambda *a: None); L, herl = FT.blockkante(ZONEN, M["abstand"])
    return M, FT.bewerten(M, ZONEN, kams, aus_dir=aus, L=L, herl=herl, bilder=aus is not None, log=lambda *a: None)


td = temp_ordner("freiraum_tor_")
K_ECHT = szene(ECHT)
print("1 NULLKONTROLLE (korrektes Modell)")
M0, B0 = lauf([HAUS, ERKER], K_ECHT)
pruef(B0["urteil"] == "gruen" and not B0["rot"], f"korrekt -> gruen ({B0['urteil']}, rot {B0['rot'][:2]})")
pruef(B0["zonen"]["erker"]["urteil"] == "gruen" and B0["zonen"]["erker"]["beobachtet"] > 50, f"Erker gruen, gesehen {B0['zonen']['erker']['beobachtet']} Proben, Anteil {B0['zonen']['erker']['anteil']}")
pruef(B0["kameras_gut"] >= 20 and B0["gruppen_gut"] >= 20, f"Kameraguete: {B0['kameras_gut']}/24 gut, {B0['gruppen_gut']} Gruppen")
pruef(B0["marge_median"] is not None and 0.009 <= B0["marge_median"] < 0.03, f"Marge aus der Kartenstreuung (0,3 % Rauschen): {B0['marge_median']}")

print("2 ROTE PROBE A (Erker 0,5 m in den Freiraum)")
MA, BA = lauf([HAUS, ERKER_VERSCH], K_ECHT, aus=td)
ea = BA["zonen"]["erker"]
pruef(ea["urteil"] == "ROT" and any(r.startswith("erker:") for r in BA["rot"]), f"Erker ROT, Anteil {ea['anteil']} > Grenze {ea['grenze']}, Gruppen {ea['gruppen_max']}")
pruef(BA["zonen"]["wand"]["urteil"] == "gruen", f"Wand bleibt gruen ({BA['zonen']['wand']['anteil']})")
pruef(os.path.exists(BA["bilder"].get("erker", "")), f"Bild der roten Zone: {BA['bilder'].get('erker')}")

print("3 ROTE PROBE B (Fremdquader ohne Zone)")
MB, BB = lauf([HAUS, ERKER, FREMD], K_ECHT, aus=td)
oz = [e for e in BB["ohne_zone"] if e["urteil"] == "ROT"]
pruef(len(oz) >= 1 and any(r.startswith("ohne_zone@") for r in BB["rot"]), f"Fremdquader -> ohne_zone ROT ({[e['name'] for e in oz]})")
if oz:
    m_ = np.array(oz[0]["mitte"]); pruef(abs(m_[0]) < 1.2 and -6.0 < m_[1] < -4.2 and 0.8 < m_[2] < 2.6, f"Lage des roten Volumens {m_.tolist()} im Fremdquader")
    pruef((oz[0].get("naechste_zone") or {}).get("zone") in ("erker", "wand"), f"naechste Zone genannt: {oz[0].get('naechste_zone')}")
pruef(BB["zonen"]["erker"]["urteil"] == "gruen", f"Erker selbst bleibt gruen ({BB['zonen']['erker']['anteil']})")

print("4 KEIN URTEIL (vertauschte Posen)")
MP, BP = lauf([HAUS, ERKER, FREMD], szene(ECHT, pose_tausch=12))
pruef(BP["urteil"] == "KEIN URTEIL" and not BP["rot"], f"vertauschte Posen -> {BP['urteil']} ({BP.get('kein_urteil', '')[:90]})")

print("5 FEHLENDES VOLUMEN (Pfosten fehlt im Modell)")
fv = B0["fehlvolumen"]; nahe = [e for e in fv if math.hypot(e["mitte"][0] - 2.6, e["mitte"][1] + 5.4) < 0.8]
pruef(len(nahe) >= 1 and nahe[0]["gruppen"] >= FT.MIN_GRUPPEN, f"Pfosten als Meldung gefunden: {[(e['mitte'], e['gruppen']) for e in fv][:3]}")
_, B0b = lauf([HAUS, ERKER], szene([HAUS, ERKER]))
pruef(not [e for e in B0b["fehlvolumen"] if math.hypot(e["mitte"][0] - 2.6, e["mitte"][1] + 5.4) < 1.5], f"ohne Pfosten keine Meldung dort ({len(B0b['fehlvolumen'])} Meldungen)")
pruef(B0["urteil"] == "gruen", "Fehlvolumen macht das Tor nicht rot (nur Meldung)")

print("6 TAUSCHTEST-Block")
tt = BA["tauschtest"].get("erker:anteil") or {}
pruef(tt.get("stufe") == "freiraum_tor" and set(tt.get("gegenproben", {})) == {"marge_doppelt", "marge_fusion"} and tt.get("status") in ("gruen", "rot", "warnung"),
      f"Gegenprobe der Marge: {tt.get('status')} {({k: v.get('wert') for k, v in (tt.get('gegenproben') or {}).items()})}")
import tauschtest as TT
st = [s for s in TT.MESS_STUFEN if s["stufe"] == "freiraum_tor"]
pruef(len(st) == 1 and st[0]["leser"] == "lies_block" and st[0]["datei"] == "audit/freiraum_tor.json", "tauschtest.MESS_STUFEN kennt freiraum_tor (lies_block)")
pruef(any(h.get("name") == "BLOCK_M" and not h.get("annahme") for h in BA["schwellen_herleitung"]), "Blockkante aus den Zonen hergeleitet (schwellen_herleitung)")

print("7 DATEIEBENE (cameras.bin/images.bin, main)")
od = os.path.join(td, "modelle", "probe"); dicht = os.path.join(td, "daten", "pipe", "dicht"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(od, "audit"))
os.makedirs(os.path.join(dicht, "sparse")); os.makedirs(os.path.join(dicht, "stereo", "depth_maps"))
with open(os.path.join(dicht, "sparse", "cameras.bin"), "wb") as f:
    f.write(struct.pack("<Q", 1) + struct.pack("<iIQQ", 1, 1, W, H) + struct.pack("<4d", *K))
def r_zu_q(R):
    w = math.sqrt(max(0, 1 + R[0, 0] + R[1, 1] + R[2, 2])) / 2
    if w > 1e-6: return [w, (R[2, 1] - R[1, 2]) / (4 * w), (R[0, 2] - R[2, 0]) / (4 * w), (R[1, 0] - R[0, 1]) / (4 * w)]
    i = int(np.argmax(np.diag(R))); q = [0.0] * 4; j, k = (i + 1) % 3, (i + 2) % 3; s = math.sqrt(1 + R[i, i] - R[j, j] - R[k, k]) * 2
    q[i + 1] = s / 4; q[0] = (R[k, j] - R[j, k]) / s; q[j + 1] = (R[j, i] + R[i, j]) / s; q[k + 1] = (R[k, i] + R[i, k]) / s; return q
def karte_schreiben(p, dm):
    open(p, "wb").write(f"{dm.shape[1]}&{dm.shape[0]}&1&".encode() + dm.astype("<f4").tobytes())
with open(os.path.join(dicht, "sparse", "images.bin"), "wb") as f:
    f.write(struct.pack("<Q", len(K_ECHT)))
    for i, k in enumerate(K_ECHT):
        f.write(struct.pack("<I", i + 1) + struct.pack("<4d", *r_zu_q(k["R"])) + struct.pack("<3d", *k["t"]) + struct.pack("<I", 1) + k["name"].encode() + b"\0" + struct.pack("<Q", 0))
        karte_schreiben(os.path.join(dicht, "stereo", "depth_maps", k["name"] + ".photometric.bin"), k["laden"]())
kk = FT.colmap_kameras(os.path.join(dicht, "sparse"))
pruef(len(kk) == 24 and np.allclose(kk["k05.jpg"]["R"], K_ECHT[5]["R"], atol=1e-9) and np.allclose(kk["k05.jpg"]["t"], K_ECHT[5]["t"]), "cameras.bin/images.bin gelesen (R, t gleich)")
json.dump(dict(transformation=dict(s=1.0, rvec=[0.0, 0.0, 0.0], t=[0.0, 0.0, 0.0])), open(os.path.join(od, "messprotokoll", "SFM-AUSRICHTUNG-probe.json"), "w"))
def stl_mm(Tm, p):
    V = (Tm / 0.087).astype("<f4"); A = np.zeros(len(V), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])); A["v"] = V
    open(p, "wb").write(b"\0" * 80 + np.uint32(len(V)).tobytes() + A.tobytes())
stl = os.path.join(td, "probe_1-87.stl"); stl_mm(np.concatenate([kasten_dreiecke(*k) for k in (HAUS, ERKER, FREMD)]), stl)
json.dump(dict(stl=stl, stl_massstab=87, stl_einheit_mm=True), open(os.path.join(od, "objekt.json"), "w"))
os.makedirs(os.path.join(od, "bestand")); json.dump(dict(zonen={z: dict(geo=g) for z, g in ZONEN}), open(os.path.join(od, "bestand", "bestand.json"), "w"))
out = io.StringIO()
with contextlib.redirect_stdout(out): rc = FT.main([os.path.join(od, "objekt.json"), "--daten", os.path.join(td, "daten"), "--stl", stl])
J = json.load(open(os.path.join(od, "audit", "freiraum_tor.json")))
pruef(rc == FT.RC_ROT and "FREIRAUM ROT: ohne_zone@" in out.getvalue() and J["rot"], f"main: rc {rc}, Zeile FREIRAUM ROT, Bericht rot {len(J['rot'])}")
stl_mm(np.concatenate([kasten_dreiecke(*k) for k in (HAUS, ERKER)]), stl)
with contextlib.redirect_stdout(io.StringIO()): rc0 = FT.main([os.path.join(od, "objekt.json"), "--daten", os.path.join(td, "daten"), "--stl", stl, "--ohne_bilder"])
pruef(rc0 == 0, f"main korrektes Modell: rc {rc0}")
with contextlib.redirect_stdout(io.StringIO()): rcf = FT.main([os.path.join(od, "objekt.json"), "--daten", os.path.join(td, "leer"), "--stl", stl])
pruef(rcf == FT.RC_KEIN, f"ohne dichte Rekonstruktion: KEIN URTEIL rc {rcf}")

print("8 MERGE-SPERRE")
wz = os.path.join(td, "mw"); os.makedirs(os.path.join(wz, "o", "audit"))
json.dump(dict(zeit="t", rot=["erker: 60 % durchschaut"]), open(os.path.join(wz, "o", "audit", "freiraum_tor.json"), "w"))
json.dump(dict(zeit="t", rueckschritt=[]), open(os.path.join(wz, "o", "audit", "bestand_tor.json"), "w"))
env = dict(os.environ, RCPARK_MERGE_SPERRE_WURZEL=wz)
r = subprocess.run(["bash", os.path.join(TOOLS, "merge_sperre.sh"), "o"], capture_output=True, text=True, env=env, cwd=R0)
pruef(r.returncode == 1 and "FREIRAUM" in r.stdout, f"rot -> merge_sperre Exit {r.returncode}: {[l for l in r.stdout.splitlines() if 'FREIRAUM' in l][:1]}")
json.dump(dict(zeit="t", rot=[]), open(os.path.join(wz, "o", "audit", "freiraum_tor.json"), "w"))
r = subprocess.run(["bash", os.path.join(TOOLS, "merge_sperre.sh"), "o"], capture_output=True, text=True, env=env, cwd=R0)
pruef("MERGE GESPERRT: " + os.path.join(wz, "o", "audit", "freiraum_tor.json") not in r.stdout and "freiraum_tor.json" in r.stdout, "ohne rot: kein Freiraum-Sperrgrund")

print("9 VERDECKUNG IST KEIN WIDERSPRUCH (Befund Schwabentor 1122zh..zl: 0/645 Kameras gut, 40 % der Sichten verdeckt, Median-kappa 0,40)")
def verdeckt(kams, anteil, seed=5):
    """Karten wie ECHT, aber ein Anteil der Flaeche liegt VOR dem Modell (Verdecker in 8-px-Flecken: Baum/Draht/Nachbarhaus, d x U(0,3..0,9)) - Posen bleiben richtig."""
    rng = np.random.default_rng(seed); out = []; B8 = 8
    for k in kams:
        dm = k["laden"]().copy(); grob = rng.random((H // B8 + 1, W // B8 + 1)) < anteil
        m = (dm > 0) & np.kron(grob, np.ones((B8, B8), bool))[:H, :W]; dm[m] *= rng.uniform(0.3, 0.9, int(m.sum())).astype(np.float32)
        out.append(dict(k, laden=(lambda dm=dm: dm)))
    return out
_, BV = lauf([HAUS, ERKER], verdeckt(K_ECHT, 0.6))
pruef(BV["gruppen_gut"] >= 20 and BV["urteil"] == "gruen", f"60 % verdeckt, Modell richtig -> Kameras gut {BV['kameras_gut']}/24, {BV['gruppen_gut']} Gruppen, Urteil {BV['urteil']}")
_, BVA = lauf([HAUS, ERKER_VERSCH], verdeckt(K_ECHT, 0.6))
pruef(BVA["zonen"].get("erker", {}).get("urteil") == "ROT", f"60 % verdeckt, Erker im Freiraum -> Erker {BVA['zonen'].get('erker', {}).get('urteil')}")
_, BVP = lauf([HAUS, ERKER], verdeckt(szene(ECHT, pose_tausch=12), 0.6))
pruef(BVP["urteil"] == "KEIN URTEIL" and not BVP["rot"], f"60 % verdeckt + vertauschte Posen -> {BVP['urteil']} (Verdeckung macht falsche Posen nicht gut)")

print("10 VERDECKTE INNENFLAECHEN ZAEHLEN NICHT (Befund Schwabentor 1122zl, 26.11.: Innendecke des hohlen Turms 'durchschaut' durch Fehltiefen auf Putz)")
def putzfleck(kams, x0=-1.5, x1=1.5, z0=5.0, z1=7.0, f=2.5):
    """Texturloser Putz: Kartenpixel, deren Treffpunkt auf der Vorderwand (y = -4) im Fleck liegt, zeigen die f-fache Tiefe (PatchMatch-Fehlwert)."""
    out = []
    for k in kams:
        dm = k["laden"]().copy(); u, v = np.meshgrid(np.arange(W) + 0.0, np.arange(H) + 0.0)
        Pw = (np.stack([(u - K[2]) / K[0] * dm, (v - K[3]) / K[1] * dm, dm], -1) - k["t"]) @ k["R"]
        m = (dm > 0) & (np.abs(Pw[..., 1] + 4) < 0.05) & (Pw[..., 0] > x0) & (Pw[..., 0] < x1) & (Pw[..., 2] > z0) & (Pw[..., 2] < z1)
        dm[m] *= f; out.append(dict(k, laden=(lambda dm=dm: dm)))
    return out
K_PUTZ = putzfleck(K_ECHT); INNEN = ([-3.7, -3.7, 0.3], [3.7, 3.7, 7.7])         # Innenkasten = Innenflaechen eines hohlen Modells (wie der hohle Turm)
_, BH = lauf([HAUS, ERKER, INNEN], K_PUTZ); _, BV0 = lauf([HAUS, ERKER], K_PUTZ)
pruef(not BH["ohne_zone"], f"hohles Modell: keine rote Stelle auf verdeckten Innenflaechen (vorher ohne_zone@x2.4y1.7z7.8 = Innendecke): {[e['name'] for e in BH['ohne_zone']]}")
pruef(BH["zonen"]["wand"]["urteil"] == BV0["zonen"]["wand"]["urteil"], f"Urteil der Wand mit/ohne Innenflaechen gleich ({BH['zonen']['wand']['urteil']} / {BV0['zonen']['wand']['urteil']}; der Putzfleck selbst bleibt sichtbar)")
_, BHE = lauf([HAUS, ERKER_VERSCH, INNEN], K_PUTZ)
pruef(BHE["urteil"] == "ROT" and (BHE["zonen"]["erker"]["urteil"] == "ROT" or any(e["name"].startswith("ohne_zone@") and e["mitte"][1] < -4.4 for e in BHE["ohne_zone"])),
      f"rote Probe: hohles Modell mit Erker 0,5 m im Freiraum bleibt ROT ({[r[:40] for r in BHE['rot']]})")

print(f"\n{len(FEHLER)} Fehler" + ("" if not FEHLER else ": " + "; ".join(FEHLER)))
sys.exit(1 if FEHLER else 0)
