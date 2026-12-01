#!/usr/bin/env python3
"""dv_stm.py <tools> <dreiervergleich-Argumente...> - Huelle NUR fuer den Messplatz (nicht im Repo): dreiervergleich.py mit Stoermaske.
Grund: dreiervergleich misst ueber ein Spiegel-Objekt '_dv_<objekt>_<pid>' (dreiervergleich.py:49); teil_fotoform sucht die Maske unter
<stoermaske_dir>/<a.objekt>/<foto>.png (teil_fotoform.py:327) -> mit Spiegelnamen wird NIE eine Maske gefunden (alle Fotos unmaskiert, nur WARNUNG).
Hier wird nur der Objektname fuer die Maskensuche zurueckuebersetzt; Messung/Metrik unveraendert. Schalter kommen aus RCPARK_STOERMASKE(_DIR)."""
import sys, os, re, runpy
tools = sys.argv[1]; sys.path.insert(0, tools)
import foto_stoermaske as FS
_orig = FS.maske_laden
def maske_laden(objekt, nr, W, H_, ausgabe=FS.CACHE):
    return _orig(re.sub(r"^_dv_(.+)_\d+$", r"\1", objekt), nr, W, H_, ausgabe)
FS.maske_laden = maske_laden
dv = os.path.join(tools, "versuche", "dreiervergleich_1128", "dreiervergleich.py"); sys.argv = [dv] + sys.argv[2:]
runpy.run_path(dv, run_name="__main__")
