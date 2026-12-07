#!/usr/bin/env python3
"""test_uhr_gestalt_quelle.py - UHR-VEKTOR (07.12.2026): das Vektor-Zifferblatt traegt die Foto-Messung seiner Masse als gestalt_quelle (synthetisch, CPU, < 15 s).
WARUM: BAUWEISE-Bilanz Lauf main1206d zaehlte beide Turmuhren (#127 f00, #128 f01) als 'katalog' ("ohne gueltige gestalt_quelle, Herkunft 'baukasten'"),
obwohl die Kette sie als VEKTOR-Baukasten mit Fotomassen baut (uhren_wandbild.punkte_mass: Zeichenmaske je Foto, Median/MAD). Ursachen:
  (1) niemand schrieb das Feld - nur der optionale foto_suche-Umriss (MIT_FOTO_SUCHE_UEBERNAHME, Standard aus) haette es gesetzt;
  (2) Uhr Sued f01: nur 2 von 5 Fotos 'gut' - das scharfe Foto od_08 fiel mit Ziffernring-IoU 0,497 (ohne Lagetoleranz, 1-2 cm Restversatz nach ECC)
      unter 0,5 -> Formfamilie aus >= 3 Fotos unmoeglich;
  (3) Strahlenzahl der Sonne: bei Gleichstand (13/9/6) nahm np.argmax den kleinsten Wert; 3 uneinige Fotos (Sonne 0,27/0,19/0,11) gaben den Median.
Teile:
  A >= 3 gute Fotos, Ziffernband aus >= 3 Fotos -> gestalt_quelle 'uhr_punkte' gueltig; Beleg aus bauteile.uhren_aus_json -> bauweise_bilanz 'vektor_fotomass'
  B nur 2 gute Fotos -> keine gestalt_quelle (Grund genannt), Beleg bleibt 'katalog' und der Hinweis nennt den Grund (nie still)
  C Ziffernband nur aus 2 Fotos (Kernmass) -> keine gestalt_quelle; gute Fotos nicht Mehrheit der sehenden -> keine
  D Raster-Variante bekommt die Vektor-gestalt_quelle nicht (gebaut wird das Hoehenfeld, nicht der Vektor)
  E punkte_mass: um 2 cm versetzte Zeichenmaske bleibt 'gut' (IoU mit Lagetoleranz d_min/2), zerfallene Maske (nur Rauschen) wird verworfen
  G uneinige Fotos (MAD > max(d_min/2, UHR_MEHRHEIT_REL x Wert)) -> keine Mehrheit, Gestaltfoto
  F haeufigster: eindeutige Mehrheit -> Wert, Gleichstand -> Median (nie der kleinste), < 3 Fotos -> None (Gestaltfoto bleibt)
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_uhr_gestalt_quelle.py (tools/py waehlt die Umgebung). rc 0 = gruen.
Verwandt: tools/test_uhr_ein_mass.py (Teil D: foto_suche-gestalt_quelle), tools/test_uhr_variante.py (Vektor-Baukasten, punkte_mass).
"""
import os, sys, json
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ.setdefault("SCALE", "87"); os.environ.setdefault("MINMM", "0.8")
import uhren_wandbild as UW, bauweise_bilanz as BB, gestalt_quelle as GQ, bauteile as BT
import test_uhr_ein_mass as TE, test_uhr_variante as TV
from pfade import temp_ordner

F = 0


def pruef(ok, t):
    global F
    print(("OK     " if ok else "FEHLER ") + t); F += 0 if ok else 1


def punkte(n_gut, n_seh, n_kern=None):
    """Beleg wie punkte_mass: n_gut gute von n_seh Fotos, Ziffernband aus n_kern Fotos."""
    n_kern = n_gut if n_kern is None else n_kern
    w = {"ziffer.r0": dict(wert=1.66, n=n_kern), "ziffer.r1": dict(wert=2.42, n=n_kern), "ziffer.b": dict(wert=0.08, n=n_gut),
         "zeiger.minute_r": dict(wert=None, n=1, grund="zu_wenig"), "mond.r": dict(wert=0.3, n=2, grund="zu_wenig; Gestaltfoto")}
    return dict(fotos_gut=[dict(foto=i, deckung=0.95, iou=0.8) for i in range(n_gut)],
                fotos_verworfen=[dict(foto=i, deckung=0.95, iou=0.1) for i in range(n_gut, n_seh)], werte=w)


def beleg(d, variante, V, fotos, n_gut):
    """uhren_auto.json wie die Kette (zifferblaetter: gestalt_quelle_vektor) -> bauteile.uhren_aus_json -> Uhr-Beleg."""
    p = TE.masse(d, 5.0, 2.5, variante=variante)
    J = json.load(open(p)); U = J["f00"]["uhren"][0]; U["vektor"] = dict(TE.vektor(2.5), punkte=punkte(n_gut, len(fotos)))
    gq, g = UW.gestalt_quelle_vektor(U["vektor"], fotos)
    if gq: U["gestalt_quelle_vektor"] = gq
    else: U["gestalt_quelle_vektor_fehlt"] = g
    json.dump(J, open(p, "w"))
    _, B = BT.uhren_aus_json(BT.M(), p)
    return [b for b in B if "Uhr" in str(b.get("element"))][0]


def main():
    d0 = temp_ordner("test_uhr_gq_")
    os.environ.pop("UHR_VARIANTE", None); os.environ.pop("OHNE_ZIFFERBLATT", None)
    fotos5 = ["a", "b", "c", "d", "e"]
    print("A >= 3 gute Fotos -> vektor_fotomass")
    gq, g = UW.gestalt_quelle_vektor(dict(punkte=punkte(3, 5)), fotos5)
    pruef(gq is not None and GQ.gueltig(gq)[0] and gq.get("werkzeug") == "uhr_punkte" and gq.get("n_fotos") == 3 and gq.get("fotos") == ["a", "b", "c"],
          f"gestalt_quelle_vektor 3 von 5: {g}")
    pruef(gq is not None and "mond.r" in gq.get("masse_gestaltfoto", []) and "ziffer.r0" in gq.get("masse_fotos", []),
          "Masse ohne Mehrheit stehen offen in masse_gestaltfoto (mond.r), Ziffernband in masse_fotos")
    dA = os.path.join(d0, "a"); os.makedirs(dA); bA = beleg(dA, "vektor", None, fotos5, 3)
    kA = BB.klasse(bA)
    pruef(kA[0] == "vektor_fotomass" and bA.get("bauweise") == "vektor", f"Beleg Vektor-Uhr -> {kA} (soll vektor_fotomass; alt: katalog, Feld fehlte)")
    print("B nur 2 gute Fotos -> katalog, Grund im Hinweis")
    gqB, gB = UW.gestalt_quelle_vektor(dict(punkte=punkte(2, 5)), fotos5)
    pruef(gqB is None and "nur 2 gute Fotos" in gB, f"2 von 5: keine gestalt_quelle ({gB[:80]})")
    dB = os.path.join(d0, "b"); os.makedirs(dB); bB = beleg(dB, "vektor", None, fotos5, 2)
    pruef(BB.klasse(bB)[0] == "katalog" and "OHNE gestalt_quelle" in str(bB.get("hinweis")), f"Beleg -> {BB.klasse(bB)[0]}, Hinweis nennt den Grund")
    print("C Kernmass / Mehrheit der sehenden Fotos")
    gqC, gC = UW.gestalt_quelle_vektor(dict(punkte=punkte(4, 5, n_kern=2)), fotos5)
    pruef(gqC is None and "Kernmasse" in gC, f"Ziffernband aus 2 Fotos: keine ({gC})")
    gqC2, gC2 = UW.gestalt_quelle_vektor(dict(punkte=punkte(3, 8)), [f"f{i}" for i in range(8)])
    pruef(gqC2 is None and "uneinig" in gC2, f"3 von 8 sehenden: keine ({gC2})")
    print("D Raster-Variante")
    dD = os.path.join(d0, "d"); os.makedirs(dD); bD = beleg(dD, "raster", None, fotos5, 4)
    pruef(BB.klasse(bD)[0] != "vektor_fotomass", f"Raster-Uhr mit Vektor-gestalt_quelle -> {BB.klasse(bD)[0]} (nicht vektor_fotomass)")
    print("E punkte_mass: Lagetoleranz und Zerfall")
    fot = []
    for h_, m_ in ((340.0, 192.0), (40.0, 100.0), (250.0, 285.0), (20.0, 180.0)):
        Vk = TV.soll_v(h=h_, m=m_); Vk["ziffer"].update(r0=1.66, r1=2.42); Vk["zeiger"].update(minute_r=1.95, pfeil_l=0.45, gegen_r=0.9); fot.append(TV.maske_von(Vk, 0.01)[0])
    fot[1] = np.roll(np.roll(fot[1], 2, axis=1), 1, axis=0)                    # 2 cm / 1 cm Restversatz nach der Ausrichtung
    rng = np.random.default_rng(1); fot.append(rng.random(fot[0].shape) < 0.15)  # zerfallene Maske (Schatten/Rauschen statt Ziffern)
    p = os.path.join(d0, "e.npz"); TV.npz_aus_maske(fot[0], 0.01, 2.51, 1.61, p); Z = dict(np.load(p)); N = fot[0].shape[0]
    Z.update(fotos_gold=np.packbits(np.array(fot, bool)), fotos_deckung=np.packbits(np.ones((len(fot), N, N), bool)), fotos_n=len(fot), fotos_N=N, fotos_px=0.01)
    np.savez_compressed(p, **Z); W = UW.vektor_mass(p); P = (W or {}).get("punkte") or {}
    gut = [g_["foto"] for g_ in P.get("fotos_gut", [])]
    pruef(1 in gut, f"versetztes Foto 1 gut: gut {gut}, verworfen {[(v.get('foto'), v.get('iou')) for v in P.get('fotos_verworfen', [])]}")
    pruef(4 not in gut, "zerfallene Maske (Foto 4) verworfen")
    print("F haeufigster (Strahlenzahl)")
    pruef(UW.haeufigster([13, 9, 6]) == 9 and UW.haeufigster([12, 12]) is None and UW.haeufigster([10, 10, 10, 9]) == 10 and UW.haeufigster([6, 7, 7, 8, 10, 10, 12, 12, 13]) == 10,
          "Gleichstand -> Median (13/9/6 -> 9, alt: 6 = kleinster), < 3 Werte -> None (Gestaltfoto), eindeutige Mehrheit -> Wert")
    print("G punkte_mass: uneinige Fotos -> keine Mehrheit (Gestaltfoto)")
    fot = []
    for sr in (0.27, 0.19, 0.11):                                           # Sonnenradius je Foto (Sued f01: 0,27 / 0,19 / 0,11 m)
        Vk = TV.soll_v(h=340.0, m=192.0); Vk["zeiger"].update(sonne_r=sr, sonne_r_strahl=sr); fot.append(TV.maske_von(Vk, 0.01)[0])
    p = os.path.join(d0, "g.npz"); TV.npz_aus_maske(fot[0], 0.01, 2.51, 1.61, p); Z = dict(np.load(p)); N = fot[0].shape[0]
    Z.update(fotos_gold=np.packbits(np.array(fot, bool)), fotos_deckung=np.packbits(np.ones((len(fot), N, N), bool)), fotos_n=len(fot), fotos_N=N, fotos_px=0.01)
    np.savez_compressed(p, **Z); W = UW.vektor_mass(p); ws = ((W or {}).get("punkte") or {}).get("werte", {}).get("zeiger.sonne_r") or {}
    pruef("uneinig" in str(ws.get("grund")) and abs(W["zeiger"]["sonne_r"] - ws["je_foto"][0]) < 0.03,
          f"Sonne 0,27/0,19/0,11 -> {ws.get('grund')}, gebaut {W and W['zeiger']['sonne_r']} = Gestaltfoto {ws.get('je_foto', [None])[0]} (alt: Median 0,19)")
    import shutil; shutil.rmtree(d0, True)
    print(f"test_uhr_gestalt_quelle: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
