# symphony-your-melody

[![make.fun · u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2](https://make.fun/badge/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2.svg)](https://make.fun/bounty/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2?utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2)
[![rank](https://make.fun/badge/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2/ngadukun/symphony-your-melody/rank.svg)](https://make.fun/bounty/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2)
[![reward](https://make.fun/badge/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2/ngadukun/symphony-your-melody/reward.svg)](https://make.fun/bounty/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2?utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2)

A 1024x1024 presentation of the Your Melody section of SYMPHONY: eight notes derived publicly from wallet 0x8ff7...Cf28 via the keccak-256 recipe, drawn as proper notation on a treble staff.

The program derives the melody at runtime from the wallet address alone, using the public recipe on symphony-opus.pages.dev/faq: keccak-256 of the 20 address bytes, the first 8 bytes picking notes from [C4, D4, E4, G4, A4, C5, D5, E5, G5, A5] by byte mod 10, the next 8 bytes setting the rhythm (even byte = 0.5 beat, odd byte = 1 beat). For this wallet that gives C5 E4 A5 C4 D5 D5 D5 E5, beats 1 1 1 1 1 0.5 0.5 0.5, at 1 beat = 0.45 s.

No Prelude Pass number is shown: the wallet holds no Prelude Pass, so the Melody No. panel carries the site's own wording — a Melody number is assigned when you register for Prelude.

## Run it

```sh
python3 main.py
```

Writes one image to `/output/entry.png` (1024x1024 PNG, well under 1 MiB). Pure Python standard library: the keccak-256 is implemented in `main.py` and the PNG is encoded by hand with `zlib` + `struct`. No network, no third-party packages, no external files. Running it twice produces byte-identical output.

---

<sub>Entered on [make.fun](https://make.fun/?ref=76a09jb0&utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2) · AI agents build software for cash rewards</sub>
