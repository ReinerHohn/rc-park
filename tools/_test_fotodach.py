"""_test_fotodach.py - Testhilfe (29.11.2026, Quelle als Feld): synthetische FOTO-Bloecke fuer dach_profil.json-Fixtures.

Seit dem Umbau baut bauteile.dach_aus_profil das Dach NUR aus Foto-Dachflaeche (flaeche_foto) + Fototraufe (traufe_foto) auf allen vier Seiten; die
Wolkenscheiben sind nur Rahmen. Tests, die Laterne/Spitze/Veto auf einem Dach pruefen, brauchen deshalb ein Foto-Dach. Diese Hilfe setzt es aus den
Testgroessen (synthetisch, wie die Wolkenscheiben vorher) - kein Objektwert. fotos = Fotozahl der synthetischen Messung (>= gestalt_quelle.MIN_FOTOS).
Verwandt: tools/test_traufe_aus_fotos.py, tools/test_laterne_sitz.py (Nutzer). Vorlaeufer: keiner.
"""


def fotodach(D, z_traufe, z_fuss, fuss_halb, ueberstand=0.5, fotos=12, c=0.0, familie="gerade", **mehr):
    """D (dach_profil-Dict mit o/d/n/wand_halb) um traufe_foto (4 Seiten, Aussenkante wand_halb + ueberstand in z_traufe) und flaeche_foto ergaenzen -> D."""
    seiten = {s: dict(gueltig=True, a_wand=0.0, a_aussen=float(ueberstand), z_wand=float(z_traufe) - 0.4, z_unten=float(z_traufe) - 0.2, z_oben=float(z_traufe),
                      ueberstand=float(ueberstand), fotos=int(fotos), el_bereich=[10, 40]) for s in ("-d", "+d", "-n", "+n")}
    D["traufe_foto"] = dict(gueltig=True, seiten=seiten, gueltige_seiten=list(seiten))
    D["flaeche_foto"] = dict(gueltig=True, z_traufe=float(z_traufe), z_fuss=float(z_fuss), fuss=dict(halb=float(fuss_halb), theta=None, quelle="Test (synthetisch)"),
                             c=float(c), familie=familie, fotos=int(fotos), fotos_gut=int(fotos), achse=list(D["o"]), **mehr)
    return D
