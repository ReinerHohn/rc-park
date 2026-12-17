"""Wrapper: loch_gewaende.main mit gesetzten Schaltern (EBENE=loch|wand, ZWEI=dicht|innen|aussen), sonst Argumente wie die Kettenstufe."""
import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), "tools"))
import loch_gewaende as LG
LG.AUSSEN_IN_LOCHEBENE = os.environ.get("EBENE", "wand") == "loch"
LG.AUSSEN_ZWEIGIPFLIG = os.environ.get("ZWEI", "innen")
print("SCHALTER AUSSEN_IN_LOCHEBENE", LG.AUSSEN_IN_LOCHEBENE, "AUSSEN_ZWEIGIPFLIG", LG.AUSSEN_ZWEIGIPFLIG)
sys.exit(LG.main(sys.argv[1:]))
