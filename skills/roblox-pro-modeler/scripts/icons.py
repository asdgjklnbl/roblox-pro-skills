"""Icons for buttons, currencies, skills and menus. Every icon is a list of (Shape, tone) inside -1..1, y up. tone: main, light, dark, or a colour.
draw(name, size, color, style) -> PIL picture RGBA. style: flat (one colour, for small signs), line (outline only), and the painted ones: tone (thin edge), chunky (thick dark outline), glow.
Painted = every layer is a rounded body lit from the top left, throws its shadow on the layers below, has a warm light side, a cool dark side, a shine and light from below"""
import math
import numpy as np
from shapes import *
from shapes import _a
from paint import rgb, shift

_s = lambda *p: poly(*p)
_bar = lambda x, y, w, h, r=.05, t=0: rect(w, h, r).turn(t).move(x, y)
def _wedge(a, b, r=1.2, n=16): t = np.radians(np.linspace(a, b, n)); return poly((0, 0), *[(math.cos(q) * r, math.sin(q) * r) for q in t])
def _arc(r, w, a, b): return (disc(r + w / 2, 48) - disc(r - w / 2, 48)) & _wedge(a, b, 2.5, 40)
_all = lambda L, f: [(f(s), t) for s, t in L]


def sword(): return _all([(_s((-.13, -.30), (.13, -.30), (.13, .72), (0, .98), (-.13, .72)), "light"), (_s((0, -.30), (.13, -.30), (.13, .72), (0, .98)), "main"), (_bar(0, -.36, .72, .16, .07), "dark"), (_bar(0, -.62, .15, .40, .04), "dark"), (disc(.13).move(0, -.86), "main")], lambda q: q.turn(-45))
def swords(): return _all(sword(), lambda q: q.mirror(keep=False)) + sword()
def axe(): return _all([(_bar(0, -.05, .17, 1.85, .07), "dark"), (curve((.05, .80), (.62, .92), (.80, .45), (.62, -.02), (.05, .12)), "main"), (curve((.60, .92), (.80, .45), (.62, -.02), (.70, .45)), "light"), (curve((-.05, .70), (-.38, .72), (-.42, .45), (-.36, .20), (-.05, .24)), "main")], lambda q: q.turn(-28).scale(.95))
def bow(): return _all([(_arc(.95, .17, -68, 68).move(-.45, 0), "main"), (_bar(-.10, 0, .05, 1.72, .01), "light"), (_bar(-.05, 0, 1.5, .08, .02), "dark"), (_s((.62, .20), (.98, 0), (.62, -.20)), "light"), (_s((-.80, .16), (-.60, 0), (-.80, -.16), (-.98, -.16), (-.82, 0), (-.98, .16)), "light")], lambda q: q.turn(45))
def wand(): return [(_bar(-.18, -.20, .17, 1.45, .07, -45), "dark"), (star(4, .52, .32).move(.42, .42), "light"), (star(4, .20, .32).move(-.25, .70), "main"), (star(4, .18, .32).move(.78, -.20), "main")]
def hammer(): return _all([(_bar(0, -.25, .20, 1.35, .07), "dark"), (_bar(0, .55, 1.15, .52, .10), "main"), (_bar(0, .70, 1.15, .20, .08), "light")], lambda q: q.turn(-35))
def gun(): return [(_s((-.92, .42), (.92, .42), (.92, .08), (.02, .08), (-.08, -.62), (-.52, -.62), (-.42, .08), (-.92, .08)).round(.05), "main"), (_bar(0, .34, 1.84, .15, .04), "light"), (rect(.34, .26, .12).move(.18, -.06) - rect(.20, .14, .06).move(.18, -.05), "dark")]
def shield(): a = curve((0, .92), (.78, .66), (.72, -.10), (0, -.96), (-.72, -.10), (-.78, .66)); return [(a, "dark"), (a.grow(-.14), "main"), (a.grow(-.14) & rect(1, 2.2).move(-.5, 0), "light")]
def fist(): return [(rect(1.35, 1.0, .28).move(.02, -.02), "main")] + [(rect(.31, .62, .14).move(x, .38), "light") for x in (-.46, -.13, .20, .53)] + [(rect(.95, .30, .14).move(-.10, -.20), "dark"), (rect(.90, .24, .11).move(-.12, -.17), "light"), (_bar(.02, -.70, .86, .34, .08), "dark")]
def heart_(): h = heart(1.9).round(.03); return [(h, "main"), (disc(.17, 20, .13).turn(35).move(-.42, .42), "light")]
def star_(): s = star(5, 1.02, .52).round(.07); return [(s, "main"), (s.scale(.62), "light")]
def coin(): return [(disc(.95, 48), "dark"), (disc(.83, 48), "main"), (disc(.62, 48) - disc(.54, 48), "dark"), (star(5, .42, .5).round(.03), "light")]
def cash(): return [(rect(1.8, 1.05, .12), "dark"), (rect(1.62, .87, .06), "main"), (disc(.30, 32), "light")] + [(disc(.09, 12).move(x, 0), "light") for x in (-.62, .62)]
def gem(): return [(_s((-.55, .72), (.55, .72), (.95, .25), (0, -.92), (-.95, .25)), "main"), (_s((-.55, .72), (-.28, .25), (-.95, .25)), "light"), (_s((-.28, .25), (0, .72), (.28, .25)), "light"), (_s((.28, .25), (.95, .25), (0, -.92)), "dark"), (_s((.55, .72), (.95, .25), (.28, .25)), "main")]
def cart(): return [(_s((-1, .72), (-.70, .72), (-.60, .42), (.95, .42), (.72, -.30), (-.50, -.30), (-.78, .55), (-1, .55)).round(.03), "main"), (_bar(.08, -.44, 1.22, .13, .05), "dark"), (disc(.17).move(-.35, -.75), "dark"), (disc(.17).move(.55, -.75), "dark")] + [(_bar(x, .07, .07, .42, .02), "light") for x in (-.28, .10, .48)]
def bag(): b = curve((-.52, .28), (.52, .28), (.82, -.45), (.45, -.92), (-.45, -.92), (-.82, -.45)); return [(b, "main"), (_arc(.34, .15, 0, 180).move(0, .40), "dark"), (_bar(0, .28, 1.10, .20, .08), "dark"), (rect(.55, .42, .09).move(0, -.42), "light"), (_bar(0, -.40, .13, .22, .04), "dark")]
def chest(): return [(rect(1.75, .80, .08).move(0, -.38), "main"), (curve((-.87, .08), (-.78, .62), (0, .78), (.78, .62), (.87, .08)), "light"), (_bar(0, .05, 1.82, .13, .03), "dark"), (rect(.36, .46, .07).move(0, -.03), "dark"), (disc(.08).move(0, -.03), "light")] + [(_bar(x, -.38, .16, .80, .02), "dark") for x in (-.66, .66)]
def gift(): return [(rect(1.45, 1.0, .07).move(0, -.40), "main"), (rect(1.75, .38, .08).move(0, .22), "light"), (_bar(0, -.22, .28, 1.32, .02), "dark"), (curve((0, .40), (-.52, .95), (-.72, .52)), "dark"), (curve((0, .40), (.52, .95), (.72, .52)), "dark")]
def cog():
    g = disc(.68, 40)
    for i in range(8): g = g + _s((-.19, .55), (.19, .55), (.13, 1.0), (-.13, 1.0)).turn(45 * i)
    return [(g.round(.03) - disc(.29, 28), "main"), (disc(.48, 32) - disc(.39, 32), "dark")]
def lock(): return [(_arc(.40, .20, 0, 180).move(0, .18) + _bar(-.40, .10, .20, .3, .01) + _bar(.40, .10, .20, .3, .01), "light"), (rect(1.35, 1.02, .16).move(0, -.40), "main"), (disc(.16).move(0, -.28) + _bar(0, -.52, .13, .36, .04), "dark")]
def close(): return [((_bar(0, 0, 1.9, .40, .10, 45) + _bar(0, 0, 1.9, .40, .10, -45)), "main")]
def check(): return [(_s((-.90, -.02), (-.58, .30), (-.22, -.08), (.62, .74), (.92, .42), (-.22, -.72)).round(.05), "main")]
def plus(): return [(_bar(0, 0, 1.7, .48, .10) + _bar(0, 0, .48, 1.7, .10), "main")]
def minus(): return [(_bar(0, 0, 1.7, .48, .10), "main")]
def trophy(): return [(_arc(.36, .16, 0, 360).move(-.58, .38), "dark"), (_arc(.36, .16, 0, 360).move(.58, .38), "dark"), (curve((-.60, .90), (.60, .90), (.52, .20), (.14, -.18), (-.14, -.18), (-.52, .20)), "main"), (_bar(-.30, .48, .15, .60, .07, 4), "light"), (_bar(0, -.36, .22, .46, .02), "dark"), (rect(1.0, .30, .07).move(0, -.74), "main")]
def crown(): return [(_s((-.90, .55), (-.45, .05), (0, .85), (.45, .05), (.90, .55), (.72, -.45), (-.72, -.45)).round(.02), "main"), (_bar(0, -.60, 1.46, .28, .07), "dark")] + [(disc(.13).move(x, y), "light") for x, y in ((-.90, .60), (0, .90), (.90, .60))] + [(disc(.10).move(x, -.60), "light") for x in (-.4, 0, .4)]
def bolt(): return [(_s((.22, 1.0), (-.68, -.12), (-.08, -.12), (-.28, -1.0), (.70, .22), (.08, .22), (.46, 1.0)).round(.02), "main"), (_s((.22, 1.0), (-.68, -.12), (-.40, -.12), (.40, .92)), "light")]
def fire(): return [(curve((.10, 1.0), (.18, .52), (.62, .22), (.70, -.42), (.30, -.92), (-.30, -.92), (-.72, -.42), (-.52, .12), (-.36, .02), (-.22, .55)), "main"), (curve((.06, .20), (.36, -.32), (.24, -.82), (-.24, -.82), (-.36, -.40), (-.10, -.22)), "light")]
def drop(): return [(curve((0, .98), (.40, .28), (.66, -.30), (.36, -.88), (-.36, -.88), (-.66, -.30), (-.40, .28)), "main"), (_arc(.40, .14, 185, 250).move(0, -.32), "light")]
def leaf(): return [(curve((-.80, -.78), (-.72, .20), (0, .80), (.90, .88), (.80, -.05), (.18, -.72)), "main"), (_bar(-.02, 0, .09, 2.0, .03, -47), "dark")]
def skull(): return [(disc(.80, 36, .74).move(0, .22) + rect(.86, .60, .14).move(0, -.52), "main"), (disc(.23, 20, .26).move(-.33, .10), "dark"), (disc(.23, 20, .26).move(.33, .10), "dark"), (_s((0, -.12), (.12, -.34), (-.12, -.34)), "dark")] + [(_bar(x, -.68, .07, .28, .01), "dark") for x in (-.2, 0, .2)]
def ghost(): return [(curve((-.70, -.20), (-.62, .60), (0, .95), (.62, .60), (.70, -.20), (.74, -.90), (.40, -.62), (.14, -.92), (-.14, -.62), (-.42, -.92), (-.74, -.80)), "main"), (disc(.13, 16, .18).move(-.24, .30), "dark"), (disc(.13, 16, .18).move(.28, .30), "dark")]
def map_(): return [(_s((-.92, .62), (-.32, .82), (-.32, -.62), (-.92, -.82)), "light"), (_s((-.32, .82), (.32, .62), (.32, -.82), (-.32, -.62)), "main"), (_s((.32, .62), (.92, .82), (.92, -.62), (.32, -.82)), "light"), (disc(.24).move(.12, .22) + _s((-.10, .14), (.34, .14), (.12, -.32)), "dark")]
def scroll(): return [(rect(1.15, 1.55, .04), "light"), (rect(1.55, .34, .16).move(0, .78), "main"), (rect(1.55, .34, .16).move(0, -.78), "main")] + [(_bar(0, y, .78, .11, .04), "dark") for y in (.32, .05, -.22)]
def book(): return [(rect(1.45, 1.75, .12), "main"), (_bar(-.55, 0, .22, 1.75, .04), "dark"), (_bar(.14, .38, .70, .16, .04), "light"), (_bar(.14, .08, .50, .13, .04), "light")]
def play(): return [(_s((-.58, .88), (.88, 0), (-.58, -.88)).round(.08), "main")]
def pause(): return [(_bar(-.36, 0, .42, 1.5, .08) + _bar(.36, 0, .42, 1.5, .08), "main")]
def home(): return [(rect(1.25, 1.0, .05).move(0, -.38), "light"), (_s((-1.0, .02), (0, .95), (1.0, .02), (.82, -.16), (0, .60), (-.82, -.16)).round(.03), "main"), (_s((-.62, .10), (0, .66), (.62, .10)), "light"), (rect(.36, .56, .04).move(0, -.60), "dark")]
def user(): return [(disc(.40, 32).move(0, .48), "main"), (curve((-.78, -.90), (-.66, -.28), (0, -.02), (.66, -.28), (.78, -.90)), "main")]
def users(): return [(q.scale(.72).move(x, y), t) for x, y, t in ((-.48, .16, "dark"), (.48, .16, "dark"), (0, -.18, "main")) for q, _ in user()]
def bell(): return [(curve((-.80, -.52), (-.55, -.20), (-.50, .42), (0, .82), (.50, .42), (.55, -.20), (.80, -.52)), "main"), (disc(.18).move(0, -.70), "dark"), (disc(.12).move(0, .86), "dark")]
def sound(): return [(_s((-.90, .32), (-.50, .32), (0, .78), (0, -.78), (-.50, -.32), (-.90, -.32)).round(.02), "main"), (_arc(.42, .16, -55, 55).move(.02, 0), "light"), (_arc(.80, .16, -52, 52).move(.02, 0), "light")]
def music(): return [(_bar(-.35, .20, .16, 1.30, .02) + _bar(.55, .32, .16, 1.30, .02) + _s((-.43, .85), (.63, 1.0), (.63, .68), (-.43, .53)), "main"), (disc(.28, 20, .22).move(-.52, -.50), "main"), (disc(.28, 20, .22).move(.38, -.36), "main")]
def right(): return [(_s((-.35, .90), (.55, 0), (-.35, -.90), (-.62, -.62), (0, 0), (-.62, .62)).round(.05), "main")]
def left(): return _all(right(), lambda q: q.mirror(keep=False))
def up(): return _all(right(), lambda q: q.turn(90))
def down(): return _all(right(), lambda q: q.turn(-90))
def back(): return [(_s((-.98, .10), (-.20, .80), (-.20, .38), (.52, .38), (.90, 0), (.90, -.62), (.56, -.62), (.56, -.18), (.36, -.02), (-.20, -.02), (-.20, -.60)).round(.03), "main")]
def refresh(): return [(_arc(.66, .24, 60, 330), "main"), (_s((.10, .98), (.72, .66), (.22, .16)), "main")]
def potion(): return [(_bar(0, .62, .34, .50, .03), "light"), (_bar(0, .86, .52, .17, .06), "dark"), (disc(.68, 36).move(0, -.24), "light"), (disc(.56, 36).move(0, -.24) & rect(2, 1).move(0, -.56), "main"), (disc(.09).move(.16, -.32), "light"), (disc(.06).move(-.12, -.50), "light")]
def key(): return _all([(disc(.42, 32).move(0, .50) - disc(.20, 24).move(0, .50), "main"), (_bar(0, -.38, .20, 1.10, .03), "main"), (_bar(.22, -.80, .32, .17, .02) + _bar(.19, -.48, .26, .17, .02), "dark")], lambda q: q.turn(-40))
def target(): return [(disc(.92, 48) - disc(.70, 48), "main"), (disc(.48, 40) - disc(.28, 32), "main"), (disc(.13, 20), "dark")]
def cross_(): return [(disc(.62, 48) - disc(.50, 48), "main")] + [(_bar(0, .74, .12, .46, .02).turn(90 * i), "main") for i in range(4)] + [(disc(.07), "main")]
def boot(): return [(curve((-.42, .85), (.16, .85), (.20, .10), (.78, -.18), (.90, -.62), (-.48, -.62), (-.52, .20)), "main"), (_bar(.20, -.74, 1.42, .20, .05), "dark"), (_bar(-.12, .72, .66, .18, .05), "light")]
def wing(): return [(curve((-.85, -.70), (-.72, .20), (-.10, .82), (.92, .85), (.60, .42), (.78, .20), (.36, -.04), (.42, -.28), (-.05, -.42), (-.30, -.80)), "main"), (_s((-.60, -.10), (-.10, .48), (.62, .66), (.05, .30)), "light")]
def paw(): return [(curve((-.52, -.55), (-.40, -.02), (0, .16), (.40, -.02), (.52, -.55), (.18, -.72), (-.18, -.72)), "main")] + [(disc(.19, 20, .25).turn(t).move(x, y), "main") for x, y, t in ((-.68, .20, 18), (-.26, .62, 6), (.26, .62, -6), (.68, .20, -18))]
def egg(): e = curve((0, .95), (.48, .40), (.68, -.25), (.42, -.82), (-.42, -.82), (-.68, -.25), (-.48, .40)); z = _s((-.9, -.10), (-.45, .14), (-.15, -.10), (.15, .14), (.45, -.10), (.9, .14), (.9, -.20), (.45, -.42), (.15, -.18), (-.15, -.42), (-.45, -.18), (-.9, -.42)); return [(e, "light"), (z & e, "main")]
def clock(): return [(disc(.92, 48), "dark"), (disc(.76, 48), "light"), (_bar(0, .24, .13, .56, .04) + _bar(.20, -.02, .48, .13, .04), "dark")]
def flag(): return [(_bar(-.70, 0, .17, 1.9, .06), "dark"), (curve((-.60, .85), (0, .72), (.85, .85), (.70, .40), (.85, -.05), (0, -.12), (-.60, .02)), "main")]
def eye(): return [(curve((-.98, 0), (-.45, .46), (.45, .46), (.98, 0), (.45, -.46), (-.45, -.46)), "light"), (disc(.36, 32), "main"), (disc(.16, 24), "dark")]
def dice(): return [(rect(1.6, 1.6, .26), "main")] + [(disc(.16, 20).move(x, y), "light") for x, y in ((-.42, .42), (.42, .42), (0, 0), (-.42, -.42), (.42, -.42))]
def car(): return [(curve((-.70, .06), (-.45, .56), (.35, .56), (.66, .06)), "light"), (rect(1.86, .52, .16).move(0, -.10), "main"), (disc(.24).move(-.50, -.38), "dark"), (disc(.24).move(.50, -.38), "dark"), (disc(.10).move(-.50, -.38), "light"), (disc(.10).move(.50, -.38), "light")]
def fish(): return [(curve((-.35, 0), (.10, .50), (.70, .36), (.98, 0), (.70, -.36), (.10, -.50)), "main"), (_s((-.20, 0), (-.92, .52), (-.74, 0), (-.92, -.52)), "dark"), (disc(.09).move(.62, .10), "light")]
def anchor(): return [(_arc(.20, .14, 0, 360).move(0, .74), "main"), (_bar(0, -.08, .18, 1.42, .02) + _bar(0, .34, .92, .16, .04), "main"), (_arc(.70, .20, 200, 340).move(0, -.06), "main"), (_s((-.95, -.18), (-.52, -.10), (-.80, -.52)), "main"), (_s((.95, -.18), (.52, -.10), (.80, -.52)), "main")]
def pet(): return [(curve((-.80, .85), (-.72, .10), (-.62, -.50), (0, -.82), (.62, -.50), (.72, .10), (.80, .85), (.34, .52), (-.34, .52)), "main"), (disc(.12, 16, .16).move(-.30, .02), "dark"), (disc(.12, 16, .16).move(.30, .02), "dark"), (_s((-.12, -.28), (.12, -.28), (0, -.42)), "dark")]
def infinity(): return [(_arc(.36, .22, 0, 360).move(-.48, 0) + _arc(.36, .22, 0, 360).move(.48, 0), "main")]
def info(): return [(disc(.95, 48), "main"), (_bar(0, -.18, .24, .78, .06) + disc(.15).move(0, .48), "light")]
def warn(): return [(_s((0, .92), (1.0, -.80), (-1.0, -.80)).round(.10), "main"), (_bar(0, .06, .20, .66, .06) + disc(.12).move(0, -.52), "dark")]
def menu(): return [(_bar(0, y, 1.6, .28, .10), "main") for y in (.55, 0, -.55)]


def robux(): h = poly(*[(math.sin(math.radians(60 * i)) * .98, math.cos(math.radians(60 * i)) * .98) for i in range(6)]).round(.08); return [(h - rect(.52, .52, .04), "main"), ((h.grow(-.16) - h.grow(-.27)), "dark")]


# natural colours (main, light, dark) so that a bag full of things does not look like one stamp
NATURE = dict(sword=("#b9cbe0", "#ffffff", "#8a5a2c"), swords=("#b9cbe0", "#ffffff", "#8a5a2c"), axe=("#a9b8cb", "#f4f8ff", "#7d4f28"), bow=("#b9783c", "#f2e6cc", "#dfe6ef"), wand=("#ffe27a", "#ffffff", "#7a4bd0"), hammer=("#9fb0c6", "#e4ecf7", "#8a5a30"), gun=("#5d6a80", "#a9b7cc", "#2c3444"), shield=("#3f8ef0", "#a8d2ff", "#d9e2ee"), fist=("#ff9a5c", "#ffd9b0", "#c23b34"), heart=("#ff4257", "#ffd0d6", "#b01c36"), star=("#ffc428", "#fff0a8", "#c98612"), coin=("#ffc428", "#fff0a8", "#d98e12"), cash=("#58c860", "#d9f8c8", "#2f8a3e"), gem=("#2fc6ff", "#c8f4ff", "#1583d8"), cart=("#ffffff", "#c9d6ea", "#7d8ba6"), bag=("#c9793a", "#f0c98a", "#7f431c"), chest=("#c47a34", "#e2a154", "#5f3512"), gift=("#ff4f63", "#ff8a98", "#ffd23e"), gear=("#c3cede", "#ffffff", "#7f8ca3"), lock=("#ffc428", "#dfe6f0", "#6a4a12"), check=("#5fe06a", "#ffffff", "#2a9a3a"), trophy=("#ffc428", "#fff3b8", "#d18a14"), crown=("#ffc428", "#ff5a6e", "#c8800f"), bolt=("#ffd52e", "#fff6b0", "#e09a10"), fire=("#ff6a1f", "#ffd84a", "#c42c10"), drop=("#36a8ff", "#d2f0ff", "#1a6cc8"), leaf=("#5cc84a", "#c8f5a8", "#2f8434"), skull=("#f0ead8", "#ffffff", "#3a3440"), ghost=("#e8f0ff", "#ffffff", "#4b567a"), map=("#e8c98c", "#fbe9bf", "#d2463a"), scroll=("#d9a95e", "#fff0cf", "#a5774a"), book=("#8a4fd8", "#f2e0ff", "#5a2c9c"), bell=("#ffc428", "#fff0a8", "#c98612"), potion=("#ff4a78", "#ffd4e2", "#9a6236"), key=("#ffc83a", "#fff0a8", "#cf8f18"), target=("#ff4a4a", "#ffffff", "#b01c2c"), boot=("#b8733a", "#efc58a", "#5f3617"), wing=("#e6f2ff", "#ffffff", "#93b4dc"), paw=("#ff9f5a", "#ffd9b0", "#b85c22"), egg=("#4fc3f0", "#fff6e2", "#2a86c0"), clock=("#ffc428", "#ffffff", "#2c3a58"), flag=("#ff4a4a", "#ffd0d0", "#8a5a30"), eye=("#3a9cff", "#ffffff", "#14233f"), dice=("#ff5a5a", "#ffffff", "#b02a30"), car=("#ff4a4a", "#bfe8ff", "#2a3144"), fish=("#36b4ff", "#ffffff", "#ff9f3a"), pet=("#ffa04a", "#ffd9a8", "#3a2440"), home=("#ff6a4a", "#fff0d8", "#8a5230"), music=("#b46bff", "#ecd8ff", "#7a3cc8"), sound=("#4fb4ff", "#d8f0ff", "#2470b8"), users=("#6fb8ff", "#d8ecff", "#3a78c0"), user=("#6fb8ff", "#d8ecff", "#3a78c0"), warn=("#ffc428", "#fff0a8", "#5a3a08"), robux=("#ffffff", "#ffffff", "#c9d3e2"))
NAMES = dict(robux=robux, sword=sword, swords=swords, axe=axe, bow=bow, wand=wand, hammer=hammer, gun=gun, shield=shield, fist=fist, heart=heart_, star=star_, coin=coin, cash=cash, gem=gem, cart=cart, bag=bag, chest=chest, gift=gift, gear=cog, lock=lock, close=close, check=check, plus=plus, minus=minus, trophy=trophy, crown=crown, bolt=bolt, fire=fire, drop=drop, leaf=leaf, skull=skull, ghost=ghost, map=map_, scroll=scroll, book=book, play=play, pause=pause, home=home, user=user, users=users, bell=bell, sound=sound, music=music, right=right, left=left, up=up, down=down, back=back, refresh=refresh, potion=potion, key=key, target=target, crosshair=cross_, boot=boot, wing=wing, paw=paw, egg=egg, clock=clock, flag=flag, eye=eye, dice=dice, car=car, fish=fish, anchor=anchor, pet=pet, infinity=infinity, info=info, warn=warn, menu=menu)
_made = {}
def draw(name, size=64, color="#ffffff", style="tone", edge="#1a1420", rim=.13):
    k = (name, int(size), str(color), style, str(edge), rim)
    if k in _made: return _made[k]
    import draw as D
    c = D.Canvas(int(size)); L = NAMES[name](); m = .80 if style in ("chunky", "glow") else .92; L = [(s.scale(m), t) for s, t in L]; whole = L[0][0]
    for s, _ in L[1:]: whole = whole + s
    if color == "nature": color = NATURE.get(name, "#ffffff")
    if isinstance(color, str): tone = dict(main=rgb(color), light=rgb(shift(color, .42)), dark=rgb(color) * .52)
    else: tone = {a: rgb(b) for a, b in zip(("main", "light", "dark"), color)}; color = color[0]
    if style == "flat":
        a = c.mask(whole); inner = np.zeros_like(a)
        for s, t in L[1:]:
            if t == "dark": inner = np.maximum(inner, c.mask(s) * (c.mask(L[0][0].grow(-.02)) > .5))
        c.over(color, a * (1 - inner * .75))
    elif style == "line": c.over(color, np.clip(c.mask(whole) - c.mask(whole.grow(-.13)), 0, 1))
    else: _made[k] = painted(L, tone, int(size), style, edge, rim if style == "chunky" else rim * .38); return _made[k]
    _made[k] = c.image; return _made[k]
def blur(A, r):
    """soft: three box filters, any radius costs the same"""
    r = max(1, int(round(r * .59))); q = 2 * r + 1
    for ax in (0, 1) * 2: P = np.pad(A, [(r + 1, r) if a == ax else (0, 0) for a in range(A.ndim)], mode="edge"); C = np.cumsum(P, ax, dtype=np.float32); A = (np.take(C, range(q, C.shape[ax]), ax) - np.take(C, range(0, C.shape[ax] - q), ax)) / q
    return A
def _move(A, x, y): x, y = int(round(x)), int(round(y)); o = np.zeros_like(A); h, w = A.shape[:2]; o[max(y, 0):h + min(y, 0), max(x, 0):w + min(x, 0)] = A[max(-y, 0):h + min(-y, 0), max(-x, 0):w + min(-x, 0)]; return o
def tint(c, warm):
    """a painter does not take black for the shade: light goes towards yellow, shade towards blue and stays colourful"""
    import colorsys
    c = np.clip(np.asarray(c, np.float32), 0, 1); grey = 1 - min(1, float(c.max() - c.min()) / .22)
    if grey > 0:                                                                                     # white and grey things keep a soft, slightly blue shade
        g = c + (1 - c) * warm * .8 if warm > 0 else c * (1 + warm * np.array([.72, .62, .44], np.float32))
        if grey >= 1: return g.astype(np.float32)
        return (g * grey + _tint(c, warm) * (1 - grey)).astype(np.float32)
    return _tint(c, warm)
def _tint(c, warm):
    import colorsys
    h, l, s = colorsys.rgb_to_hls(*[float(v) for v in np.clip(c, 0, 1)]); to = .14 if warm > 0 else .68; d = (to - h + .5) % 1 - .5; h = (h + d * min(abs(warm) * .28, .12 / max(abs(d), 1e-6))) % 1; l = l + (1 - l) * warm * .62 if warm > 0 else l * (1 + warm * .74); return np.array(colorsys.hls_to_rgb(h, min(max(l, 0), 1), min(1, s * (1 + .18 * abs(warm)))), np.float32)
def body(m, col, S, high=1.0, gloss=1.0):
    """a flat mask becomes a rounded, lit body -> colour picture"""
    h = sum(w * blur(m, S * r) for w, r in ((.30, .012), (.30, .030), (.24, .065), (.16, .12))) * m; gy, gx = np.gradient(h); k = S * .155 * high; n = np.stack([-gx * k, -gy * k, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); lt = np.array([-.42, -.62, .66], np.float32); t = n @ lt - .66
    y = np.linspace(.16, -.20, S)[:, None]; t = t * 1.35 + y; hi, lo, dark = tint(col, .62), tint(col, -.44), tint(col, -.74); a = np.clip(t / .46, 0, 1)[..., None]; b = np.clip(-t / .40, 0, 1)[..., None]; e = np.clip((-t - .40) / .45, 0, 1)[..., None]; C = col * (1 - a) + hi * a; C = C * (1 - b) + lo * b; C = C * (1 - e) + dark * e
    q = n @ (np.array([-.24, -.40, .885], np.float32)); sp = np.clip((q - .965) / .03, 0, 1) * np.clip(np.hypot(gx, gy) * k * 5, 0, 1); C = C + (1 - C) * (sp * .75 * gloss)[..., None]; back = np.clip(n @ np.array([.55, .70, .10], np.float32) - .34, 0, 1) * 1.1; C = C + (1 - C) * back[..., None] * np.array([.62, .80, 1.0], np.float32) * .55; return np.clip(C, 0, 1)
def painted(L, tone, size, style="chunky", edge="#1a1420", rim=.13):
    import draw as D
    from PIL import Image
    up = 3 if size < 70 else 2 if size < 300 else 1; S = size * up; c = D.Canvas(S); whole = L[0][0]
    for s, _ in L[1:]: whole = whole + s
    ms = [c.mask(s).astype(np.float32) for s, _ in L]; out = np.zeros((S, S, 3), np.float32); al = np.zeros((S, S), np.float32); em = c.mask(whole.grow(rim)).astype(np.float32); main = tone["main"]
    def over(C, m): m = m[..., None]; a = al[..., None]; q = m + a * (1 - m); out[:] = np.where(q > 1e-5, (C * m + out * a * (1 - m)) / np.maximum(q, 1e-5), out); al[:] = q[..., 0]
    if style == "glow": over(np.array(main) * .75 + .25, np.clip(blur(em, S * .06) * .85, 0, 1))
    else: over(np.zeros(3, np.float32), _move(blur(em, S * .022), 0, S * .028) * .42)
    ec = np.array(rgb(edge)) * .72 + tint(main, -.86) * .28; over(np.clip(ec * (1.25 - np.linspace(0, .5, S)[:, None, None]), 0, 1), em)
    for (s, t), m in zip(L, ms):
        b = tone.get(t); b = np.array(rgb(t) if b is None else b, np.float32)
        if al.max() > 0 and m is not ms[0]: sh = np.maximum(blur(_move(m, S * .014, S * .030), S * .020) * .62, blur(m, S * .010) * .45) * (1 - m); out *= (1 - sh * em)[..., None]
        over(body(m, b, S), m)
    im = Image.fromarray((np.dstack([out, al]).clip(0, 1) * 255 + .5).astype(np.uint8), "RGBA"); return im.resize((size, size), Image.LANCZOS) if up > 1 else im
def sheet(size=84, style="chunky"):
    import render
    from PIL import Image
    cols = ["#ffc83d", "#ff5d5d", "#4fb4ff", "#59d86a", "#b07bff", "#ff8a3d"]; out = []
    for i, n in enumerate(NAMES): b = Image.new("RGBA", (size + 16, size + 26), (62, 70, 96, 255)); b.alpha_composite(draw(n, size, cols[i % 6], style), (8, 18)); out.append(render.label(b.convert("RGB"), n, (4, 1), 12))
    return render.tiles(out, 14)
