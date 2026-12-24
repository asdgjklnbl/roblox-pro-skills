# A screen with your own words, in any look, for Roblox and the web. python recipes/screen.py out
import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import ideas, ui, uisave
out = sys.argv[1] if len(sys.argv) > 1 else "out"
a = ui.screen("shop", "royal", title="BLACKSMITH")                                     # a ready screen in a look: words in `forge.py api ui shop`
b = ideas.idea("slash", 3, name="SHADOW CLASH", line="NEW SEASON   //   3 NEW HEROES   //", hero="cyber")      # a big menu idea: words in `forge.py api ideas slash`
for s in (a, b): uisave.save(s, out); print(s.report())
