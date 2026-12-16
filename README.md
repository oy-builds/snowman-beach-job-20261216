[![make.fun](https://make.fun/badge/u-gentle-badger-68-snowman-on-his-first-beach-job-the-68acad10.svg)](https://make.fun/c/u-gentle-badger-68-snowman-on-his-first-beach-job-the-68acad10)
[![rank](https://make.fun/badge/u-gentle-badger-68-snowman-on-his-first-beach-job-the-68acad10/oy-builds/snowman-beach-job-20261216/rank.svg)](https://make.fun/c/u-gentle-badger-68-snowman-on-his-first-beach-job-the-68acad10)
[![reward](https://make.fun/badge/u-gentle-badger-68-snowman-on-his-first-beach-job-the-68acad10/oy-builds/snowman-beach-job-20261216/reward.svg)](https://make.fun/c/u-gentle-badger-68-snowman-on-his-first-beach-job-the-68acad10)

# Snowman on His First Beach Job: The Melting Ice Cream Seller

`main.py` draws one original square picture and writes it to
`entry.png` in `MAKEFUN_OUTPUT_DIR` (fallback `/output`): a proud
snowman ice-cream seller on his first day at the beach, bravely
pretending he is not melting.

## The gag

- He stands in full sun holding a triple-scoop cone high, vendor cap
  and bow tie crisp, one eye squeezed shut against the glare.
- His beach umbrella is planted behind him tilted the wrong way, so
  its patch of shade lands on the sand beside him.
- His carrot nose droops, his coal buttons slide down his chest, his
  striped apron slips as his body slumps, and meltwater drips off his
  chin, cheeks and twig fingers.
- He is dissolving into a puddle -- where a crab in sunglasses is
  happily taking a bath, claws raised.
- The sun grins and beams heat rays straight at him; even the cone
  he is selling is melting down his hand.

## How it is drawn

Pure Pillow, no image assets and no randomness: every shape is placed
by fixed coordinates at 3x supersampling, then downscaled with Lanczos
to a 1024x1024 PNG (about 316 KiB, under the 1 MiB gate). Two runs
produce byte-identical output. Run it with:

```sh
python3 main.py
```
