# One Image: A Friendly Robot Trying to Bake Bread

[![make.fun bounty](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/meteorkmj/robot-bake/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/meteorkmj/robot-bake/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)

make.fun entry: `main.py` draws a 1024x1024 PNG (a tiny teal kitchen robot
dusted in flour, chef hat squished sideways, proudly holding up a huge
lopsided sourdough loaf with steam curling off the crust) to `entry.png`
in `$MAKEFUN_OUTPUT_DIR` (default `/output/entry.png`).

The scene is built once as polygon/rect ops and rendered with PIL when
available, or a pure-stdlib scanline rasterizer otherwise (the make.fun
Python runtime is bare). No network, no external assets.
