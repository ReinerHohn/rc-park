import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from erzeugen_gen import *
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT = R + '/Doku/projekt/pipeline/fotoauftraege_1218'
os.makedirs(OUT, exist_ok=True)
S = (-1.0, 0.0)  # Wandnormale Sued (Modell -x)
SE, SW = (-8.0, 8.9), (-8.0, 21.0)
KAESTEN = {  # Grundrisse der Fussziele (fotoauftrag_ziele_1211.json), Modell xy
    'Stock/Becken Brunnen': [(-9.4, 17.6), (-8.0, 17.6), (-8.0, 20.8), (-9.4, 20.8)],
    'Ecke SW': [(-8.6, 20.3), (-7.3, 20.3), (-7.3, 21.6), (-8.6, 21.6)],
}

def skizze(png, titel, pts, ziele, wand=True, lim=None):
    fig, ax = plt.subplots(figsize=(6.2, 6.2))
    # Suedwand-Linie (Modell x=-8, y 8,9..21,0) und Turmgrundriss grob als Linie
    if wand: ax.plot([8.9, 21.0], [-8.0, -8.0], 'k-', lw=5, label='Suedwand (x = -8)')
    for n, k in KAESTEN.items():
        if any(n in z for z in ziele):
            xs = [p[1] for p in k] + [k[0][1]]; ys = [p[0] for p in k] + [k[0][0]]
            ax.fill(xs, ys, color='tab:orange', alpha=.5)
    for nr, p in pts:
        ax.plot(p['xy'][1], p['xy'][0], 'o', color='tab:blue', ms=8)
        ax.annotate(str(nr), (p['xy'][1], p['xy'][0]), textcoords='offset points', xytext=(6, 6), fontsize=11, color='tab:blue')
        # Blickpfeil (Richtung zum Ziel)
        t = p['ziel']; dx, dy = t[1] - p['xy'][1], t[0] - p['xy'][0]; l = math.hypot(dx, dy)
        ax.annotate('', xy=(p['xy'][1] + dx * .35, p['xy'][0] + dy * .35), xytext=(p['xy'][1], p['xy'][0]), arrowprops=dict(arrowstyle='->', color='tab:blue', alpha=.7))
    ax.set_xlabel('Modell y (nach WEST positiv, Osten links), m'); ax.set_ylabel('Modell x (Norden oben ~ +x, Sueden unten), m')
    ax.invert_xaxis(); ax.set_aspect('equal'); ax.grid(alpha=.3); ax.set_title(titel, fontsize=10)
    # Nordpfeil: Modell +x ist Nord 14 Grad West
    nx, ny = az(1, 0), 0
    ax.text(.02, .97, 'Norden ~ oben (Modell +x = Nord 14 Grad West)', transform=ax.transAxes, fontsize=8, va='top')
    fig.tight_layout(); fig.savefig(png, dpi=110); plt.close(fig)

def zeile(nr, p, extra=''):
    return (f"- [ ] **{nr}** GPS {p['lat']:.6f}, {p['lon']:.6f} - {p['d']:.0f} m vom Ziel, Blickrichtung {p['blick']:.0f} Grad ({hr(p['blick'])}), "
            f"Handy-Hoehe {p['h']:.1f} m, Nick {p['nick']:+.0f} Grad (Handy nach {'oben' if p['nick']>0 else 'unten'}). {extra}")

KOPF = """## Gemeinsam fuer alle Standpunkte
- Hauptkamera, Stufe 1x, KEIN Zoom (Zoomstufen sind beim Geraet nur digitaler Ausschnitt). HDR, KI-Szene, Nachtmodus, Beauty, Filter, Wasserzeichen AUS. GPS AN.
- Hochformat. Originale spaeter per Kabel uebertragen (Messenger loescht das GPS). Danach Skill `3d-foto-eingang`.
- Bedeckter Himmel ist am besten, keine pralle Sonne mit harten Schatten. Strassenbahn: nur auf Gehweg/Platz stehen, nie auf Gleis oder in der Durchfahrt.
- Handy-GPS streut in der Altstadt 5 bis 10 m: massgeblich sind Blickrichtung und Ziel im Bild, nicht der Punkt auf den Meter.
- Nach jedem Foto 1 Seitenschritt (parallel zum Ziel), Ziel wieder in die Bildmitte. Nicht auf der Stelle drehen (Tiefe entsteht nur aus dem Schritt).
"""
alle = {}

# ---------- (1) Suedseite oben f02 ----------
Z = 31.0; H = 1.6; D = 35.0
pts = []; nr = 0
def gruppe(ziel, basis, winkel, name):
    global nr
    for a in winkel:
        nr += 1
        p = stand(ziel, a, basis, D, H, Z, name); p['ziel'] = ziel; pts.append((nr, p, a, name))
# SE-Ecke: Standpunkt Sued, zur Wandmitte (+y) verschoben: 30/45/60 Grad von der Wandnormalen; Wandmitte-Seite hat die Ostwand verdeckt -> Kante = Silhouette
gruppe(SE, S, [-30, -45, -60], 'SO-Ecke')
# SW-Ecke: Standpunkt Sued, zur Wandmitte (-y): -30/-45/-60
gruppe(SW, S, [30, 45, 60], 'SW-Ecke Sued')
# SW-Ecke von Westen: Basis +y (West), gedreht Richtung Norden (+x): Winkel -15/-35 (Rotation von +y nach +x ist negativ)
gruppe(SW, (0.0, 1.0), [-15, -35], 'SW-Ecke West')
md = [f"# Fotoauftrag 1: Suedseite oben (f02 laut Auftrag), beide Ecken z 26-36 (Schwabentor, 18.12.2026)",
      "Erzeugt aus dem Rahmen `objekt.json` (Modell -> UTM -> GPS, Gegenprobe gegen Standpunkt 1 aus `fotoauftrag_rundum_1211.json`: gleiche 6 Stellen). Nur Dokument, kein Modell geaendert.",
      "", "## Warum", "Das Oberteil der Suedwand ist vom Boden aus bisher unmessbar: Rueckversatz Oberteil f02 SO +0,08 +- 0,06 m, SW -0,01 +- 0,03 m (Streuung ist so gross wie der Wert). Bei den vorhandenen Fotos fehlt der Blick SCHRAEG auf die Kante mit freiem Himmel dahinter. Ziel: die senkrechte Aussenkante beider Suedecken von z 26 bis 36 als Silhouette gegen den Himmel aus mehreren Winkeln, damit die Kante trianguliert werden kann (Gestalt nur aus Fotokanten).",
      "", "## Skizze", "![Skizze](auftrag1_skizze.png)", "",
      KOPF, "## Ziel und Geometrie",
      f"- Ziele: SO-Ecke (Modell x -8,0 / y 8,9) und SW-Ecke (x -8,0 / y 21,0), Hoehe z 26 bis 36 (Mitte z {Z:.0f}). Modell: -x = Sueden, +y = Westen, +x ist Nord 14 Grad West.",
      f"- Abstand {D:.0f} m: Aufloesung {D/F*1000:.1f} mm je Pixel bei 1x (f 2793 px) = {D/F*100:.2f} cm/px, Vorgabe <= 1,5 cm/px erfuellt (Obergrenze des Abstands {1.5e-2*F:.0f} m).",
      f"- Nick {math.degrees(math.atan2(Z-H, D)):+.0f} Grad (Handy-Hoehe {H} m); die Kante z 26-36 liegt im Hochformat (vertikaler Bildwinkel 71 Grad) komplett im Bild, wenn die Kantenmitte in der Bildmitte liegt.",
      "- Winkel = Winkel zwischen Blick und Wandnormale (= 90 Grad minus Winkel zur Wandebene). 30-60 Grad liegen im Auftragsbereich. Der Standpunkt liegt SUEDLICH der Wandebene und zur Wandmitte versetzt: dann ist die Nachbarwand verdeckt und die Kante ist Silhouette (ANNAHME: Himmel bzw. Dach des Nachbarbaus dahinter; am Foto zu pruefen).",
      "", "## Standpunkte"]
for nr_, p, a, name in pts:
    ex = {'SO-Ecke': 'Ziel SO-Ecke, Seite zur Wandmitte.', 'SW-Ecke Sued': 'Ziel SW-Ecke, Seite zur Wandmitte.', 'SW-Ecke West': 'Ziel SW-Ecke von Westen (Oberlinden), Nachbarwand verdeckt.'}[name]
    md.append(zeile(nr_, p, f"{ex} Winkel zur Wandnormale {abs(a)} Grad. 3 Fotos je Standpunkt (Kante unteres Drittel / Mitte / oberes Drittel im Bild), Seitenschritt 1,5 m."))
md += ["", "## Ausschlusshinweise",
       "- Kein Ast, Mast, Kran oder Geruest vor der Kante (Dezember: Aeste auch kahl pruefen, im Vorschaubild die Kante frei sehen). Wenn der Himmel hinter der Kante von Daechern/Baeumen verdeckt wird: Standpunkt 5 bis 10 m verschieben, Winkel beibehalten.",
       "- Kein Gegenlicht (Sonne direkt hinter der Kante), keine Blendflecken. Besser: bedeckter, gleichmaessig heller Himmel. Der Kantenkontrast gegen den Himmel ist das Messsignal.",
       "- Keine Personen/Fahrzeuge im unteren Bildteil sind unkritisch (Ziel ist oben), aber das Dach (Traufe) soll im Bild bleiben, falls Platz ist.",
       "- Wo der Standpunkt nicht begehbar ist (Gebaeude, Wasser, Privatgrund): anderen Ort auf der gleichen Peilung (gleiche Blickrichtung) waehlen; Abstand darf bis 41 m wachsen, nie ueber den Wert hinaus (Aufloesung).",
       "", "## Grenzen / ANNAHME",
       "- ANNAHME: Standpunkte nicht auf Begehbarkeit/Sicht geprueft (keine Strassendaten, keine Sichtprobe in diesem Lauf; Sichtprobe waere `tools/foto_auftrag_ziele.py`, nicht gelaufen).",
       "- ANNAHME: Die Bezeichnung 'Suedseite f02' folgt dem Auftrag; im Wissensbaum heisst f02 an anderer Stelle die Ostwand (`+y` West/`-y` Ost, f02 Ost). Vor dem Losgehen am Kantenzahlbeleg pruefen, welche Wand gemeint ist; die Geometrie oben gilt fuer die Wand bei Modell x = -8 (Sued).",
       "- Rohbelege: Messwerte des Rueckversatzes stammen aus dem Auftrag, nicht neu gemessen."]
open(OUT + '/auftrag1_suedseite_oben_f02.md', 'w').write('\n'.join(md) + '\n')
skizze(OUT + '/auftrag1_skizze.png', 'Auftrag 1: Suedseite oben, Ecken SO/SW (Draufsicht)', [(n, p) for n, p, a, nm in pts], [], wand=True)
alle[1] = [dict(nr=n, name=nm, lat=round(p['lat'], 6), lon=round(p['lon'], 6), blick=round(p['blick']), nick=round(p['nick']), abstand_m=D, mpp_mm=round(p['mpp_mm'], 1), hoehe_m=H) for n, p, a, nm in pts]

# ---------- (2) Brunnenbecken ----------
BC = (-9.85, 19.15); pts = []; nr = 0
for a in [-90, -45, 45, 90]:
    nr += 1; p = stand(BC, a, S, 4.0, 0.5, 0.5, 'Becken'); p['ziel'] = BC; pts.append((nr, p, a, 'schraeg'))
# Draufsicht Rand: Handy ausgestreckt 1,7 m hoch, 1,5 m vor dem Rand, 3 Stellen
dr = []
for a in [-45, 0, 45]:
    nr += 1; p = stand(BC, a, S, 2.9, 1.7, 0.5, 'Rand'); p['ziel'] = BC; dr.append((nr, p, a))
md = ["# Fotoauftrag 2: Brunnenbecken, Schraegansichten Kniehoehe und Draufsicht Rand (Schwabentor, 18.12.2026)",
      "Nur Dokument, kein Modell geaendert. Quelle: `Doku/projekt/kanten-messen/finder_fuss_koerper_1210.md` (Zweig `fuss-koerper-1218`, Zeilen zu Becken: Ausladung 1,6-2,0 m uneinig, Huelle reicht bis Zonenrand, Seitenansichten mit Fahrraedern 85-92 % Stoerer).",
      "", "## Warum", "Das Becken am Wandbrunnen (Suedwand, Zone x -10,3..-9,4, y 18,2..20,1, z 0,3..0,8) ist aus den vorhandenen Fotos nicht begrenzt: Frontfotos zeigen es, die Seitenansichten stammen von Fahrraedern verdeckt. Ohne den Rand (Kreis/Trog/Halbellipse, Ausladung) bleibt es ungebaut. Auch der Stock unter z 0,72 hinter dem Becken fehlt dadurch.",
      "", "## Skizze", "![Skizze](auftrag2_skizze.png)", "", KOPF,
      "## Ziel", f"- Ziel Beckenmitte (ANNAHME aus der Zone): Modell x {BC[0]}, y {BC[1]} (GPS {geo(*BC)[0]:.6f}, {geo(*BC)[1]:.6f}). Wand bei x -8.",
      "", "## A) Vier Schraegansichten auf Kniehoehe (je 45 Grad Schritt um die Wandnormale)",
      "Handy 0,5 m hoch (Knie), waagrecht gehalten; Beckenrand und Stock im Bild, dazu etwas Pflaster davor und die Wand dahinter. Die beiden aeussersten Ansichten (90 Grad) sind nahezu Profil entlang der Wand und liefern die Tangente des Randes, die bisher fehlt."]
for nr_, p, a, k in pts:
    md.append(zeile(nr_, p, f"Winkel zur Wandnormale {a:+d} Grad (negativ = westlich, positiv = oestlich der Beckenmitte{"; OESTLICH: Gleis/Fahrbahnrand beachten, nur wenn Gehweg frei" if a>0 else ""}). 4 Fotos, Seitenschritt 0,6 m, Ziel jeweils wieder mittig. Aufloesung {p['mpp_mm']:.1f} mm/px."))
md += ["", "## B) Draufsicht auf den Rand", "Handy so hoch wie moeglich ausgestreckt (ca. 1,7 m), steil nach unten gerichtet, Rand komplett im Bild. ANNAHME: Ohne Leiter/Treppe ist 1,7 m die praktische Hoehe; senkrecht von oben ist dann nicht erreichbar, der Nick ist die Naeherung.",]
for nr_, p, a in dr:
    md.append(zeile(nr_, p, f"Winkel {a:+d} Grad zur Wandnormale (negativ = West, positiv = Ost). 3 Fotos (Rand links/mitte/rechts), Aufloesung {p['mpp_mm']:.1f} mm/px."))
md += ["", "## Ausschlusshinweise",
       "- OHNE Fahrraeder, Roller, Muelleimer, Schilder, Personen vor dem Becken. Das ist der Grund, warum der Auftrag besteht (Stoeranteil 85-92 % in den Seitenfotos). Raeder wegstellen darf man nur, wenn sie lose stehen; sonst kurz warten oder Zeit mit weniger Betrieb waehlen.",
       "- Kein Wasserspiegel-Spiegelkanten-Blick: nicht gegen die Sonne, keine Reflexion im Becken im Bild, wenn es sich vermeiden laesst (ANNAHME: Wasser/Glanz erzeugt Kanten, die sich zwischen Fotos nicht wiederholen).",
       "- Nicht oestlich des Brunnens auf die Fahrbahn/Gleis stellen. Die 4 Standpunkte liegen nach Modell an Wand-Parallelen (y 15 bis 24); wo dort Tische/Mobiliar stehen, entlang der Peilung ausweichen (Abstand 3 bis 5 m).",
       "- Keine Baumaeste vor dem Becken (Dezember: kahl pruefen).",
       "- Die vorhandenen Frontfotos (`fotoauftrag_rundum_1211.md`, Standpunkte 1 bis 4) bleiben gueltig; dieser Auftrag ergaenzt die Seiten, ersetzt sie nicht.",
       "", "## Grenzen / ANNAHME", "- Standpunkte nicht auf Begehbarkeit/Sicht geprueft. Beckenmitte geschaetzt aus der Zone, nicht gemessen."]
open(OUT + '/auftrag2_brunnenbecken.md', 'w').write('\n'.join(md) + '\n')
skizze(OUT + '/auftrag2_skizze.png', 'Auftrag 2: Brunnenbecken (Draufsicht, Orange = Zone Stock/Becken)', [(n, p) for n, p, a, k in pts] + [(n, p) for n, p, a in dr], ['Stock/Becken Brunnen'])
alle[2] = [dict(nr=n, art='kniehoehe', lat=round(p['lat'], 6), lon=round(p['lon'], 6), blick=round(p['blick']), nick=round(p['nick']), abstand_m=4.0, mpp_mm=round(p['mpp_mm'], 1), hoehe_m=.5) for n, p, a, k in pts] + [dict(nr=n, art='draufsicht', lat=round(p['lat'], 6), lon=round(p['lon'], 6), blick=round(p['blick']), nick=round(p['nick']), abstand_m=2.9, hoehe_m=1.7) for n, p, a in dr]

# ---------- (3) SW-Anlauf / Sued-Fusslinie ----------
EC = (-7.95, 20.95); pts = []; nr = 0
for a in [-20, -45, -70]:
    nr += 1; p = stand(EC, a, S, 4.0, 1.0, 0.8, 'SW'); p['ziel'] = EC; pts.append((nr, p, a))
md = ["# Fotoauftrag 3: SW-Anlauf und Sued-Fusslinie (Schwabentor, 18.12.2026)",
      "Nur Dokument, kein Modell geaendert. Quelle: `finder_fuss_koerper_1210.md` / `vorkoerper_gestalt` im Zweig `fuss-koerper-1218` (Eckanlauf per Silhouette gescheitert: nur z 2,07-2,40 belegt, 'Silhouette fuer beide = Sackgasse ohne neue Seitenfotos').",
      "", "## Warum", "Der Anlauf (Boeschung) am SW-Eckpfeiler und die Fusslinie der Suedwand sind aus den vorhandenen Fotos nicht ableitbar: unten verdecken Fahrraeder, Stock und Mobiliar, und die Kante des Anlaufs wandert je Foto. Gesucht sind Schraegansichten ca. 1 m hoch, die Anlauf-Oberkante, Fusslinie am Pflaster und Wandflaeche gleichzeitig zeigen.",
      "", "## Skizze", "![Skizze](auftrag3_skizze.png)", "", KOPF,
      "## Ziel", f"- SW-Eckpfeiler Modell x {EC[0]}, y {EC[1]} (GPS {geo(*EC)[0]:.6f}, {geo(*EC)[1]:.6f}); Fusslinie der Suedwand (x -8) nach Osten. Zielhoehe z 0 bis 2,5.",
      "", "## Drei Schraegansichten ca. 1 m hoch",
      "Der Winkel ist von der Suedwand-Normale in Richtung Westen gemessen: 20 Grad = fast frontal auf die Fusslinie, 70 Grad = fast entlang der Westwand auf die Eckkante. Handy 1,0 m hoch, nahezu waagrecht."]
for nr_, p, a in pts:
    md.append(zeile(nr_, p, f"Winkel {abs(a)} Grad. 5 Fotos, Seitenschritt 1,0 m, Ziel jeweils wieder mittig; Aufloesung {p['mpp_mm']:.1f} mm/px."))
md += ["", "## Ausschlusshinweise",
       "- Fahrraeder, Tische, Stuehle, Schilder, Personen aus dem Bild; sonst warten. Der Brunnenstock liegt direkt oestlich der Ecke (Zone y 17,6-20,8): er DARF im Bild sein, soll aber die Fusslinie nicht komplett verdecken.",
       "- Standpunkt 3 (70 Grad) kann in den Bereich der Strasse/Oberlinden fallen: nur Gehweg, Blickrichtung beibehalten, Abstand 3 bis 5 m.",
       "- Keine Baumaeste, keine Sonne im Bild; bedeckter Himmel ist am besten (Kanten des Anlaufs sind Schattenkanten-anfaellig).",
       "- Die Aufnahmen koennen in einem Gang mit Auftrag 2 gemacht werden (gleicher Ort).",
       "", "## Grenzen / ANNAHME", "- Standpunkte nicht auf Begehbarkeit/Sicht geprueft. Eckmitte aus der Zone `Ecke Suedwest` (`fotoauftrag_ziele_1211.json`), nicht gemessen."]
open(OUT + '/auftrag3_sw_anlauf.md', 'w').write('\n'.join(md) + '\n')
skizze(OUT + '/auftrag3_skizze.png', 'Auftrag 3: SW-Anlauf (Draufsicht)', [(n, p) for n, p, a in pts], ['Ecke SW', 'Stock/Becken Brunnen'])
alle[3] = [dict(nr=n, lat=round(p['lat'], 6), lon=round(p['lon'], 6), blick=round(p['blick']), nick=round(p['nick']), abstand_m=4.0, mpp_mm=round(p['mpp_mm'], 1), hoehe_m=1.0) for n, p, a in pts]
json.dump(alle, open(OUT + '/fotoauftraege_1218.json', 'w'), indent=1, ensure_ascii=False)
for k, v in alle.items():
    for s in v: print(k, s)
