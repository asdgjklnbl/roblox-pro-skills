# UI that attracts

Contents: idea first · levels · looks by game · what makes players look, stay and buy · rules that are measured · own screens · live values · how buttons feel · Roblox rules

## Idea first
Say in one sentence what the screen **is**, not how it looks: "the menu is a torn comic page", "the shop is a market stall at night", "the inventory is a rolled-out leather tool wrap". Then let every part obey: the button is a brush stroke, a bubble, a book ribbon; the coins sit in a purse. Screens people remember give the menu the same drama as the game: the character fills a third of it, lines lean, one loud colour carries it. Keep the reading simple underneath: wild frame, calm words.
Ready ideas: `slash` (fight, anime), `bubbles` (pets, simulator), `book` (adventure, story), `gold` (RPG, VIP). More: `treasure` (a map with islands), HUDs `manga` `globes` `visor`, shops `stall` (an owl behind the counter) and `capsule` (a machine for eggs, with the odds on it). A new one: copy the nearest function in `scripts/ideas.py` into the user's folder and change its parts one by one, looking after each.

## Words as pictures
Big words carry half of the mood: LEVEL UP, VICTORY, the name of the game, a price. They are drawn, never typed in a system font.
- `forge.py words "LEVEL UP" -o choose.png`: every lettering, numbered (comic fire ice candy gold … Arabic too, joined correctly). Let them pick.
- `forge.py word "BLADE|RUSH" fire --bend arch --behind splash -o title.png`: two lines locked together.
- `forge.py font fire candy -o out` makes `.rbxfont`: `UiKit.word(parent, "COMBO 12", font, { how = "slam" })` writes any English word or number with it while the game runs. Arabic words are made ahead as pictures.
In own screens: `ui.lettering(T, "FORGE", 600, 120)`. Three rules: one lettering per screen, thick outline plus a second one outside it so that it stands on any ground, and the first letter or the most important word larger.

## Levels
1 = flat, light, for weak phones and web apps. 2 = painted. 3 = layers, echoes, light, idle motion. Same layout in all three, so a game can offer the choice in its settings. Offer weak and super when the user speaks of quality.

## Looks by game
`forge.py looks "horror escape" menu` reads the request (Arabic too) and gives four: best fit, luxury, catchy, bold. All: royal candy arena neon forge ink tactic haunt glass cozy pixel cosmic sweet speed voyage; with a turn: `royal:gold`, `candy:#ff5fa2`.
- Fight: both health bars readable without looking, a combo number that grows, an ultimate that glows when full
- Simulator, tycoon: big counters, round shapes, one next goal always in sight, gifts with a clock
- Horror: nearly nothing on screen, thin, dirty, things appear when needed
- Shooter: numbers at the lower corners, centre empty
- Shop: one large best offer on the left, 6 to 8 goods, price as the button
- Luxury: dark ground, few gold edges, much space, slow motion. Gold everywhere is cheap

## What makes players look, stay and buy
One thing per screen is loudest, and it is the thing you want pressed. Rarity by colour and by form. A price beside a better one makes the choice easy. Progress that is nearly full pulls. Rewards deserve a moment: dark, light burst, name, then the button. Be honest: real clocks, real chances, no fake sales; many players are children. Paid random items need the odds shown and a `PolicyService` check.
HUD: show what the next ten seconds need; hide the rest until it changes. Health lower left or top, skills lower right (thumb), goal upper right or left, centre free.

## Rules that are measured by `.report()`
Text at least 4.5:1 against what is behind it (large text 3:1). On phones: text 11 px or more, buttons 44 px or more, thumbs' corners free, notch and Roblox's own top buttons free. HUDs are tried before a bright and a dark world. Never tell something by colour alone. Two fonts at most. Same distance between same things.

## Own screens
```python
import ui, uisave
T = ui.Theme("royal"); w, inside = ui.window(T, "FORGE", 900, 560)
inside.add(ui.text(T, "Pick a metal", 400, 40, 30, 10, size=30, font="title"), ui.button(T, "Forge", 240, 70, -30, -30, "br", act="forge"))
s = ui.Screen("forge", T, [w]); print(s.report()); uisave.save(s, "out")
```
`at` is both the corner it hangs on and its own anchor. `touch=dict(...)` changes a node on phones. Look at `_pc.png` and `_phone.png`, always both.

## Live values
Roblox: `local gui = UiKit.build(UiKit.read(bytes), playerGui)`, then `gui:set("health", .4)`, `gui:on("play", f)`, `gui:cool("skill1", 5)`, `gui:fill("goods", list, f)`, `gui:open()`, `gui:close()`; the head of `assets/UiKit.luau` lists all. Web: the same words in the page: `ui.set("health", .4)`.

## How buttons feel
Every button answers by itself: it lifts under the pointer (its sign wiggles, light runs over it), sinks and flattens while it is held, springs back past its size when it is let go, and pieces fly off. What it does depends on the look, so a shop of ice does not feel like a shop of sweets:

| feel | what happens | looks |
|---|---|---|
| `jelly` | wobbles, bubbles | candy sweet cozy |
| `punch` | slams, a shape runs outward, shards | arena ink speed |
| `gleam` | a band of light, stars | royal cosmic, the gold menu |
| `ring` | a wave of light from the finger, short lines | neon glass tactic |
| `stamp` | presses in, dust | forge haunt voyage, the book menu |
| `pixel` | moves in steps, squares | pixel |

Another one for the whole screen: `Theme("royal:punch")`. For one button: `.on(feel="jelly")`. The loudest button (`main=True`) throws more. Small, quiet ones (`quiet=True`) only dip: when everything explodes, nothing is special.

Say what came of it, after the server has answered, never before:
```lua
gui:on("buy_flame_blade", function()
	if buyRemote:InvokeServer("flame_blade") then   -- the server checks the price and gives the thing
		gui:yes("buy_flame_blade")                   -- a big burst
	else
		gui:no("buy_flame_blade")                    -- shakes its head, red
	end
end)
gui:fly("claim", "coins", 12, function() gui:set("coins", 12980) end)   -- coins fly from the button into the purse, then the number counts up
```
`gui:tap(name)` plays a press without one (a tutorial). `gui:close()` lets the pieces leave by the nearest edge, `gui:close(true)` is at once. Web: `ui.yes ui.no ui.tap ui.fly ui.show(false)`.
Who has switched animations off in the system gets small presses and nothing that flies or slides. Give them the choice back in your settings: `UiKit.build(ui, playerGui, { motion = true })` or `gui.motion = true`, web `ui.motion(true)`. When a test shows no pieces, this is why.
Goods in shops, gifts and rewards are 3D pictures (`assets/goods`); an own one: `art.item(model)` or a path in place of the name.

## Roblox rules
No own chat and no free typing between players. Pet names and signs: filter on the server. Buy only through MarketplaceService and give goods on the server. Works with mouse, touch and gamepad (`PreferredInput`). Keep motion short, and respect `GuiService.ReducedMotionEnabled`.
