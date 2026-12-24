# Clothes

Two layers: a **painted** classic shirt and trousers (`wear.Outfit`), and **solid** pieces over it (`gear.Gear`). `recipes/outfit.py` shows both; `forge.py make` draws them on R6 and R15 and checks that the body does not poke through and the eyes are free.

## Painted
Order matters, later lies on top: trousers, top, jacket, belt, shoes, gloves, sash, emblem. Folds, seams and shade are painted for you; choose `folds` .3 (tight, sport) to .8 (linen, robes). Sleeves and length are 0 to 1. Leave skin where skin should be: nothing painted means skin.
A look that works: one main cloth, one darker leather for belt, shoes and straps, one accent used twice (lining and sash, or trim and emblem). Break the big torso area with an open jacket, a strap or a wrap.
Files: `.rbxpic` (built live by `ModelKit.dress`) and `.png` 585x559 for the normal clothing upload, which the user does themselves.

## Solid
`chest shoulders bracers greaves boots belt helmet crown wizard_hat cap hood hair cape wings backpack`, each `piece(g, …)`. Own pieces: `g.put(slot, make, paint, name)`, where `make(size)` returns a body in the space of that slot, so one recipe fits both bodies. Arms and legs are mirrored by themselves.
Armour reads as armour when plates overlap downward like roof tiles, stand .06 to .15 off the body, and end in a rim. Shoulders give the outline: large for a tank, none for a thief. Hair: big locks, not strands, with a lighter tip colour. With a hat call `g.trim(y)` so that hair does not pierce it.
Every worn mesh stays under 4,000 triangles.

## On the character
`ModelKit.wear(character, model)` puts each piece on its limb, so it follows animations of roblox-pro-animator. Look from behind and with an arm raised (`g.items("R15", "hold")`): that is where clothes break.
