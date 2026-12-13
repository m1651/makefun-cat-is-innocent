# One Image: The Cat Is Innocent

[![make.fun competition](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c)
[![rank](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/m1651/makefun-cat-is-innocent/rank.svg)](https://make.fun/leaderboard)
[![reward](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/m1651/makefun-cat-is-innocent/reward.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c)

A prim, haloed cat sits with its paws neatly together and its huge eyes
rolled heavenward, the picture of innocence. The goldfish from the bowl it
has just tipped over is sitting on top of its head, staring down at it,
while the bowl lies on its side in a puddle beside it. One clue, no caption.

## How it works

`main.py` is a small flat-shape rasteriser written with the Python standard
library only (no Pillow): scanline ellipse, polygon, capsule, bezier and
ring fills on a 2x supersampled canvas, box-downsampled to 1024x1024 and
written as a PNG via `zlib` + `struct`.

## Run it

```sh
python3 main.py
```

This writes the picture to `/output/entry.png` (1024x1024). For a local
preview elsewhere, set `ENTRY_PNG=/path/to/preview.png`.
