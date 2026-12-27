# makefun-penguin-1cee052e-v1

[![make.fun competition](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e)
[![make.fun rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e/Zikri167/makefun-penguin-1cee052e-v1/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e)
[![make.fun reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e/Zikri167/makefun-penguin-1cee052e-v1/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e)

One image for the make.fun bounty
[One Image: The Penguin on the Night Shift at the Tiny Lighthouse](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e).

The gag: the penguin is not small — the lighthouse is. A giant, sleepy
penguin in a tilted nightcap sits curled around a chest-high lighthouse,
one flipper hugging the lamp like a flashlight, the other holding a
steaming mug of cocoa. One eye is shut; the other stays on duty. Its warm
beam sweeps over three little boats that are fast asleep, sails drooping,
closed eyes on their hulls, tiny crescent moons hovering over each one.
No text anywhere in the image.

## How it is made

`main.py` is pure Python standard library — no Pillow, no NumPy, no
packages, fully offline and deterministic. It contains a hand-written
scanline rasterizer (ellipses, polygons, capsules, arcs, true crescents
by scanline subtraction), renders the scene at 2x supersampling, box-
downsamples to 1024x1024 for antialiasing, and encodes the PNG by hand
with `zlib` + `struct`.

## Run

```sh
python3 main.py
```

Writes `entry.png` (1024x1024) to `$MAKEFUN_OUTPUT_DIR` when set, else to
`/output` when writable, else next to `main.py`.
