# Clothes for R6 and R15 at once: a painted shirt and trousers, and solid armour over them. python scripts/forge.py make recipes/outfit.py -o out
import paint as p
from gear import *
from wear import Outfit
o = Outfit("wanderer"); o.top(p.cloth("#e6ddc8"), sleeves=.9, neck="v"); o.jacket(p.leather("#5a3a26"), p.cloth("#8a2f2a"), open=.34, sleeves=.5); o.trousers(p.cloth("#2c3346")); o.belt(p.leather("#3a2417"), height=.18, buckle=p.gold()); o.shoes(p.leather("#3a2417"), height=.40)
g = Gear("wanderer_gear"); shoulders(g, p.steel("#9aa6b8"), p.gold()); bracers(g, p.steel("#9aa6b8"), p.gold()); hair(g, "spiky", "#3a2416", "#7a4a26"); cape(g, p.cloth("#8a2f2a"))
