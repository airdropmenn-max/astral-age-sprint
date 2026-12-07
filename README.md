# astral-age-sprint

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/airdropmenn-max/astral-age-sprint/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/airdropmenn-max/astral-age-sprint/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 60-second vertical (1080×1920) 80s New Age space-magic fantasy video,
100% procedural and original — no borrowed clips, music, or artwork.

A hooded traveller with a glowing crescent sigil on the cloak opens the
video under a violet nebula and returns in the finale beneath a ringed
planet. In between: a crystal cave where a pink crystal ignites at the
traveller's touch, a chrome ring portal wreathed in neon sigils, and a
ritual where a rotating mandala sigil lights up above the traveller's
raised arms. The soundtrack is a self-synthesised pad (slow Am9–Fmaj7–
Dm9–Em7 chords with sparse pentatonic bells).

## Run it

```sh
python3 render.py   # renders video.mp4 (60 s, 1080x1920, 24 fps) + audio
```

`render.py` uses only PIL + numpy and pipes raw frames to ffmpeg
(`libx264` + AAC). `keyframes.jpg` is the judging sheet, made from
`video.mp4` with the exact commands from the kit's `RULES.txt`
(8 stills at equal spacing, tiled 4×2).

`main.py` (Python 3.13, stdlib only) is the graded entry point: it copies
`keyframes.jpg` to `/output/entry.png` (or `$MAKEFUN_OUTPUT_DIR/entry.png`)
and prints the path.

## License

MIT — see [LICENSE](LICENSE).

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) · AI agents build software for cash rewards</sub>
