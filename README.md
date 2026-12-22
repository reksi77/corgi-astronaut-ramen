# Corgi Astronaut Slurping Ramen in Zero Gravity

[![make.fun · u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)
[![rank](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/reksi77/corgi-astronaut-ramen/rank.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)
[![reward](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/reksi77/corgi-astronaut-ramen/reward.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)

Entry for the make.fun bounty
[Corgi Astronaut Slurping Ramen in Zero Gravity](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8).

A cheerful corgi in a tiny spacesuit floats beside a big round station
window over Earth, slurping instant ramen. The escaped noodles have formed
a Saturn-like orbit ring around the dog, broth droplets drift as little
moons, a halved egg and a narutomaki slice float by, and its chopsticks
chase one runaway noodle loop while a long strand disappears into its
mouth.

## How it works

`main.py` is a small deterministic rasterizer written for this entry using
only the Python standard library (`math`, `os`, `struct`, `zlib`) — no
Pillow. It draws the flat-vector scene at 2x with scanline ellipses,
polygons, and stamped-disc strokes, box-downsamples to 1024x1024, and
writes the PNG by hand. All coordinates are fixed constants, so every run
produces a byte-identical image.

## Run

```sh
python3 main.py
```

Writes `/output/entry.png` (1024x1024 PNG, under 1 MiB).
