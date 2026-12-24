"""How big things really are. 1 stud = 0.28 m, a player is about 5.5 studs tall (1.5 m) and the camera floats behind and above, so houses need real height or they look like toys.

REAL        how much each ready-made thing is enlarged from its drawing (props, town, wild and beasts do this by themselves). real=False or real=1 when you call one: the size of the drawing
USUAL       the usual height of things in studs, (smallest, largest): for your own models and for checking a map
studs(m)    metres -> studs             usual("street lamp") -> (12, 20) or None             judge("house", 14) -> a sentence when that is a wrong size, else None

Rules for own buildings: door 8-11 high and 4.5-7 wide, a storey 11-15, a window sill 3-3.5, a step 0.9-1.1, a road 14+, a path 7+, a table 3.2, a seat 1.9, a fence 4-5, a counter 3.8."""
STUD = .28; PLAYER = 5.5
studs = lambda m: m / STUD
REAL = dict(cottage=1.75, stall=1.45, tower=2.1, windmill=2.2, bridge=1.7, fountain=1.75, torii=1.95, ruin=1.9, cart=1.3, statue=1.7, gate=2.4, house=1.5,
    tree=2.2, pine=2.2, palm=2.1, oak=2.0, blossom=1.7, autumn=2.4, willow=2.4, spruce=2.4, dead=2.2, shroom=1.8, bush=1.7, rock=1.5, cliff=2.6, crystals=1.5, waterfall=2.5, log=1.7, fern=1.2, reeds=1.3, meadow=1.1,
    barrel=1.12, crate=1.15, chest=1.2, table=1.1, chair=1.1, bench=1.35, lamp_post=1.5, campfire=1.35, fence=1.3, sign=1.5, well=1.35, banner=1.5, mech=1.9, oni=1.4)
USUAL = {"front door": (7.5, 13), "door": (7.5, 14), "gate": (12, 60), "skyscraper": (150, 1200), "cottage": (26, 60), "house": (24, 70), "home": (24, 70), "hut": (15, 34), "shop": (15, 60), "store": (15, 60), "castle": (60, 400), "tower": (50, 300), "windmill": (40, 90), "church": (45, 220), "barn": (28, 60), "stall": (9, 15), "tent": (7, 16),
    "street lamp": (12, 26), "lamp post": (12, 26), "lamppost": (12, 26), "traffic light": (11, 24), "pine": (28, 110), "spruce": (28, 110), "oak": (24, 90), "palm": (24, 80), "tree": (18, 110), "bush": (2, 9), "fence": (3, 9), "bench": (2.4, 4.5), "chair": (3, 6), "table": (2.6, 4.2), "barrel": (2.8, 4.6), "crate": (2, 6), "chest": (1.8, 4),
    "well": (7, 15), "fountain": (8, 45), "statue": (8, 90), "bus": (10, 16), "truck": (8, 16), "car": (4.4, 8), "bed": (2, 6), "horse": (6, 10), "bridge": (3, 120), "sign": (5, 26)}
def usual(name):
    n = name.lower().replace("_", " "); w = "".join(c if c.isalpha() else " " for c in n).split(); j = " " + " ".join(w) + " "
    for k, v in USUAL.items():
        if f" {k} " in j or f" {k}s " in j: return v
    return None
def judge(name, height):
    r = usual(name)
    if not r or r[0] * .9 <= height <= r[1] * 1.1: return None
    return f"'{name}' is {height:.1f} studs high, a real one is {r[0]:g}-{r[1]:g} (a player is {PLAYER})" + (": it looks like a toy next to a player" if height < r[0] else "")
def enlarge(m, k):
    """makes a model k times as large before it is painted: every piece, hinge, socket and lamp. The painting still counts in the units of the drawing, so nothing in the pictures moves"""
    import numpy as np
    if abs(k - 1) < 1e-6: return m
    for p in m.pieces: p["mesh"] = p["mesh"].scale(k)
    if getattr(m, "skeleton", None): m.skeleton.scaled(k)
    m.sockets = {n: (a * k, d) for n, (a, d) in m.sockets.items()}; [l.update(at=l["at"] * k, reach=l["reach"] * k ** .8, bright=l["bright"] * k ** .4) for l in m.lamps]
    for u in m.units.values(): u["pivot"] = np.asarray(u["pivot"], float) * k; u.get("rest") is not None and u.update(rest=np.asarray(u["rest"], float) * k)
    m.want = {n: v * k if isinstance(v, (int, float)) else v for n, v in m.want.items()}; m.grown = getattr(m, "grown", 1.0) * k; return m
