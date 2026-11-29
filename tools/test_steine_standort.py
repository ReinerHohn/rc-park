#!/usr/bin/env python3
"""Test steine_aus_foto.py Fotowahl je STANDORT (23.11.2026, Schwabentor Sued w05/w07 "STRENG: kein Ergebnis (kein Gegenfoto)").
Befund: die Rangliste nahm die 12 Fotos mit der feinsten Aufloesung - am Schwabentor Sued 8 Aufnahmen EINER Serie (eigen__..113849-113907, ein Standort)
plus 4 Fotos mit falscher Kamera. Die richtigen Gegenfotos von anderen Standorten (eigen__..113836/113837_1 5,7 m daneben, einig 48-85 %,
commons_orig2__133, ..._1, TodorBozhinov_14) lagen auf Rang 13+ und wurden nie geprueft -> Paar-Probe ohne Partner -> --streng lieferte nichts.
Synthetisch: Quaderwand (wie tools/test_steine_paar.py), 14 Serienfotos von Standort A (nah, fein), Foto B von einem anderen Standort (weiter weg, grober,
also Rang 15). Erwartet mit --streng: Gegenfoto B, rc 0, Steine. Vorher: 'STRENG: kein Ergebnis (kein Gegenfoto)', rc 3.
Nur CPU (ohne --stl), < 20 s. Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_steine_standort.py (rc 0 = ok)"""
import sys, os, json, subprocess, shutil, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from pfade import temp_ordner
from test_steine_paar import textur, blick, foto
HIER = os.path.dirname(os.path.abspath(__file__))


def main():
    rng = np.random.default_rng(11); T, u, z, c = textur(rng); d = temp_ordner("steine_standort_"); od = os.path.join(d, "modelle", "obj"); mp = os.path.join(od, "messprotokoll"); fd = os.path.join(d, "fotos")
    os.makedirs(mp); os.makedirs(fd); json.dump(dict(fotos_dir="fotos", stl="-"), open(os.path.join(od, "objekt.json"), "w"))
    ziel = np.array([1.5, 0.0, 1.5]); f = 1000.0
    serie = [(f"A{k:02d}", (1.5 + rng.uniform(-0.15, 0.15), -5.8 + rng.uniform(-0.1, 0.1), 1.4 + rng.uniform(-0.05, 0.05))) for k in range(14)]   # eine Serie, ein Standort (< 0,08 x Abstand)
    # 29.11.2026 (8342b319f, Vertrag --streng = Hauptfoto + BESTAETIGT_STRENG=2 Gegenfotos ANDERER Standorte = Materialzone aus >= 3 Fotos): mit nur B
    # gab es fuer die Serie A nur EINEN anderen Standort -> streng richtig 'kein Ergebnis'. Darum zweiter fremder Standort C (auch grob, Rang 16).
    for name, C in serie + [("B", (5.0, -8.5, 1.6)), ("C", (-2.0, -8.5, 1.6))]:                                                                  # andere Standorte, weiter weg -> groeber -> Rang 15/16
        C = np.array(C); R = blick(C, ziel); b = np.clip(foto(T, u, z, c, C, R, f) + rng.normal(0, 4, (900, 900, 3)), 0, 255).astype(np.uint8)
        cv2.imwrite(os.path.join(fd, name + ".jpg"), b, [cv2.IMWRITE_JPEG_QUALITY, 92])
        json.dump(dict(kamera=dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=(-R @ C).tolist(), f_px=f, cx=450.0, cy=450.0, k1=0.0)), open(os.path.join(mp, f"K-{name}.json"), "w"))
    np.savez_compressed(os.path.join(od, "rel.npz"), rel=np.zeros((60, 60), np.float32), px=0.05, u0=0.0, z0=0.0, a=np.array([0.0, 0.0]), t=np.array([1.0, 0.0]), n=np.array([0.0, -1.0]),
                        trend_je_m=np.array([0.0, 0.0]), ebene_abstand_m=0.0, putz_niveau_m=0.0)

    def lauf(*extra):
        ap_ = os.path.join(d, "aus.npz")
        if os.path.exists(ap_): os.remove(ap_)
        r = subprocess.run([sys.executable, "-W", "ignore", "-I", os.path.join(HIER, "steine_aus_foto.py"), os.path.join(od, "rel.npz"), ap_, "-", "0", "-", "--foto", "auto", "--objekt", os.path.join(od, "objekt.json"),
                            "--feld", "0.1", "2.9", "0.1", "2.9", "--px", "0.03", "--nah", "0", "--streng", *extra], capture_output=True, text=True)
        st = int(np.load(ap_)["steine"]) if r.returncode == 0 and os.path.exists(ap_) else 0
        return r.returncode, r.stdout + r.stderr, st

    fe = []; ausgaben = []
    rc, o, st = lauf(); ausgaben.append(o)                                                            # 1. Hauptfall: B und C jenseits der 12 feinsten -> beide geprueft
    fe += [] if ("Gegenfoto B:" in o or "Gegenfoto C:" in o) else ["Gegenfoto nicht B/C (andere Standorte jenseits der 12 feinsten Fotos nie geprueft): " + " | ".join(l for l in o.splitlines() if "Gegenfoto" in l or l.startswith("STRENG"))[:400]]
    fe += [] if rc == 0 and st >= 20 else [f"keine Steine (rc {rc}): " + (o.strip().splitlines() or ["keine Ausgabe"])[-1][:200]]
    rc, o, st = lauf("--je_standort", "99"); ausgaben.append(o)                                       # 2. GEGENPROBE alter Fehler: Serie verdraengt B/C aus den 12 Kandidaten -> streng nichts
    fe += [] if rc != 0 and st == 0 else [f"GEGENPROBE --je_standort 99 (Serie verdraengt Gegenfotos) nicht rot: rc {rc}, {st} Steine"]
    for x in ("C.jpg",): os.remove(os.path.join(fd, x))
    os.remove(os.path.join(mp, "K-C.json"))
    rc, o, st = lauf(); ausgaben.append(o)                                                            # 3. GEGENPROBE Vertrag >= 3 Fotos: nur EIN anderer Standort (B) -> streng nichts
    fe += [] if rc != 0 and st == 0 and "nur 1 von 1 Gegenfotos einig" in o else [f"GEGENPROBE nur B (Hauptfoto + 1 = 2 Fotos) nicht rot oder ohne Grund: rc {rc}, {st} Steine"]
    if fe or os.environ.get("TEST_ZEIGEN"): print("\n----\n".join(ausgaben))
    shutil.rmtree(d, ignore_errors=True)
    print("\n".join("FEHLER " + x for x in fe) if fe else "steine_aus_foto Fotowahl je Standort ok"); return 1 if fe else 0


if __name__ == "__main__":
    sys.exit(main())
