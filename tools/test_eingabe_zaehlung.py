#!/usr/bin/env python3
"""test_eingabe_zaehlung.py - Klasse STILLER EINGABEVERLUST (08.12.2026, TOR78 Kranz: kameras_laden verlor im Worktree still 893 von 1319 Kameras;
Messung Kurzkette 1208: dach_punkte 608 von 1286 Kameras ohne Himmelsmaske, neben_details 458 von 1351 ohne Bild, rund_aus_umriss 506 von 626
Kandidaten per top-120 weg - keine dieser Zahlen stand als Verlust im Lauf). Synthetisch, ohne GPU, < 5 s.
A) Hilfsmodul: kein Verlust -> still + gruen; 2 von 2 -> ROT; 1 von 40 -> nur gelb.
B) Attrappe, die STILL verliert (zaehlt nicht): das Tor darf daraus KEIN Gruen machen (rc 2 = kein Urteil).
C) Echte Ladestellen auf einem Objekt ohne Bilder/Masken: flaeche_ortho.kameras_laden, dach_punkte.kameras_laden, neben_details.kameras_laden
   tragen ihren Verlust in die JSON ein; Worktree-Fall (messprotokoll leer) ist ROT statt '0 von 0'.
D) Tor eingabe_verlust_tor: rc 1 mit Zeile 'EINGABEVERLUST ROT', --seit blendet alte Eintraege aus (rc 2)."""
import sys, os, json, tempfile, io, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eingabe_zaehlung as EZ, eingabe_verlust_tor as TOR

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

def still(f, *a, **k):
    err = io.StringIO()
    with contextlib.redirect_stderr(err): r = f(*a, **k)
    return r, err.getvalue()

K = dict(kamera=dict(rvec=[0, 0, 0], t=[0, 0, 5], cx=1000, cy=750, f_px=1500, bild=[2000, 1500], sfm_guete=dict(klasse="gut")))
NAMEN = ("eigen__a", "eigen__b", "eigen__c")

def baue(basis, mit_k=True):
    od = os.path.join(basis, "modelle", "obj"); os.makedirs(os.path.join(od, "messprotokoll"), exist_ok=True); os.makedirs(os.path.join(od, "audit"), exist_ok=True)
    json.dump(dict(fotos_dir="daten/obj/fotos"), open(os.path.join(od, "objekt.json"), "w"))
    if mit_k:
        for nr in NAMEN: json.dump(K, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
    return od

with tempfile.TemporaryDirectory() as T:
    os.environ.pop("RCPARK_EINGABE_ZAEHLUNG", None); os.environ.pop("RCPARK_HAUPTORDNER", None)
    print("A) Hilfsmodul")
    au = os.path.join(T, "a"); jp = os.path.join(au, EZ.DATEI)
    e, err = still(EZ.lade, ["x", "y"], ["x", "y"], "t.ohne", audit=au)
    pruef(not e["rot"] and err == "", f"kein Verlust: gruen und still ({err!r})")
    e, err = still(EZ.lade, ["x", "y"], [], "t.alles", audit=au, was="Kameras")
    pruef(e["rot"] and "2 von 2 Kameras" in err and "ROT" in err, f"2 von 2 weg -> ROT laut ({err.strip()[:90]!r})")
    e, err = still(EZ.lade, 40, 39, "t.wenig", audit=au)
    pruef(not e["rot"] and e["verlust"] == 1 and "1 von 40" in err, "1 von 40 -> gelb, nicht rot")
    d = json.load(open(jp)); pruef(set(d["stellen"]) == {"t.ohne", "t.alles", "t.wenig"}, f"JSON hat alle 3 Stellen ({sorted(d['stellen'])})")

    print("B) Attrappe verliert still -> Tor nicht gruen")
    def attrappe(namen): return [n for n in namen if n != "b"]          # wirft 'b' weg, zaehlt nicht
    attrappe(["a", "b"]); rc, z, _ = TOR.pruefen(os.path.join(T, "b", EZ.DATEI))
    pruef(rc == 2, f"ohne Zaehl-JSON: Tor rc 2 (kein Urteil), nicht 0 ({z[0][:80]})")

    print("C) echte Ladestellen, Objekt ohne Bilder/Masken")
    od = baue(os.path.join(T, "c")); objp = os.path.join(od, "objekt.json"); jc = os.path.join(od, "audit", EZ.DATEI)
    import flaeche_ortho as FO, dach_punkte as DP, neben_details as ND
    alt_root = FO.ROOT; FO.ROOT = os.path.join(T, "c")
    try: (_, cams), err = still(FO.kameras_laden, objp)
    finally: FO.ROOT = alt_root
    still(DP.kameras_laden, od, os.path.join(od, "audit", "himmel_cache"), log=lambda *a: None)
    still(ND.kameras_laden, od, os.path.join(T, "c", "daten", "obj", "fotos"))
    st = (json.load(open(jc)) if os.path.exists(jc) else {}).get("stellen", {})
    for n in ("flaeche_ortho.kameras_laden", "dach_punkte.kameras_laden", "neben_details.kameras_laden"):
        e = st.get(n) or {}
        pruef(e.get("rot") and e.get("erwartet") == 3 and e.get("gefunden") == 0, f"{n}: 3 von 3 verloren -> ROT in der JSON ({ {k: e.get(k) for k in ('erwartet', 'gefunden', 'rot')} })")
    pruef(len(cams) == 0 and "3 von 3" in err, "flaeche_ortho: Ergebnis unveraendert leer, Meldung mit Anzahl")
    odw = baue(os.path.join(T, "w"), mit_k=False); FO.ROOT = os.path.join(T, "w")
    try: _, err = still(FO.kameras_laden, os.path.join(odw, "objekt.json"))
    finally: FO.ROOT = alt_root
    e = json.load(open(os.path.join(odw, "audit", EZ.DATEI)))["stellen"].get("flaeche_ortho.kameras_laden", {}) if os.path.exists(os.path.join(odw, "audit", EZ.DATEI)) else {}
    pruef(e.get("rot") and "keine Kameras" in err, f"Worktree-Fall messprotokoll leer: ROT statt still 0 von 0 ({err.strip()[:80]!r})")

    print("D) Tor")
    rc, z, zus = TOR.pruefen(jc)
    pruef(rc == 1 and any(l.startswith("EINGABEVERLUST ROT flaeche_ortho.kameras_laden") for l in z), f"Tor rc 1 mit Zeile ({rc}, {zus.get('rot')} rot)")
    rc, z, _ = TOR.pruefen(jc, seit="2999-01-01 00:00:00")
    pruef(rc == 2, "--seit nach allen Eintraegen -> rc 2 (alte Eintraege zaehlen nicht)")
    rc, z, _ = TOR.pruefen(os.path.join(au, EZ.DATEI)); pruef(rc == 1, "Tor auf A-JSON: t.alles rot -> rc 1")

    print("E) neben_details liest bild_datei (Zusatzfotos, wie flaeche_ortho) - Kurzkette 1208: 426 von 458 fehlenden waeren ladbar")
    od = baue(os.path.join(T, "e")); zus_dir = os.path.join(T, "e", "handy"); os.makedirs(zus_dir); fd = os.path.join(T, "e", "daten", "obj", "fotos"); os.makedirs(fd)
    open(os.path.join(fd, "eigen__a.jpg"), "wb").write(b"x")                    # a: im fotos_dir; b: nur bild_datei; c: bild_datei zeigt ins Leere
    for nm, bd in (("eigen__b", os.path.join(zus_dir, "IMG_b.jpg")), ("eigen__c", os.path.join(zus_dir, "fehlt.jpg"))):
        k = json.loads(json.dumps(K)); k["kamera"]["bild_datei"] = bd; json.dump(k, open(os.path.join(od, "messprotokoll", f"K-{nm}.json"), "w"))
    open(os.path.join(zus_dir, "IMG_b.jpg"), "wb").write(b"x")
    out, err = still(ND.kameras_laden, od, fd)
    pruef(sorted(out) == ["eigen__a", "eigen__b"] and out["eigen__b"][1] == os.path.join(zus_dir, "IMG_b.jpg") and out["eigen__a"][1] == os.path.join(fd, "eigen__a.jpg"),
          f"bild_datei-Rueckfall: a aus fotos_dir, b aus bild_datei, c fehlt ({ {k: v[1] for k, v in out.items()} })")
    e = json.load(open(os.path.join(od, "audit", EZ.DATEI)))["stellen"]["neben_details.kameras_laden"]
    pruef(e["erwartet"] == 3 and e["gefunden"] == 2 and "eigen__c" in e["beispiele"], f"Zaehlung 2 von 3, c als Beispiel ({e['erwartet']}, {e['gefunden']}, {e['beispiele']})")

print("ERGEBNIS:","alle Pruefungen bestanden" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
