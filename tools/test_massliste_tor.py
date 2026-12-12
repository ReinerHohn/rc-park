#!/usr/bin/env python3
"""Generisches Masslisten-Tor: echter Uhr-Befund rot->gruen plus Dachprobe."""
import json
import os
import sys
import tempfile
import copy

H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
import massliste_tor as T
import uhren_wandbild as U
import kurzkette as K

FEHLER = []


def pruef(ok, text):
    if not ok: FEHLER.append(text); print("FEHLER", text)


def main():
    f = os.path.join(H, "testdaten", "uhr_kette1211_f01.npz")
    neu = U.vektor_mass(f)
    M = neu["punkte"]["werte"]["zeiger.minute_r"]
    samples = M["je_foto_daten"]
    alt = T.pruefe_messung("zeiger.minute_r", "uhr:sued:0", 1.56, samples, "untergrenze", 0.0696, "fixture")
    frisch = T.pruefe_messung("zeiger.minute_r", "uhr:sued:0", neu["zeiger"]["minute_r"], samples, "untergrenze", 0.0696, "fixture")
    print("1 Uhr Minutenzeiger: altes Modell 1,56 m gegen Kettenfotos, neues Modell aus vektor_mass")
    pruef(alt["status"] == "rot" and alt["max"] >= 2.02, f"alt muss rot sein: {alt}")
    pruef(fresh := (frisch["status"] == "gruen" and abs(frisch["wert_modell"] - 2.04) < 0.02), f"neu muss gruen und ~2,04 m sein: {frisch}")
    pruef(M.get("art") == "untergrenze" and all("foto" in x for x in samples), "Uhr-Massart/Fotozuordnung fehlt")
    with tempfile.TemporaryDirectory(prefix="massliste_uhr_") as d:
        p = os.path.join(d, "uhren.json")
        old_v = copy.deepcopy(neu); old_v["zeiger"]["minute_r"] = 1.56
        json.dump({"f01": {"uhren": [{"vektor": old_v}]}}, open(p, "w"))
        old_list, _ = T.aus_uhr(p, 0.0696)
        minute_alt = next((x for x in old_list if x["mass"] == "zeiger.minute_r"), None)
        pruef(minute_alt and minute_alt["status"] == "rot", f"Uhr-Auditadapter muss alten Stand rot melden: {minute_alt}")
        json.dump({"f01": {"uhren": [{"vektor": neu}]}}, open(p, "w"))
        new_list, _ = T.aus_uhr(p, 0.0696)
        minute_neu = next((x for x in new_list if x["mass"] == "zeiger.minute_r"), None)
        pruef(minute_neu and minute_neu["status"] == "gruen", f"Uhr-Auditadapter muss c420-Fix gruen melden: {minute_neu}")

    print("1b Uneinige Fotos sind keine Messung (12.12.2026, Kurzkette 152822: Pfeillaenge Nord 'gruen' bei Toleranz 1,5 m = 285 % vom Mass, Mondradius +-0,42 m)")
    S = lambda ws: [dict(foto=f"f{i}", wert=w) for i, w in enumerate(ws)]
    un = T.pruefe_messung("zeiger.pfeil_l", "uhr:x:0", 0.9, S([0.2, 0.54, 0.55, 1.6]), "exakt", 0.0696, "fixture")
    pruef(un["status"] == "rot" and "uneinig" in un["grund"], f"Fotos uneinig (Toleranz > Druckmindestmass) -> rot 'uneinig', nicht gruen: {un['status']} {un['grund']}")
    ei = T.pruefe_messung("zeiger.pfeil_l", "uhr:x:0", 0.55, S([0.53, 0.54, 0.55, 0.56]), "exakt", 0.0696, "fixture")
    pruef(ei["status"] == "gruen", f"einige Fotos, Modell am Median -> gruen: {ei['status']} {ei['grund']}")
    za = T.pruefe_messung("zeiger.sonne_strahlen", "uhr:x:0", 12, S([8, 12, 12, 16]), "exakt", 0.0696, "fixture")
    pruef(za["status"] == "rot" and "uneinig" in za["grund"], f"Stueckzahl uneinig (Toleranz > 0,5 Stueck) -> rot: {za['status']} {za['grund']}")
    zg = T.pruefe_messung("zeiger.sonne_strahlen", "uhr:x:0", 12, S([12, 12, 12, 12]), "exakt", 0.0696, "fixture")
    pruef(zg["status"] == "gruen", f"Stueckzahl einig -> gruen: {zg['status']}")
    sy = T.pruefe_messung("dach:z", "dach:x:0", 38.0, S([37.9, 38.0, 38.1, 38.2]), "exakt", 0.0696, "fixture", unsicherheit_m=1.0)
    pruef(sy["status"] == "gruen", f"belegte systematische Unsicherheit (Traufecke) bleibt gueltige Toleranz: {sy['status']} {sy['grund']}")

    print("2 Dach-Ecken: identischer generischer Pruefer fuer exakte Punktkoordinaten")
    roof = {"ecken": [{"gueltig": True, "P": [1.0, 2.0, 3.0], "punkte_je_foto": [
        {"foto": "a", "P": [1.0, 2.0, 3.0]}, {"foto": "b", "P": [1.0, 2.0, 3.0]}, {"foto": "c", "P": [1.0, 2.0, 3.0]}]}]}
    with tempfile.TemporaryDirectory(prefix="massliste_tor_") as d:
        p = os.path.join(d, "dach.json"); json.dump(roof, open(p, "w"))
        ms, fehl = T.aus_dach(p, 0.0696)
        pruef(not fehl and len(ms) == 3 and all(m["status"] == "gruen" for m in ms), f"Dachprobe soll gruen sein: {ms}, {fehl}")
        roof["ecken"][0]["P"][0] = 1.1; json.dump(roof, open(p, "w"))
        ms, _ = T.aus_dach(p, 0.0696)
        pruef(ms[0]["status"] == "rot", f"Dachabweichung muss nach derselben Exaktregel rot sein: {ms[0]}")

    print("2b Traufecke: Ausgleichsebene -> z-Toleranz = Blickabhaengigkeit (Klasse: MAD zu eng)")
    ecke = {"gueltig": True, "P": [1.0, 2.0, 37.965], "punkte_je_foto": [
        {"foto": f, "P": [1.0, 2.0, z]} for f, z in (("a", 38.048), ("b", 38.050), ("c", 38.052))]}
    for angew, erwartet in ((True, "gruen"), (False, "rot")):
        with tempfile.TemporaryDirectory(prefix="massliste_tor_") as d:
            p = os.path.join(d, "dach.json")
            json.dump({"ecken": [ecke], "traufecken_ebene": {"angewandt": angew, "grenze_m": 0.105}}, open(p, "w"))
            ms, _ = T.aus_dach(p, 0.0696)
            z = next(m for m in ms if m["mass"] == "z")
            pruef(z["status"] == erwartet, f"Ebene angewandt={angew}: z muss {erwartet} sein: {z['status']} {z['grund']}")
            json.dump({"ecken": [ecke], "traufecken_ebene": {"angewandt": True, "grenze_m": 0.105}}, open(p, "w"))
            ecke2 = copy.deepcopy(ecke); ecke2["P"][2] = 37.80
            json.dump({"ecken": [ecke2], "traufecken_ebene": {"angewandt": True, "grenze_m": 0.105}}, open(p, "w"))
            ms, _ = T.aus_dach(p, 0.0696)
            pruef(next(m for m in ms if m["mass"] == "z")["status"] == "rot", "0,25 m Abweichung muss auch mit Ebene rot bleiben")

    print("3 Semantik: Längen-Untergrenze, Exaktmass, Fotozahl")
    pruef(T.pruefe_messung("laenge", "teil", 1.56, samples, "untergrenze", 0.0696, "probe")["status"] == "rot", "Untergrenze hat die gedeckte laengste Länge nicht gesperrt")
    pruef(T.pruefe_messung("zeitveraenderlicher_zeiger.laenge", "teil", 1.56, samples, "untergrenze", 0.0696, "probe")["status"] == "rot", "Zeitvariabilitaet darf Zeigerlaenge nicht ausnehmen")
    pruef(T.pruefe_messung("kurz", "teil", 1.0, samples[:2], "exakt", 0.0696, "probe")["status"] == "rot", "<3 Fotos muss rot sein")

    print("4 Kurzkette: Stufe wird ausgefuehrt und rote Massliste sperrt")
    with tempfile.TemporaryDirectory(prefix="massliste_kurz_") as d:
        obj = os.path.join(d, "modelle", "x"); au = os.path.join(obj, "audit"); os.makedirs(au)
        for n in ("uhren_auto.json", "dach_punkte.json"): json.dump({}, open(os.path.join(au, n), "w"))
        def fake(cmd, cwd):
            json.dump({"status": "rot", "geprueft": 1, "rot": 1}, open(cmd[cmd.index("--aus") + 1], "w")); return 3
        rot, info = K.massliste_tor_kurz({"R": d, "ziel": "x"}, lauf_fn=fake)
        pruef(bool(rot) and info["status"] == "rot", "Kurzkette muss rote Fotomassliste als rot melden")
    pruef(any(x[0] == "massliste_tor" for x in K.PRUEFSTUFEN), "Massliste-Tor fehlt in Kurzkette.PRUEFSTUFEN")
    print(f"test_massliste_tor: {len(FEHLER)} Fehler")
    return 1 if FEHLER else 0


if __name__ == "__main__": sys.exit(main())
