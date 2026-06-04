# Football Pass Networks

Pass network visualisations for two El Clásico matches from La Liga 2015/16, built from [StatsBomb open data](https://github.com/statsbomb/open-data) using **zero external dependencies** — pure Python standard library only.

![Barcelona pass network — Real Madrid 0-4 Barcelona, 21 Nov 2015](barcelona_pass_network_2015_11_21.png)

*Barcelona's dominant 4-0 win at the Bernabéu. Busquets (5) and Iniesta (8) sit at the heart of the network; Neymar (11) and Jordi Alba (18) form a relentless left-channel combination.*

---

## How to read a pass network

| Element | Meaning |
|---|---|
| **Node position** | Average location of the player's pass starts during the first half |
| **Node size** | Total pass touches (passes made + received) |
| **Edge** | A passing connection between two starters |
| **Edge thickness** | How often that pair exchanged passes |

Only starter-to-starter, open-play passes from the first two periods are counted. Set-pieces (corners, free kicks, throw-ins, goal kicks, kick-offs) are excluded.

---

## Matches covered

| Date | Match | Output files |
|---|---|---|
| 21 Nov 2015 | Real Madrid 0–4 Barcelona | `real_madrid_pass_network_2015_11_21.png` `barcelona_pass_network_2015_11_21.png` |
| 2 Apr 2016 | Barcelona 1–2 Real Madrid | `barcelona_pass_network_2016_04_02.png` `real_madrid_pass_network_2016_04_02.png` |

---

## Usage

```bash
# Regenerate all four images (downloads data automatically if not present)
python3 make_pass_networks.py

# Single match
python3 make_pass_networks.py --match-id 266424

# Custom edge threshold
python3 make_pass_networks.py --edge-threshold 5

# Custom data / output directories
python3 make_pass_networks.py --data-dir ./data --output-dir ./output
```

No pip install needed — runs on any Python 3.7+ interpreter.

---

## Data

Event and lineup data are fetched automatically from the [StatsBomb open-data repository](https://github.com/statsbomb/open-data) on first run and cached locally as `events_<id>.json` / `lineups_<id>.json`.
