"""The monster scenes of the front page, drawn with the skill's own renderer.

  python skills/roblox-pro-modeler/scripts/forge.py setup      once
  python showcase/shots.py dragon|phoenix|oni [out.png]        about half a minute each
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "roblox-pro-modeler", "scripts"))
import scene, art, bones, props as P, wild as N, render
from scene import Scene, _turn
def hero(name, at, turn, **k):
    I = art._body(dict(art.HEROES[name], **k)); low = min(i.V[:, 1].min() for i in I); return [i.moved(_turn(turn), (at[0], -low, at[1])) for i in I]
def beast(m, clip, t, at, turn, up=0.0, scale=1.0):
    m.finish(); C = bones.moves(m)[clip]; I = bones.skinned(m, C, t); return [i.moved(_turn(turn) * scale, (at[0], up, at[1])) for i in I]
def lair(light, ground, seed=3, z=1):
    """rocks behind the monster, nothing between it and the camera. z=-1 turns the place round, so that the sun falls on its face"""
    s = Scene("lair", light, ground, 120, spawn=(0, 40 * z), seed=seed, real=3); s.far("mountains")
    s.add("cliff", N.cliff(26, 20, 12), at=(-36, -34 * z), face=(0, 0), sink=.4); s.add("cliff", N.cliff(22, 15, 10, 2), at=(36, -38 * z), face=(0, 0), sink=.4)
    back = sorted((-56 * z, -16 * z)); s.scatter("rock", [P.rock(seed=i) for i in (1, 2)], 9, area=(-50, back[0], 50, back[1]), gap=3, clear=13, sink=.35); s.scatter("spruce", [N.spruce(seed=1), N.spruce(28, 3)], 20, area=(-58, back[0], 58, back[1]), gap=2, clear=14, sink=.3)
    s.scatter("meadow", [N.meadow(5, 1), N.meadow(5, 2)], 26, gap=.6, clear=.7, solid=False, sink=.02, scale=(.9, 1.3)); return s
def dragon():
    import epic
    s = lair("sunset", "grass", 3, -1); I = s.items(False) + beast(epic.dragon(), "fly", .30, (5, 3), 52, scale=1.45) + hero("knight", (-9.5, -13), 218); s.lamp((-2, 9, -9), "#ffb27a", 1.6, 34)
    return s, I, ((-9.0, 4.6, -30), (1.4, 9.0, 2))
def phoenix():
    import beasts
    s = lair("night", "stone", 5); I = s.items(False) + beast(beasts.phoenix(), "idle", .30, (0, -2), 196, up=5.2, scale=1.9) + hero("ronin", (6.5, 13), -24); s.lamp((0, 12, 2), "#ff7a26", 4.5, 50); s.lamp((1, 4, 7), "#ffb04a", 2.4, 26)
    return s, I, ((-5.5, 3.8, 30), (1.0, 9.6, -2))
def oni():
    import beasts
    s = lair("magic", "grass", 8, -1); I = s.items(False) + beast(beasts.oni(), "roar", .9, (3, 2), 24, scale=1.35) + hero("cyber" if "cyber" in art.HEROES else "ronin", (-8, -11), 214); s.lamp((-3, 8, -9), "#ffd2a0", 1.8, 32)
    return s, I, ((-7.5, 3.8, -25), (.6, 6.4, 1))
if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "dragon"; out = sys.argv[2] if len(sys.argv) > 2 else what + ".png"
    s, I, view = dict(dragon=dragon, phoenix=phoenix, oni=oni)[what](); s.picture(view, (1600, 900), items=I).save(out); print("saved", out)
