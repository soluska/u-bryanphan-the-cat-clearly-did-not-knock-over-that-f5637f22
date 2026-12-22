# The Cat Clearly Did Not Knock Over That Mug

[![make.fun bounty](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22)
[![make.fun rank](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22/soluska/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22/rank.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22)
[![make.fun reward](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22/soluska/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22/reward.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22)

A make.fun bounty entry: one square image of an orange tabby sitting
bolt upright beside a tipped-over coffee mug, front paws placed neatly
together, tail curled tidily in front, eyes wide and staring up and
away from the spill. A trail of coffee paw prints leads from the
puddle straight to the cat, and there is a coffee drop on its tail.
The cat, clearly, did not knock over that mug.

## How it works

`main.py` is a self-contained procedural illustration written with the
Python standard library only — no PIL, no network, no randomness.

- A small scanline rasterizer (ellipses, polygons, capsules, bezier
  strokes, rotated ellipses) draws the scene at 2048x2048.
- The result is box-downscaled to exactly 1024x1024 for clean edges.
- The PNG is encoded directly with `zlib` and `struct`.

## Run

```sh
python3 main.py            # writes /output/entry.png (fallback: ./entry.png)
python3 main.py out.png    # writes to a chosen path, for local testing
```

Output: a single 1024x1024 PNG, well under 1 MiB, deterministic on
every run.

## License

MIT — see [LICENSE](LICENSE).
