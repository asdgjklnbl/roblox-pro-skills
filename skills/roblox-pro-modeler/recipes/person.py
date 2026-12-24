# A person with a real skeleton: anyone the player can become (RigKit.wear) or meet (RigKit.npc). python scripts/forge.py make recipes/person.py -o out
import numpy as np
import people, paint as p, detail as D
from shapes import *
from blob import *
from model import Model
m = Model("ranger", "character", 15000, texture=1024); m.pages = 2
k = people.man_bones(m)                                                   # the bones of a grown person; the pieces below sit on them
wool, hide, dark = p.cloth("#3f5a4a"), p.leather("#6b4a30", .5), p.leather("#33261d", .4)
people.body(m, wool, hide, dark, pockets=False)                           # one closed skin with folds, gloves with fingers, boots
head = melt(.12, ball_(.27, .36, .33).move(0, 5.38, 0), ball_(.20, .20, .21).move(0, 5.14, -.11), ball_(.045, .08, .07).move(0, 5.30, -.33), limb((0, 5.1, .02), (0, 4.85, .05), .17, .20)); m.add("head", head.mesh(1500, 76), p.skin("#c98f66"))
for s in (-1, 1): m.add(f"eye{s}", ball(.045, 12, .03, .02).move(s * .11, 5.35, -.315), p.Paint("#1a1512", .15)); m.add(f"brow{s}", tube([(s * .05, 5.415, -.33), (s * .17, 5.43, -.295)], [.022, .012], 6), p.plain("#3a2416", .9))
hood = ball_(.40, .47, .47).move(0, 5.40, .05).join(limb((0, 5.55, .30), (0, 5.30, .62), .18, .05), .15).cut(ball_(.29, .40, .50).move(0, 5.28, -.34), .04).cut(ball_(.31, .42, .37).move(0, 5.34, .02), .02).join(melt(.12, limb((-.42, 4.86, .05), (.42, 4.86, .05), .20), limb((0, 4.84, -.22), (0, 4.84, .28), .20)).cut(ball_(.27, .5, .30).move(0, 5.0, -.02), .03), .06); m.add("hood", hood.mesh(1500, 84), p.cloth("#2f4438"), sharp=1.2)
a = np.linspace(0, TAU, 32, False); belt = lambda y, rx, rz, w: tube(np.stack([np.cos(a) * rx, y + 0 * a, np.sin(a) * rz + .03], 1), [(.028, w)] * 32, 8, closed=True)
m.add("belt", belt(3.44, .52, .385, .07), dark); m.add("buckle", D.buckle(.18, .15, .035).move(0, 3.44, -.385), p.bronze())
strap = people._torso().join(people._half().mirror(), .14).over(.01, .05).keep(block(.16, 2.2, 1.4, .02).turn(z=38).move(0, 4.15, 0), .01); m.add("strap", strap.mesh(700, 84), dark)
m.add("quiver", join(cyl(.16, 1.25, .13, bevel=.03, n=16), *[box(.02, .30, .10, .005).turn(y=j * 50).move(.07 * np.cos(j * 2.1), .78, .07 * np.sin(j * 2.1)) for j in range(5)]).turn(z=28).move(.12, 4.25, .52), hide)
k.bend("uniform", "glove*", "boot*", "sole*", "hood", "strap").bind("Head", "head", "eye*", "brow*").bind("Hips", "belt", "buckle").bind("Chest", "quiver")
m.stand()
