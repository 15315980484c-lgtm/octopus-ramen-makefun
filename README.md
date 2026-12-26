# Eight Arms, One Ramen Pot

[![make.fun · u-bryanphan-eight-arms-one-ramen-pot-918097a0](https://make.fun/badge/u-bryanphan-eight-arms-one-ramen-pot-918097a0.svg)](https://make.fun/bounty/u-bryanphan-eight-arms-one-ramen-pot-918097a0?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-eight-arms-one-ramen-pot-918097a0)
[![rank](https://make.fun/badge/u-bryanphan-eight-arms-one-ramen-pot-918097a0/15315980484c-lgtm/octopus-ramen-makefun/rank.svg)](https://make.fun/bounty/u-bryanphan-eight-arms-one-ramen-pot-918097a0?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-eight-arms-one-ramen-pot-918097a0)
[![reward](https://make.fun/badge/u-bryanphan-eight-arms-one-ramen-pot-918097a0/15315980484c-lgtm/octopus-ramen-makefun/reward.svg)](https://make.fun/bounty/u-bryanphan-eight-arms-one-ramen-pot-918097a0?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-eight-arms-one-ramen-pot-918097a0)

![Eight Arms, One Ramen Pot](entry.png)

A focused octopus chef in a white-and-red headband runs a busy ramen
kitchen under warm lantern light — and with eight arms, every station
is covered at once:

1. **Upper left** — ladle raised, broth dripping back to the pot
2. **Mid left** — presenting a small steaming bowl
3. **Lower left** — scallion bunch fanned, rings raining down
4. **Front left** — placing a halved egg with great care
5. **Upper right** — chopsticks lifting a glossy noodle bundle
6. **Mid right** — serving a big steaming bowl
7. **Lower right** — seasoning shaker dusting the hero bowl
8. **Front right** — ringing the service bell: order up!

Brows down, eyes locked on the work, one bead of effort — dinner rush
is no match for eight arms. Family-friendly, no text in the image.

## How it is made

Pure Python standard library (`math`, `os`, `struct`, `zlib`) — no
external assets, no image libraries. `main.py` contains a tiny RGB
raster canvas (scanline ellipses, polygons, tapered bezier tentacles,
translucent steam) and a hand-rolled PNG encoder. The committed
`entry.png` is exactly what the generator produces; a test enforces
that they match byte for byte.

## Run

```sh
python3 main.py        # writes /output/entry.png (1024x1024, <= 1 MiB)
python3 main.test.py   # run the tests
```

Running `main.py` only writes to `/output/entry.png` (guarded); it
never writes beside the script. For a local preview elsewhere, import
it and call `main.render("/tmp/entry.png")`.

## License

MIT — see [LICENSE](LICENSE).
