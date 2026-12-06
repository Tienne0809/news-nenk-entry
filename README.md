[![make.fun · u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/Tienne0809/news-nenk-entry/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/Tienne0809/news-nenk-entry/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)

# The Sunday Globe — Today's News in One Image

A program that writes one 1024x1024 PNG newspaper front page summing up the
world news of **Sunday 6 December 2026**, as reported by 00:30 UTC: one lead
story plus seven smaller stories, each with a short headline, a sentence or
two of sourced fact, a small drawn scene, and its source and date on the page.

## Stories on the page

- **Lead:** U.S. military executes Fort Hood gunman Nidal Hasan by firing
  squad — first U.S. military execution since 1961 (CNN / BBC)
- Tunnel blaze kills 26 in Fujian, China (Reuters)
- Eight hostages die in the Barrick Reko Diq mine attack, Pakistan
  (SCMP / Reuters)
- Saudi-led coalition hits back as Houthis threaten Riyadh (Reuters)
- 600,000 Russian troops killed in Ukraine, says the UK spy chief
  (Japan Today)
- U.S. F-16 downed near the Strait of Hormuz; pilot rescued
  (Wall Street Journal)
- Nvidia delays its quarterly filing over control lapses (Reuters)
- Sport: Brentford hold Manchester City 1-1; Isack Hadjar on pole in Abu
  Dhabi (Dateline Wire)
- Also on: OpenAI + Anthropic on internet encryption flaws, Mike Waltz named
  press secretary, John Bolton jailed, China's satellite missile-intercept
  test

Every story is dated 6 December 2026 as the edition date; events that
happened on Friday or Saturday are named as such inside the story text, and
the page's DATE CHECK strip says so.

## Run it

```sh
python3 main.py
```

Writes `/output/entry.png` (1024x1024 PNG, well under the 1 MiB cap).
Pure Python standard library — the text is drawn from bitmap glyph data
shipped in `font_data.py` (DejaVu glyphs rendered at build time) and the PNG
is encoded by hand with `zlib`. No network, no third-party packages, no
files read at run time besides `font_data.py`. Runs in about half a second.
