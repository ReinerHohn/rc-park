#!/usr/bin/env python3
"""bedarf_kamerawahl.py - KAMERAWAHL NACH BEDARF JE WAND/ZONE (29.11.2026, Befund Kette 1129b schwabentor-1122).
Synonyme: Fotoauswahl, Bildwahl, Kamerawahl, Bedarfsdeckung, Deckel, max_fotos, Zusatzfotos gewaehlt, Nutzung, Luecken-Wand, ohne Daten.
Verwandt: tools/kantenstufe.py (waehlen: globale Sektorwahl, bleibt), tools/traufband_kanten.py (MPP_MAX/T_STREU_MIN = Scharfwahl), tools/foto_nutzung_bilanz.py (Tor LUECKEN-WAND), tools/ebenen_bauplan.py (zonen_kameras), tools/seiten_luecken.py. Vorlaeufer: frontal_kameras (24.11.).

BEFUND: die Kantenstufe hatte 1338 Kameras und waehlte 80 (kantenstufe.waehlen: 12 Azimut-Sektoren um die Modellmitte, je Sektor Rang
Sicht des GANZEN Messkoerpers / sqrt(Abstand), Abstand <= 80 m, Rundlauf bis zum Deckel 80). Die 36 Fotos vom 29.11., eigens fuer die Ostwand f02
(Luecke z 17,7-23,9 m) aufgenommen, kamen auf 1 gewaehlt: 9 Schlossberg-Fotos > 80 m (89-109 m), die Ost-Bodenfotos im Sektor 240 auf Rang 11-25
von 93 (7 Plaetze), 9 Fotos im Sektor 330 auf Rang 26-184 von 203. Die 72 vom 28.11.: 0. FEHLERKLASSE: Fotos werden eingeordnet, aber von der
Formstufe nicht gewaehlt - die Auswahl ist global/gedeckelt statt je Wand/Zone nach Bedarf.

JETZT (zusaetzlich zur globalen Wahl, die unveraendert bleibt - nichts faellt heraus):
  Zonen = je Seite (+x/-x/+y/-y des Modellrahmens) die senkrechten Flaechen des Messkoerpers; dazu je Luecken-Wand aus audit/seiten_luecken.json
  (zone_ohne_daten z_von..z_bis, Wand ueber ihre Normale zugeordnet) eine eigene Zone - Luecken-Zonen werden ZUERST bedient.
  Sicht einer Kamera auf eine Zone = Anteil der Zonenproben im Bild, Kamera VOR der Flaeche, Einfall < MAX_EINFALL, NICHT verdeckt (Wolke nur als
  VERDECKUNGS-VETO: Strahl Kamera -> Probe trifft ein belegtes Wolkenvoxel frueher als vorn + 1 Voxel vor der Probe; ohne Wolke kein Veto, im Bericht).
  Bedarf: jede Zone, die von >= JE_ZONE Kameras frei gesehen wird (Sicht >= MIN_SICHT), bekommt ihre besten JE_ZONE (Rang Sicht * cos(Einfall) /
  sqrt(Abstand), Serienbilder < SERIE_WINKEL am Zonenmittelpunkt zaehlen einmal); bei normalen Waenden zaehlen schon global gewaehlte Kameras mit
  (nur der Fehlbetrag kommt dazu), bei Luecken-Zonen kommen die besten JE_ZONE immer in die Wahl. Abstand bis DMAX_SWEEP (Suchtiefe des Sweeps);
  reicht das fuer eine Zone nicht, werden fernere Kameras genommen und 'fern' gemeldet (die Kantenstufe hebt dann --dmax/--nb_rel des Sweeps an).
  Luecken-Zonen zusaetzlich JE QUELLE (Zusatzordner aus objekt.json): je Aufnahmeserie, die die Luecke frei sieht, ihre besten JE_ZONE.
  Der Deckel gilt damit je Zone (JE_ZONE), nicht gesamt; Gesamtzahl = global + Bedarf (im Bericht, Laufzeitfolge = Stabilkarten + Referenzen).
Ausgabe (dict): neu (Liste der zusaetzlichen Kameras), refs (Bedarfskameras als Sweep-Referenzen), zonen (je Zone Kandidaten/gewaehlt/Grund),
  sicht (je Kamera und Zone der freie Sichtanteil, fuer tools/foto_nutzung_bilanz.py), fern_m (groesster Abstand einer Bedarfskamera oder 0).
Nur numpy (CPU, kein GPU-Bedarf; 1338 Kameras ~ 10-40 s mit Wolke). Test: tools/test_bedarf_kamerawahl.py. Aufrufer: tools/kantenstufe.py (--bedarf_je_zone).
"""
import os, json, numpy as np

JE_ZONE = 3            # CLAUDE.md "Formfamilie aus >= 3 Fotos" / fotoauswahl S7 "n_kam >= 3 je Zelle" (Triangulation braucht >= 3 Blicke)
MIN_SICHT = 0.2        # gleiche Sichtgrenze wie kantenstufe.waehlen (sicht < 0.2 -> verworfen), Bestand
MAX_EINFALL = 85.0     # wie ebenen_bauplan.zonen_kameras (Einfallswinkel zur Normale < 85 Grad); streifende Blicke ranken ueber cos(Einfall) ohnehin tief
SERIE_WINKEL = 3.0     # Doku/projekt/kanten-messen/limap_messplan.md: Fotos naeher als 3 Grad an einem anderen = Serienbilder
DMAX_SWEEP = 90.0      # Standard --dmax von tools/kanten_tiefe_sweep_flaeche.py (Tiefensuche je Referenz); fernere Kameras kann der Sweep nicht triangulieren
WOLKE_VOXEL = 0.5      # Verdeckungsraster der Wolke (m); ANNAHME: halbe Bandbreite der Kantenstufe (--band 0,5) - feiner bringt bei 1-cm-Wolke Loecher
WOLKE_MIN_PUNKTE = 3   # Voxel gilt als belegt ab so vielen Wolkenpunkten (Einzelpunkte = Rauschen/Schweber)
PROBEN = 300           # Zonenproben je Zone (Rechenraster)
SEITEN = {"+x": (1.0, 0.0), "-x": (-1.0, 0.0), "+y": (0.0, 1.0), "-y": (0.0, -1.0)}
# 06.12.2026 Paket A2 SCHARFWAHL JE WAND (Befund: Ost-Traufe von 53 scharfen, frontalen Kameras gesehen, kam_wahl hatte 4; +x 2 von 44, -x 3 von 61):
MPP_SCHARF = 0.06      # wie tools/traufband_kanten.MPP_MAX: 1 px <= 6 cm auf der Wand (Kante aufgeloest; H0-Druckmass 0,07 m)
T_STREU = 0.25         # wie tools/traufband_kanten.T_STREU_MIN: Blickhoehen-Klassen tan(e) je 0,25 - Tiefe einer Kante ist erst aus verschiedenen Blickhoehen trennbar
SICHT_SCHARF = 0.05    # Kamera zaehlt fuer ein Hoehenband, wenn >= 5 % seiner Proben frei im Bild liegen (Ost-Nahaufnahmen der Traufe: 0,023-0,12 der GANZEN Wand = 0,07-0,36 des oberen Drittels)
BAENDER = 3            # Scharfwahl je Hoehendrittel der Wand (Sockel / Mitte / Traufe): eine Kamera, die nur die Traufe scharf sieht, konkurriert nicht mit Ganzwandblicken (ANNAHME Teilung)


def stamm(n):
    return os.path.splitext(os.path.basename(str(n)))[0]


class Belegt:
    """Belegte Wolkenvoxel (sortierte Schluessel, searchsorted) - nur fuer das Verdeckungs-Veto."""
    def __init__(self, W, voxel=WOLKE_VOXEL, min_punkte=WOLKE_MIN_PUNKTE):
        W = np.asarray(W)[:, :3]; self.v = float(voxel); self.q0 = np.floor(W.min(0) / self.v).astype(np.int64) - 1
        q = np.floor(W / self.v).astype(np.int64) - self.q0; self.dims = q.max(0) + 2
        k, c = np.unique(self._key(q), return_counts=True); self.keys = k[c >= min_punkte]

    def _key(self, q):
        return (q[..., 0] * self.dims[1] + q[..., 1]) * self.dims[2] + q[..., 2]

    def trifft(self, X):
        q = np.floor(X / self.v).astype(np.int64) - self.q0; ok = np.all((q >= 0) & (q < self.dims), -1)
        k = self._key(np.where(ok[..., None], q, 0)); i = np.clip(np.searchsorted(self.keys, k), 0, max(len(self.keys) - 1, 0))
        return ok & (len(self.keys) > 0) & (self.keys[i] == k) if len(self.keys) else np.zeros(ok.shape, bool)

    def verdeckt(self, C, Q, rest, start=1.0):
        """bool je Probe: Strahl C -> Q trifft vor (|CQ| - rest) ein belegtes Voxel."""
        d = Q - C; L = np.linalg.norm(d, axis=1); u = d / np.maximum(L, 1e-9)[:, None]
        lo = (self.q0 + 1) * self.v; hi = (self.q0 + self.dims - 1) * self.v             # Strahl auf die Wolkenbox kuerzen (ausserhalb ist nichts belegt;
        with np.errstate(divide="ignore", invalid="ignore"):                             # 29.11.: Kameras mit unplausiblem Standort 1e8 m sprengten sonst den Speicher)
            t1 = (lo - C) / u; t2 = (hi - C) / u
        ta = np.nanmax(np.where(np.isfinite(t1), np.minimum(t1, t2), -np.inf), 1); tb = np.nanmin(np.where(np.isfinite(t1), np.maximum(t1, t2), np.inf), 1)
        a0 = np.maximum(ta, start); b0 = np.minimum(tb, L - rest); out = np.zeros(len(Q), bool); ok = b0 > a0
        if not ok.any(): return out
        n = int(np.ceil(float((b0 - a0)[ok].max()) / self.v)) + 1; s = np.arange(n) * self.v
        for i0 in range(0, int(ok.sum()), 64):                                            # Bloecke: Speicher ~ 64 x n x 3
            ii = np.where(ok)[0][i0:i0 + 64]; tt = a0[ii, None] + s[None, :]
            X = C + u[ii, None, :] * tt[:, :, None]; out[ii] = (self.trifft(X) & (tt <= b0[ii, None])).any(1)
        return out


def zonen_bauen(S, luecken=None, proben=PROBEN, seed=0):
    """Zonen aus dem Messkoerper (trimesh, Meter): je Seite die senkrechten Flaechen (Normale der Seite mit groesstem Skalarprodukt) + Luecken-Zonen.
    luecken: Inhalt von audit/seiten_luecken.json (oder None). -> Liste dict(name, seite, P (N x 3), N (Normalen N x 3), luecke, z)."""
    n = np.asarray(S.face_normals); c = np.asarray(S.triangles_center); A = np.asarray(S.area_faces); senk = np.abs(n[:, 2]) < 0.3
    ax = np.array(list(SEITEN.values())); zu = np.argmax(n[:, :2] @ ax.T, 1); rg = np.random.default_rng(seed); Z = []
    def proben_aus(sel, k):
        if not sel.any(): return None, None
        idx = np.where(sel)[0]; p = A[idx] / A[idx].sum(); f = rg.choice(idx, k, p=p); T = np.asarray(S.triangles)[f]
        r1 = np.sqrt(rg.random(k))[:, None]; r2 = rg.random(k)[:, None]
        return T[:, 0] * (1 - r1) + T[:, 1] * r1 * (1 - r2) + T[:, 2] * r1 * r2, n[f]
    for i, s in enumerate(SEITEN):
        P, N = proben_aus(senk & (zu == i), proben)
        if P is not None: Z.append(dict(name=f"wand{s}", seite=s, P=P, N=N, luecke=False, z=None))
    for w in (luecken or {}).get("waende", []):
        zo = w.get("zone_ohne_daten"); nm = w.get("normale")
        if not (zo and nm) and not (w.get("ungesehen") and nm): continue
        i = int(np.argmax(ax @ np.array(nm[:2], float))); z0, z1 = (float(zo["z_von"]), float(zo["z_bis"])) if zo else (-1e9, 1e9)
        sel = senk & (zu == i) & (c[:, 2] >= z0 - 1.0) & (c[:, 2] <= z1 + 1.0)
        P, N = proben_aus(sel, proben)
        if P is None: continue
        k = (P[:, 2] >= z0) & (P[:, 2] <= z1)
        if k.sum() >= 10: P, N = P[k], N[k]
        Z.insert(0, dict(name=f"luecke_{w.get('id', i)}", seite=list(SEITEN)[i], P=P, N=N, luecke=True, z=[z0, z1] if zo else None, wand=w.get("id")))
    return Z


def zonensicht(k, P, N, belegt=None, rest=2.0, max_einfall=MAX_EINFALL, min_sicht=0.0):
    """Freier Sichtanteil einer Kamera (kam.json-Format Rn/tn/C/f/cx/cy/W/H) auf Zonenproben P mit Normalen N. -> (sicht, cos_einfall_median, abstand, verdeckt_anteil).
    min_sicht: liegt schon die Sicht OHNE Verdeckung darunter, entfaellt das (teure) Veto - das Ergebnis bleibt unter der Grenze."""
    R = np.asarray(k["Rn"], float); t = np.asarray(k["tn"], float); C = np.asarray(k["C"], float); X = P @ R.T + t; z = X[:, 2]
    u = k["f"] * X[:, 0] / np.maximum(z, 0.3) + k["cx"]; v = k["f"] * X[:, 1] / np.maximum(z, 0.3) + k["cy"]
    D = C - P; L = np.linalg.norm(D, axis=1); ce = np.einsum("ij,ij->i", D / np.maximum(L, 1e-9)[:, None], N)
    im = (z > 0.5) & (u >= 0) & (u < k["W"]) & (v >= 0) & (v < k["H"]) & (ce > np.cos(np.radians(max_einfall)))
    vd = 0.0
    if belegt is not None and im.any() and im.mean() >= min_sicht:
        ver = belegt.verdeckt(C, P[im], rest); vd = float(ver.mean()); im2 = im.copy(); im2[np.where(im)[0][ver]] = False; im = im2
    if not im.any(): return 0.0, 0.0, float(np.median(L)), vd
    return float(im.mean()), float(np.median(ce[im])), float(np.median(L[im])), vd


def waehlen(K, S, wahl_alt=(), luecken=None, belegt=None, rest=2.0, je_zone=JE_ZONE, min_sicht=MIN_SICHT, dmax=DMAX_SWEEP, serie=SERIE_WINKEL, quellen=None, scharf=True):
    """Bedarfsauswahl (s. Modulkopf). K: {datei: kamera}, S: Messkoerper (trimesh, Meter). quellen: {stamm: Zusatzordner} (quellen_laden) -
    eine Luecken-Zone bekommt die besten je_zone insgesamt UND je Quelle die besten je_zone, die sie frei sehen (eine neue Aufnahmeserie, die die Luecke sieht,
    wird immer genutzt - das Erfolgsmass ist Nutzung, nicht Einordnung). -> dict(neu, refs, zonen, sicht, fern_m, verdeckung).
    scharf (06.12.2026 Paket A2): je WAND-Zone zusaetzlich SCHARFWAHL - Kameras, die die Wand frei (>= SICHT_SCHARF) und aufgeloest (<= MPP_SCHARF m/px) sehen,
    je Blickhoehen-Klasse (tan(e) / T_STREU) die je_zone schaerfsten (schon gewaehlte zaehlen mit, Serienbilder einmal). Vorher rangierte nur Sicht aufs GANZE /
    Wurzel(Abstand): Nahaufnahmen (kleine Sicht) und Teleblicke (Abstand) fielen heraus, obwohl gerade sie die Kanten aufloesen. Keine Sweep-Referenzen (Laufzeit),
    nur Nachbarn der Triangulation; Zahl je Wand folgt aus der Streuung der Blickhoehen (Klassen), nicht aus einem Deckel."""
    quellen = quellen or {}; Z = zonen_bauen(S, luecken); alt = list(wahl_alt); alt_s = set(alt); neu = []; refs = []; info = []; sicht = {}; fern = 0.0
    for z in Z:
        mz = z["P"].mean(0); kand = []; sk = []
        if scharf and not z["luecke"]:                                        # Hoehenbaender der Wand (Scharfwahl, s. Kopf)
            zq = np.quantile(z["P"][:, 2], np.linspace(0, 1, BAENDER + 1)); bnd = [(b_, (z["P"][:, 2] >= zq[b_]) & (z["P"][:, 2] <= zq[b_ + 1])) for b_ in range(BAENDER)]
        else: bnd = []
        for f, k in K.items():
            if "Rn" not in k: continue
            s, ce, d, vd = zonensicht(k, z["P"], z["N"], belegt, rest, min_sicht=min_sicht)
            if s > 0: sicht.setdefault(f, {})[z["name"]] = round(s, 3)
            if s >= min_sicht: kand.append((s * max(ce, 0.0) / max(d, 3.0) ** 0.5, f, d))
            for b_, m_ in bnd:
                if float(np.linalg.norm(np.asarray(k["C"], float) - z["P"][m_].mean(0))) > dmax: continue     # Suchtiefe des Sweeps (kaputte Posen 1e5 m fallen hier)
                sb, cb, db, _ = zonensicht(k, z["P"][m_], z["N"][m_], belegt, rest, min_sicht=SICHT_SCHARF)
                if sb < SICHT_SCHARF or cb <= 0: continue
                mpp = db / float(k["f"]) / cb
                if mpp > MPP_SCHARF: continue
                C_ = np.asarray(k["C"], float); mb = z["P"][m_].mean(0); hd = max(float(np.linalg.norm(C_[:2] - mb[:2])), 1.0)
                sk.append((mpp, f, db, (b_, int(np.floor((C_[2] - mb[2]) / hd / T_STREU)))))
        kand.sort(key=lambda x: (-x[0], x[1])); nah = [x for x in kand if x[2] <= dmax]
        liste = nah if len(nah) >= je_zone else kand
        gew = []; serien = 0
        def neu_genug(f):
            C = np.asarray(K[f]["C"], float) - mz
            for g in gew:
                G = np.asarray(K[g]["C"], float) - mz; w = np.degrees(np.arccos(np.clip(C @ G / max(np.linalg.norm(C) * np.linalg.norm(G), 1e-9), -1, 1)))
                if w < serie: return False
            return True
        if not z["luecke"]: gew = [f for _, f, _ in kand if f in alt_s][:je_zone]
        gruppen = [None] + (sorted(set(quellen.values())) if z["luecke"] else [])      # Luecke: je Quelle (Zusatzordner) eigener Bedarf
        for q in gruppen:
            n0 = len(gew) if q is None else sum(1 for g in gew if quellen.get(stamm(g)) == q); n_q = 0
            lq = liste if q is None else [x for x in kand if quellen.get(stamm(x[1])) == q]
            if q is not None and sum(x[2] <= dmax for x in lq) >= je_zone: lq = [x for x in lq if x[2] <= dmax]   # je Quelle: fern nur, wenn sie nah zu wenige hat
            for _, f, d in lq:
                if n0 + n_q >= je_zone: break
                if f in gew or (q is not None and quellen.get(stamm(f)) != q): continue
                if not neu_genug(f): serien += 1; continue
                gew.append(f); n_q += 1
        n_bedarf = len(gew); sch_info = {}
        if sk:                                                                    # SCHARFWAHL je Hoehenband und Blickhoehen-Klasse (s. Kopf)
            sk.sort(key=lambda x: (x[0], x[1])); schon = set(alt_s) | set(gew) | set(neu)
            for kl in sorted({x[3] for x in sk}):
                lk_ = [x for x in sk if x[3] == kl]; n_k = sum(1 for x in lk_ if x[1] in schon)
                for mpp, f, d, _ in lk_:
                    if n_k >= je_zone: break
                    if f in schon or not neu_genug(f): continue
                    gew.append(f); n_k += 1; schon.add(f)
                sch_info["band%d_t%+.2f" % (kl[0], kl[1] * T_STREU)] = dict(kandidaten=len(lk_), gewaehlt=n_k)
        vertreten = sorted(f for _, f, _ in kand if f not in gew and not neu_genug(f))   # gleicher Standpunkt (< serie Grad) wie eine gewaehlte: Blick ist vertreten
        dazu = [f for f in gew if f not in alt_s and f not in neu]
        dazu_scharf = [f for f in gew[n_bedarf:] if f in dazu]
        if len(kand) >= je_zone:
            neu += dazu; refs += [f for f in gew[:n_bedarf] if f not in refs and (z["luecke"] or f in dazu)]
            for f in dazu:                                                     # groesste Strahltiefe bis zur fernsten Zonenprobe (Suchtiefe des Sweeps)
                dd = float(np.linalg.norm(z["P"] - np.asarray(K[f]["C"], float), axis=1).max())
                if dd > dmax: fern = max(fern, dd)
        grund = ("bedient" if len(kand) >= je_zone else f"nur {len(kand)} Kameras sehen die Zone frei (< {je_zone}) - nicht bedient")
        info.append(dict(zone=z["name"], seite=z["seite"], luecke=z["luecke"], z=z["z"], wand=z.get("wand"), kandidaten=len(kand), kandidaten_bis_dmax=len(nah),
                         global_gewaehlt_sehend=sum(1 for _, f, _ in kand if f in alt_s), gewaehlt=gew, neu=dazu, serienbilder_uebersprungen=serien, vertreten=vertreten, grund=grund,
                         scharf_kandidaten=len(sk), scharf_neu=dazu_scharf, scharf_klassen=sch_info))
    return dict(neu=neu, refs=refs, zonen=info, sicht=sicht, fern_m=round(fern, 1), verdeckung=("Wolken-Veto" if belegt is not None else "OHNE Wolke - kein Verdeckungs-Veto"),
                je_zone=je_zone, min_sicht=min_sicht, dmax_m=dmax)


def wolke_belegt(pfad, lo=None, hi=None, max_punkte=4_000_000):
    """Belegt-Raster aus einer dichten Wolke (npy N x 3, Modellrahmen); lo/hi = Box (Kameras + Messkoerper). None ohne Datei."""
    if not pfad or not os.path.exists(pfad): return None
    W = np.load(pfad, mmap_mode="r"); st = max(1, len(W) // max_punkte); W = np.asarray(W[::st, :3], np.float32)      # wie wolke_veto: ausgeduennt (RAM ~1 GB statt 6 GB)
    if lo is not None: W = W[np.all((W >= lo) & (W <= hi), 1)]
    return Belegt(W) if len(W) else None


def quellen_laden(obj):
    """{Bildstamm: Zusatzordner} aus objekt.json 'zusatzfotos' (registrierung.json, status 'registriert') - gleiche Lesart wie foto_nutzung_bilanz."""
    z = obj.get("zusatzfotos") or []; out = {}
    for o in ([z] if isinstance(z, str) else list(z)):
        for p in (os.path.join(o, "registrierung.json"), os.path.join(o, "lg", "registrierung.json")):
            if os.path.isfile(p):
                try: out.update({stamm(n): o for n, v in json.load(open(p)).get("bilder", {}).items() if v.get("status") == "registriert"})
                except (OSError, ValueError): pass
                break
    return out


def luecken_laden(objekt_dir):
    p = os.path.join(objekt_dir, "audit", "seiten_luecken.json")
    try: return json.load(open(p)), p
    except (OSError, ValueError): return None, p
