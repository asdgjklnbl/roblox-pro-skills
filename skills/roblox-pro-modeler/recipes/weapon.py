# A weapon of your own: draw its side view, give it a thickness. python scripts/forge.py make recipes/weapon.py -o out
# u runs forward to the point, v runs up. The palm is at (0, 0). Edge and spikes come from the outline, so change the points and look again.
import epic, paint as p
from shapes import *
from model import Model
m = Model("moon_blade", "weapon", 5000)
front, back = epic.grip_(m, 1.0, p.leather("#2a2140"), p.gold())                       # the grip, the hand, the two ends
blade = curve((front, -.20), (1.6, -.34), (2.8, -.62), (3.7, -.30), (4.1, .42), (3.2, .10), (2.2, .16), (1.3, .20), (front, .18), n=9)
m.add("blade", epic.cut(blade, .19, "blade", .16), p.steel("#c8d4f4", .1), sharp=1.3)
epic.both(m, "moon", epic.cut(crescent(.34, .9, .45).turn(200).move(2.7, -.16), .03, "flat").move(.088, 0, 0), p.neon("#8fb8ff"))
wing = curve((front - .10, 0), (front, .34), (front + .40, .74), (front + .26, .34), (front + .30, 0), n=8)
m.add("guard", epic.cut(wing + wing.mirror("y", False), .24, "round", .08), p.gold())
epic.both(m, "gem", ball(.13, 12, .13, .08).turn(y=90).move(.11, 0, -(front + .10)), p.gem("#6a9bff", .5), sharp=1.5)
m.add("pommel", ball(.17, 14).move(0, 0, -(back - .10)), p.gold())
m.socket("Tip", (0, .42, -4.1), (0, 0, -1)); m.socket("TrailTop", (0, .4, -4.0)); m.socket("TrailBottom", (0, 0, -front - .2))
