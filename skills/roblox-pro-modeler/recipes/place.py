# A place: things stand on the ground, look the right way, keep the ways free, and the light tells the mood. python scripts/forge.py scene recipes/place.py -o out
import props as P
from scene import Scene
s = Scene("harbour_gate", light="morning", ground="grass", size=80, spawn=(0, 32))
s.path([(0, 36), (0, -6)], 6); s.add("well", P.well(), at=(0, -8)); s.row("lamp", P.lamp_post(), (-5, 24), (-5, 2), 2, face=(0, 12))
s.add("shop", P.house(), at=(-20, -6), face=(0, 4)); s.add("sign", P.sign("SHOP"), at=(-9, 6), face="spawn"); s.add("barrel", P.barrel(), beside="shop", side="right", gap=1); s.add("crate", P.crate(), at=(9, 0), turn=16); s.add("lantern", P.lantern(), on="crate"); s.add("chest", P.chest(), at=(12, -8), face=(2, 2), use=True)
s.scatter("tree", [P.tree(seed=i) for i in (1, 2)], 12, gap=5, edge=16, clear=4); s.scatter("bush", P.bush(), 8, gap=2); s.scatter("grass", P.grass_tuft(), 20, gap=1.4, clear=.6, solid=False)
s.way("spawn", "chest"); s.way("spawn", "well"); s.focus("well")
