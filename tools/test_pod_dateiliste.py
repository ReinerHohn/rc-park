#!/usr/bin/env python3
"""test_pod_dateiliste.py - 03.12.2026 Befund Kaufhaus-Pod (zonen_fremd_0312): dateiliste.py lud <daten>/fassade/fassaden.json NICHT hoch. Die Datei steht im
Frische-Schluessel von zonen.json (dreiervergleich kz_/kz_rf) -> auf dem Pod Schluessel anders -> 'zonen.json: VERALTET -> neu', Fotos neu gewaehlt (12 von 1067,
gleich verteilt) -> keines davon hochgeladen -> alle 12 Fotos 'kein Foto in fotos_dir', Log nur '0 Teile beurteilt', Ergebnis '0 gemeinsame Fotos' (still).
Prueft ohne Pod: (1) fassaden.json des Datenordners steht in der Upload-Liste, wenn sie existiert; (2) pod_lauf.sh bricht ab, wenn die Vorstufe zonen.json NICHT
wiederverwendet (Pod bestimmt Zonen nie neu); (3) teil_fotoform nennt bei '0 Teile beurteilt' den Grund. Aufruf: python3 -I tools/test_pod_dateiliste.py  rc 0 = gruen."""
import os, sys, json, subprocess, tempfile
HIER = os.path.dirname(os.path.abspath(__file__))


def main():
    fehler = []
    with tempfile.TemporaryDirectory(dir="/media/oem/scan/rc-park_tmp" if os.path.isdir("/media/oem/scan/rc-park_tmp") else None) as td:
        od = os.path.join(td, "repo", "modelle", "obj_t"); os.makedirs(os.path.join(od, "messprotokoll"))
        fd = os.path.join(td, "fotos"); os.makedirs(fd); open(os.path.join(fd, "a1.jpg"), "wb").write(b"x")
        json.dump({"stl": "x.stl", "fotos_dir": fd}, open(os.path.join(od, "objekt.json"), "w"))
        json.dump({"kamera": {"f_px": 1000}}, open(os.path.join(od, "messprotokoll", "K-a1.json"), "w"))
        aus = os.path.join(td, "aus"); os.makedirs(aus); json.dump({"zonen": {"z1": {"geo": {}, "fotos": ["a1"]}}}, open(os.path.join(aus, "zonen.json"), "w"))
        dw = os.path.join(td, "daten"); fa = os.path.join(dw, "obj_t", "fassade", "fassaden.json"); os.makedirs(os.path.dirname(fa)); open(fa, "w").write("{}")
        stl = os.path.join(td, "x.stl"); open(stl, "wb").write(b"x")
        env = dict(os.environ, RCPARK_DATEN_WURZEL=dw)
        r = subprocess.run([sys.executable, "-I", os.path.join(HIER, "pod_mess", "dateiliste.py"), os.path.join(od, "objekt.json"), aus, HIER, stl],
                           capture_output=True, text=True, env=env)
        L = r.stdout.split("\n")
        if r.returncode != 0 and "Wolke" not in r.stderr: fehler.append(f"dateiliste rc {r.returncode}: {r.stderr.strip()[-200:]}")   # Standardwolke fehlt auf fremden Rechnern = ok
        if fa not in L: fehler.append(f"fassaden.json des Datenordners fehlt in der Upload-Liste ({len(L)} Eintraege) - Pod rechnet zonen.json neu")
        else: print("ok (1) fassaden.json in der Upload-Liste")
    pl = open(os.path.join(HIER, "pod_mess", "pod_lauf.sh")).read()
    if "zonen.json: wiederverwendet" not in pl: fehler.append("pod_lauf.sh prueft nicht, dass die Vorstufe zonen.json wiederverwendet (Pod darf Zonen/Fotosatz nie neu bestimmen)")
    else: print("ok (2) pod_lauf.sh verlangt 'zonen.json: wiederverwendet'")
    pd = open(os.path.join(HIER, "pod_dreiervergleich.sh")).read()   # (2b) 03.12. podverk: alter --werkzeug-Schnappschuss -> Pod ohne Messung bezahlt
    if '"$WERK/versuche/dreiervergleich_1128/dreiervergleich.py"' not in pd or "zu alt" not in pd: fehler.append("pod_dreiervergleich.sh prueft den --werkzeug-Stand nicht vor dem Pod-Anlegen")
    else: print("ok (2b) pod_dreiervergleich.sh lehnt zu alten --werkzeug-Stand vor dem Pod ab")
    dv = open(os.path.join(HIER, "versuche", "dreiervergleich_1128", "dreiervergleich.py")).read()   # (2c) 03.12. kombi_0312: Pruefsatz-Zonen aus heutigem Objektstand neu -> 6/12 weg
    if '"--zonen_fest"' not in dv or "wiederverwendet (fest" not in dv: fehler.append("dreiervergleich ohne --zonen_fest: Pruefsatz-Zonen werden aus dem heutigen Objektstand neu gebildet")
    else: print("ok (2c) dreiervergleich --zonen_fest nimmt Pruefsatz-Zonen unveraendert")
    tf = open(os.path.join(HIER, "teil_fotoform.py")).read()
    if "kein Teil sichtbar >= 200 px" not in tf or "isinstance(_g, str)" not in tf: fehler.append("teil_fotoform: '0 Teile beurteilt' ohne Grund (kein Foto / foto_diff fehlgeschlagen) - stiller Fehler")
    else: print("ok (3) teil_fotoform nennt den Grund bei 0 Teilen")
    pm = open(os.path.join(HIER, "pod_mess", "pod_messen.sh")).read()   # (4) lokal gesetzte Wolken-Verdeckung kommt auf dem Pod an (sonst misst der Pod still mit "an")
    if "_pod/wolke_verdeckung" not in pm or "RCPARK_WOLKE_VERDECKUNG=$WV" not in pl: fehler.append("RCPARK_WOLKE_VERDECKUNG wird nicht an den Pod weitergegeben")
    else: print("ok (4) RCPARK_WOLKE_VERDECKUNG wird an den Pod weitergegeben")
    if fehler:
        print("FEHLER Pod-Dateiliste:\n  " + "\n  ".join(fehler)); return 1
    print("OK Pod-Dateiliste: Frische-Eingaben der Zonen hochgeladen, Pod bestimmt Zonen nie neu, Grund bei 0 Teilen"); return 0


if __name__ == "__main__":
    sys.exit(main())
