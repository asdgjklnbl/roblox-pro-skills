# A creature: soft bodies that melt into each other, then eyes, horns and claws as own pieces. python scripts/forge.py make recipes/creature.py -o out
import blob as B, paint as p
from shapes import *
from model import Model
m = Model("swamp_troll", "character", 9000)
skin = p.Paint("#5f8a4a", .6, layers=[p.vary(.14, .9), p.spots("#3f6a3a", .5, .5, .3), p.shade(.42, .2, .1), p.edges("#9cc47a", .05, .4, .3)])
body = B.ball_(1.55, 1.7, 1.25).move(0, 3.3, 0).join(B.ball_(1.0, .95, .95).move(0, 5.3, -.75), .45).join(B.ball_(1.25, .8, 1.0).move(0, 2.0, 0), .5)
for s in (-1, 1):
    body = body.join(B.limb((s * 1.4, 4.4, 0), (s * 2.3, 2.6, -.2), .62, .48), .4).join(B.limb((s * 2.3, 2.6, -.2), (s * 2.1, 1.1, -1.0), .52, .62), .2)
    body = body.join(B.limb((s * .75, 1.8, 0), (s * .95, .5, 0), .68, .56), .3).join(B.ball_(.62, .38, .85).move(s * .95, .36, -.3), .2)
    m.add(f"eye{s}", ball(.17, 12).move(s * .36, 5.55, -1.52), p.Paint("#ffd23a", .15, 0, .8)); m.add(f"pupil{s}", ball(.08, 10).move(s * .37, 5.55, -1.66), p.Paint("#120c08", .2))
    m.add(f"tusk{s}", tube([(s * .34, 4.86, -1.45), (s * .44, 5.0, -1.72), (s * .42, 5.34, -1.80)], [.12, .10, .02], 10, smooth=4), p.Paint("#f4e8c8", .4)); m.add(f"ear{s}", cone(.24, .9, 10).turn(z=-s * 72).move(s * 1.25, 5.5, -.6), skin)
    for i in range(3): m.add(f"claw{s}{i}", cone(.11, .42, 8).turn(x=-120).move(s * (1.9 + .22 * i), .72, -1.55), p.Paint("#2e2620", .4))
m.add("body", body.mesh(5200, 96), skin, sharp=1.2)
m.add("brow", tube([(-.62, 5.72, -1.38), (0, 5.62, -1.66), (.62, 5.72, -1.38)], [.14, .19, .14], 10, smooth=4), skin)
m.add("belt", torus(1.42, .20, 28, 8, "y").scale(1, 1.1, .86).move(0, 2.45, 0), p.leather("#4a3020")); m.add("skull", ball(.34, 12).scale(1, 1, .7).move(0, 2.45, -1.32), p.bone() if hasattr(p, "bone") else p.Paint("#e8dcc0", .5))
# the skeleton: without it the creature is a statue. Then m.moves() walks, runs, attacks, is hit and dies, and RigKit.npc puts it into the game alive
k = m.bones("man"); k.opt.update(style="heavy", arms_out=18, does=("punch", "slam", "stomp", "roar", "hit", "stagger", "die"))
k.bone("Hips", (0, 2.0, 0), (0, 2.7, 0), None, 1.1); k.bone("Spine", (0, 2.7, 0), (0, 3.4, 0), "Hips", 1.2); k.bone("Chest", (0, 3.4, 0), (0, 4.5, 0), "Spine", 1.4); k.bone("Neck", (0, 4.5, -.1), (0, 4.8, -.5), "Chest", .8); k.bone("Head", (0, 4.9, -.6), (0, 5.8, -.9), "Neck", .9)
k.both("UpperArm", (1.4, 4.4, 0), (2.3, 2.6, -.2), "Chest", .55); k.both("LowerArm", (2.3, 2.6, -.2), (2.13, 1.35, -.86), "*UpperArm", .5); k.both("Hand", (2.13, 1.35, -.86), (2.05, .8, -1.3), "*LowerArm", .55)
k.both("UpperLeg", (.75, 1.8, 0), (.86, 1.1, -.1), "Hips", .6); k.both("LowerLeg", (.86, 1.1, -.1), (.95, .5, 0), "*UpperLeg", .55); k.both("Foot", (.95, .5, 0), (.95, .3, -.8), "*LowerLeg", .5)
k.bind("Head", "eye*", "pupil*", "tusk*", "ear*", "brow").bind("Hips", "belt", "skull")
m.stand()
