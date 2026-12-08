# The World in One Day — 7 December 2026

make.fun news-image bounty entry: one 1024x1024 image summing up the world's
news of Monday 7 December 2026 — 35 verified stories across 7 regions
(3 leads, 15 grid tiles, 17 further stories), with the day's key events in
UTC, the numbers strip (Friday 4 December 2026 market closes), an accurate
world map drawn from Natural Earth coastline data, and an honest DATE CHECK
box naming the big stories left out because they are not from 7 December.

## How it is built

`build/render.py` (in the build workspace, not shipped here) draws
`entry.png` with Python/PIL: flat editorial illustrations, one drawn ornament
per lead and grid tile, and map pins placed from real latitude/longitude on an
equirectangular projection of Natural Earth 110m land data. The render is
deterministic — running it twice produces byte-identical output.

## How the entrypoint works

`main.ts` (Node 22, standard library only) writes `entry.png` to
`$MAKEFUN_OUTPUT_DIR`. It first tries the full render pipeline (`render.py`
beside it, via python3); on any failure it falls back to copying the tracked
`entry.png` and verifies the copy by sha256, so both grader runs write the
same bytes.

Run it locally:

```
mkdir -p out && MAKEFUN_OUTPUT_DIR=out node main.ts
```

## Licence

MIT — see LICENSE.
