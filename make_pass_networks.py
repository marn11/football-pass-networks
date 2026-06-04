#!/usr/bin/env python3
"""Create starter-only pass network PNGs from StatsBomb open data.

This script intentionally uses only the Python standard library. The local
environment used to create the original images did not have pandas,
matplotlib, mplsoccer, or Pillow installed, so the pitch and networks are
drawn with a small custom PNG renderer.

Default usage:
    python3 make_pass_networks.py

That regenerates these four files:
    real_madrid_pass_network_2015_11_21.png
    barcelona_pass_network_2015_11_21.png
    barcelona_pass_network_2016_04_02.png
    real_madrid_pass_network_2016_04_02.png
"""

from __future__ import annotations

import argparse
import json
import math
import os
import struct
import unicodedata
import urllib.request
import zlib
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Callable


STATSBOMB_BASE = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"

MATCHES = {
    266424: {
        "label": "REAL MADRID 0-4 BARCELONA | LA LIGA 2015/16",
        "date": "2015_11_21",
        "teams": {
            "Real Madrid": {
                "output": "real_madrid_pass_network_2015_11_21.png",
                "edge_threshold": 3,
            },
            "Barcelona": {
                "output": "barcelona_pass_network_2015_11_21.png",
                "edge_threshold": 4,
            },
        },
    },
    267533: {
        "label": "BARCELONA 1-2 REAL MADRID | LA LIGA 2015/16",
        "date": "2016_04_02",
        "teams": {
            "Barcelona": {
                "output": "barcelona_pass_network_2016_04_02.png",
                "edge_threshold": 4,
            },
            "Real Madrid": {
                "output": "real_madrid_pass_network_2016_04_02.png",
                "edge_threshold": 4,
            },
        },
    },
}

TEAM_STYLE = {
    "Real Madrid": {
        "primary": (31, 52, 96),
        "secondary": (202, 167, 76),
        "line": (248, 250, 255),
        "shadow": (31, 52, 96),
    },
    "Barcelona": {
        "primary": (132, 24, 55),
        "secondary": (30, 74, 156),
        "line": (248, 204, 75),
        "shadow": (30, 74, 156),
    },
}

EXCLUDED_PASS_TYPES = {"Kick Off", "Corner", "Free Kick", "Throw-in", "Goal Kick"}

# Small 5x7 bitmap font for the dependency-free PNG renderer.
FONT = {
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10011", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "10000", "11110", "00001", "00001", "11110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    ":": ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    "/": ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
    "|": ["00100", "00100", "00100", "00100", "00100", "00100", "00100"],
    "=": ["00000", "11111", "00000", "11111", "00000", "00000", "00000"],
    ">": ["10000", "01000", "00100", "00010", "00100", "01000", "10000"],
}


@dataclass
class PlayerNode:
    x: float
    y: float
    touches: int
    label: str
    number: int | str


class Canvas:
    def __init__(self, width: int, height: int, bg=(241, 244, 239)):
        self.width = width
        self.height = height
        self.pixels = bytearray([*bg] * (width * height))

    def blend(self, x, y, color, alpha=255):
        x = int(x)
        y = int(y)
        if x < 0 or y < 0 or x >= self.width or y >= self.height:
            return
        i = (y * self.width + x) * 3
        if alpha >= 255:
            self.pixels[i : i + 3] = bytes(color)
            return
        inv = 255 - alpha
        self.pixels[i] = (color[0] * alpha + self.pixels[i] * inv) // 255
        self.pixels[i + 1] = (color[1] * alpha + self.pixels[i + 1] * inv) // 255
        self.pixels[i + 2] = (color[2] * alpha + self.pixels[i + 2] * inv) // 255

    def rect(self, x0, y0, x1, y1, color, alpha=255):
        for y in range(max(0, int(y0)), min(self.height, int(y1) + 1)):
            for x in range(max(0, int(x0)), min(self.width, int(x1) + 1)):
                self.blend(x, y, color, alpha)

    def circle(self, cx, cy, radius, color, alpha=255):
        cx = int(round(cx))
        cy = int(round(cy))
        radius = int(round(radius))
        rr = radius * radius
        for y in range(cy - radius, cy + radius + 1):
            dy = y - cy
            for x in range(cx - radius, cx + radius + 1):
                dx = x - cx
                if dx * dx + dy * dy <= rr:
                    self.blend(x, y, color, alpha)

    def line(self, x0, y0, x1, y1, color, width=1, alpha=255):
        steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        radius = max(1, int(round(width / 2)))
        for i in range(steps + 1):
            t = i / max(1, steps)
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, radius, color, alpha)

    def circle_outline(self, cx, cy, radius, color, width=2, alpha=255):
        previous = None
        steps = max(80, int(2 * math.pi * radius))
        for i in range(steps + 1):
            t = 2 * math.pi * i / steps
            point = (cx + math.cos(t) * radius, cy + math.sin(t) * radius)
            if previous:
                self.line(previous[0], previous[1], point[0], point[1], color, width, alpha)
            previous = point

    @staticmethod
    def text_size(text: str, scale: int):
        return ((len(text) * 6 - 1) * scale, 7 * scale)

    def text(self, x, y, text, color=(20, 20, 20), scale=3, alpha=255, center=False):
        text = text.upper()
        text_width, text_height = self.text_size(text, scale)
        if center:
            x -= text_width / 2
        x = int(round(x))
        y = int(round(y))
        for char in text:
            pattern = FONT.get(char, FONT[" "])
            for row, bits in enumerate(pattern):
                for col, bit in enumerate(bits):
                    if bit == "1":
                        self.rect(
                            x + col * scale,
                            y + row * scale,
                            x + (col + 1) * scale - 1,
                            y + (row + 1) * scale - 1,
                            color,
                            alpha,
                        )
            x += 6 * scale

    def save_png(self, path: str):
        raw = bytearray()
        row_bytes = self.width * 3
        for y in range(self.height):
            raw.append(0)
            raw.extend(self.pixels[y * row_bytes : (y + 1) * row_bytes])

        def chunk(chunk_type: bytes, data: bytes):
            return (
                struct.pack(">I", len(data))
                + chunk_type
                + data
                + struct.pack(">I", zlib.crc32(chunk_type + data) & 0xFFFFFFFF)
            )

        with open(path, "wb") as handle:
            handle.write(b"\x89PNG\r\n\x1a\n")
            handle.write(chunk(b"IHDR", struct.pack(">IIBBBBB", self.width, self.height, 8, 2, 0, 0, 0)))
            handle.write(chunk(b"IDAT", zlib.compress(bytes(raw), 9)))
            handle.write(chunk(b"IEND", b""))


def ascii_name(value: str) -> str:
    return unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")


def short_label(full_name: str, nickname: str | None = None) -> str:
    name = ascii_name(nickname or full_name)
    replacements = {
        "Andres Iniesta": "Iniesta",
        "Carlos Henrique Casimiro": "Casemiro",
        "Claudio Bravo": "Bravo",
        "Cristiano Ronaldo": "Ronaldo",
        "Daniel Carvajal": "Carvajal",
        "Gerard Pique": "Pique",
        "Ivan Rakitic": "Rakitic",
        "Javier Mascherano": "Mascherano",
        "Karim Benzema": "Benzema",
        "Keylor Navas": "Navas",
        "Kleper Laveran Lima Ferreira": "Pepe",
        "Lionel Messi": "Messi",
        "Luis Suarez": "Suarez",
        "Luka Modric": "Modric",
        "Raphael Varane": "Varane",
        "Sergio Busquets": "Busquets",
        "Toni Kroos": "Kroos",
    }
    return replacements.get(name, name)


def ensure_match_data(match_id: int, data_dir: str):
    os.makedirs(data_dir, exist_ok=True)
    paths = {
        "events": os.path.join(data_dir, f"events_{match_id}.json"),
        "lineups": os.path.join(data_dir, f"lineups_{match_id}.json"),
    }
    urls = {
        "events": f"{STATSBOMB_BASE}/events/{match_id}.json",
        "lineups": f"{STATSBOMB_BASE}/lineups/{match_id}.json",
    }
    for key, path in paths.items():
        if not os.path.exists(path):
            print(f"Downloading {urls[key]}")
            urllib.request.urlretrieve(urls[key], path)
    return paths


def load_json(path: str):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def get_starters_and_meta(lineups):
    starters = {}
    meta = {}
    for team in lineups:
        team_name = team["team_name"]
        starters[team_name] = set()
        for player in team["lineup"]:
            is_starter = any(
                position.get("start_reason") == "Starting XI"
                and position.get("from") == "00:00"
                and position.get("from_period") == 1
                for position in player.get("positions", [])
            )
            if is_starter:
                starters[team_name].add(player["player_name"])
                meta[player["player_name"]] = {
                    "label": short_label(player["player_name"], player.get("player_nickname")),
                    "number": player.get("jersey_number") or "",
                }
    return starters, meta


def draw_pitch(canvas: Canvas, left: int, top: int, pitch_width: int, pitch_height: int):
    canvas.rect(left, top, left + pitch_width, top + pitch_height, (46, 124, 82))

    def tx(x):
        return left + x / 120 * pitch_width

    def ty(y):
        return top + y / 80 * pitch_height

    for i in range(12):
        if i % 2 == 0:
            canvas.rect(tx(i * 10), top, tx((i + 1) * 10), top + pitch_height, (39, 112, 75), 80)

    white = (238, 246, 238)
    line_width = 4
    for x0, y0, x1, y1 in [(0, 0, 120, 0), (120, 0, 120, 80), (120, 80, 0, 80), (0, 80, 0, 0), (60, 0, 60, 80)]:
        canvas.line(tx(x0), ty(y0), tx(x1), ty(y1), white, line_width)

    canvas.circle_outline(tx(60), ty(40), pitch_height * 10 / 80, white, line_width)
    canvas.circle(tx(60), ty(40), 4, white)

    for side in [0, 1]:
        x0, x1, spot_x, six_x = (0, 18, 12, 6) if side == 0 else (120, 102, 108, 114)
        for a, b, c, d in [
            (x0, 18, x1, 18),
            (x1, 18, x1, 62),
            (x1, 62, x0, 62),
            (x0, 30, six_x, 30),
            (six_x, 30, six_x, 50),
            (six_x, 50, x0, 50),
        ]:
            canvas.line(tx(a), ty(b), tx(c), ty(d), white, line_width)
        canvas.circle(tx(spot_x), ty(40), 4, white)

    return tx, ty


def build_pass_network(events, team_name: str, starters: set[str], meta):
    pass_starts = defaultdict(lambda: [0.0, 0.0, 0])
    receptions = defaultdict(lambda: [0.0, 0.0, 0])
    touches = Counter()
    pairs = Counter()
    total = 0

    for event in events:
        if event.get("type", {}).get("name") != "Pass":
            continue
        if event.get("team", {}).get("name") != team_name or event.get("period", 0) > 2:
            continue

        pass_data = event.get("pass", {})
        if "outcome" in pass_data or "recipient" not in pass_data:
            continue
        if pass_data.get("type", {}).get("name") in EXCLUDED_PASS_TYPES:
            continue

        passer = event["player"]["name"]
        recipient = pass_data["recipient"]["name"]
        if passer not in starters or recipient not in starters:
            continue

        x, y = event["location"][:2]
        end_x, end_y = pass_data["end_location"][:2]
        pass_starts[passer][0] += x
        pass_starts[passer][1] += y
        pass_starts[passer][2] += 1
        receptions[recipient][0] += end_x
        receptions[recipient][1] += end_y
        receptions[recipient][2] += 1
        touches[passer] += 1
        touches[recipient] += 1
        pairs[tuple(sorted((passer, recipient)))] += 1
        total += 1

    nodes = {}
    for player in sorted(starters):
        source = pass_starts[player] if pass_starts[player][2] else receptions[player]
        if source[2]:
            x = source[0] / source[2]
            y = source[1] / source[2]
        else:
            x = 60
            y = 40
        nodes[player] = PlayerNode(
            x=x,
            y=y,
            touches=touches[player],
            label=meta[player]["label"],
            number=meta[player]["number"],
        )

    return nodes, pairs, total


def render_network(
    events,
    lineups,
    team_name: str,
    title_label: str,
    output_path: str,
    edge_threshold: int,
):
    starters_by_team, meta = get_starters_and_meta(lineups)
    nodes, pairs, total_passes = build_pass_network(events, team_name, starters_by_team[team_name], meta)
    style = TEAM_STYLE[team_name]
    canvas = Canvas(1600, 1080)
    left, top, pitch_width, pitch_height = 70, 165, 1200, 800
    tx, ty = draw_pitch(canvas, left, top, pitch_width, pitch_height)

    max_edge = max(pairs.values() or [1])
    max_touches = max((node.touches for node in nodes.values()), default=1)
    shown_links = sum(1 for value in pairs.values() if value >= edge_threshold)

    for (a, b), count in sorted(pairs.items(), key=lambda item: item[1]):
        if count < edge_threshold:
            continue
        ax, ay = tx(nodes[a].x), ty(nodes[a].y)
        bx, by = tx(nodes[b].x), ty(nodes[b].y)
        width = 2 + 9 * math.sqrt(count / max_edge)
        canvas.line(ax, ay, bx, by, style["shadow"], width + 2, 70)
        canvas.line(ax, ay, bx, by, style["line"], width, 145)

    for player, node in sorted(nodes.items(), key=lambda item: item[1].touches):
        x, y = tx(node.x), ty(node.y)
        radius = 17 + 25 * math.sqrt(max(1, node.touches) / max_touches)
        canvas.circle(x, y, radius + 5, (20, 35, 35), 80)
        canvas.circle(x, y, radius + 3, style["secondary"])
        canvas.circle(x, y, radius, style["primary"])
        number = str(node.number)
        scale = 4 if len(number) <= 2 else 3
        _, text_height = canvas.text_size(number, scale)
        canvas.text(x, y - text_height / 2, number, (255, 255, 255), scale, 255, True)

    canvas.text(70, 45, f"{team_name} PASS NETWORK", style["primary"], 6)
    canvas.text(72, 102, f"STARTING XI ONLY | {title_label}", (50, 55, 55), 3)

    legend_x, legend_y = 1305, 175
    canvas.text(legend_x, legend_y, "STARTERS", style["primary"], 3)
    legend_y += 42
    for _, node in sorted(nodes.items(), key=lambda item: int(item[1].number or 99)):
        canvas.circle(legend_x + 13, legend_y + 8, 13, style["secondary"])
        canvas.circle(legend_x + 13, legend_y + 8, 10, style["primary"])
        number = str(node.number)
        canvas.text(legend_x + 13, legend_y - 1, number, (255, 255, 255), 2, 255, True)
        canvas.text(legend_x + 34, legend_y, node.label, (28, 34, 38), 2)
        legend_y += 29

    canvas.text(legend_x, 615, "NODE = PASS TOUCHES", (62, 70, 68), 2)
    canvas.text(legend_x, 639, f"EDGE = PASSES >= {edge_threshold}", (62, 70, 68), 2)
    canvas.text(
        70,
        1033,
        f"STATSBOMB OPEN DATA | STARTER-TO-STARTER OPEN-PLAY PASSES: {total_passes} | LINKS SHOWN: {shown_links}",
        (62, 70, 68),
        3,
    )
    canvas.save_png(output_path)
    return total_passes, shown_links


def parse_args():
    parser = argparse.ArgumentParser(description="Generate StatsBomb Clasico pass-network PNGs.")
    parser.add_argument(
        "--match-id",
        type=int,
        choices=sorted(MATCHES),
        action="append",
        help="Match id to render. Repeat to render multiple. Defaults to all configured matches.",
    )
    parser.add_argument("--data-dir", default=".", help="Folder containing or receiving events_*.json and lineups_*.json.")
    parser.add_argument("--output-dir", default=".", help="Folder where PNG files are written.")
    parser.add_argument(
        "--edge-threshold",
        type=int,
        default=None,
        help="Override the configured minimum pair pass count needed to draw an edge.",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    os.makedirs(args.output_dir, exist_ok=True)
    match_ids = args.match_id or sorted(MATCHES)

    for match_id in match_ids:
        match = MATCHES[match_id]
        paths = ensure_match_data(match_id, args.data_dir)
        events = load_json(paths["events"])
        lineups = load_json(paths["lineups"])
        for team_name, render_config in match["teams"].items():
            output_name = render_config["output"]
            output_path = os.path.join(args.output_dir, output_name)
            edge_threshold = args.edge_threshold or render_config["edge_threshold"]
            passes, links = render_network(
                events=events,
                lineups=lineups,
                team_name=team_name,
                title_label=match["label"],
                output_path=output_path,
                edge_threshold=edge_threshold,
            )
            print(f"{output_name}: {team_name}, {passes} passes, {links} links shown")


if __name__ == "__main__":
    main()
