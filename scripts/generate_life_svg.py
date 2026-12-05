#!/usr/bin/env python3
"""Generate optimized animated Life Board SVGs for the GitHub profile README.

The seed is the 12 all-SE glider configuration from snowfox-rubait/gameOfLife.
The board is toroidal (45x7), matching the HTML Life Board with wrap edges on.
Animation encoding is segment-based: each cell emits SMIL keyTimes only when
its age-shade changes, instead of one value per frame per cell.
"""

from __future__ import annotations

from pathlib import Path

COLS = 45
ROWS = 7
N = COLS * ROWS
PERIOD = 1260
FPS = 8
AGE_CAP = 8

SEED_ROWS = [
    ".#.....#......#...........#..........#.......",
    ".#......##.....##.....#......#........##....#",
    "##.....##.....##.......##.....##.....##......",
    "....#.................##.....##..........#...",
    ".....#....#.#.....#..............#........##.",
    "...###.....##......##....#.#......##.....##..",
    "...........#......##......##.....##..........",
]

THEMES = {
    "light": {
        "surface": "#ffffff",
        "border": "#d9e1dd",
        "muted": "#5b6862",
        "colors": ["#e3e9e5", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
    },
    "dark": {
        "surface": "#141b18",
        "border": "#26312c",
        "muted": "#93a39b",
        "colors": ["#212b26", "#0e4429", "#006d32", "#26a641", "#39d353"],
    },
}


def parse_seed() -> tuple[list[int], list[int]]:
    if len(SEED_ROWS) != ROWS:
        raise ValueError("seed must have 7 rows")
    grid: list[int] = []
    age: list[int] = []
    for row in SEED_ROWS:
        if len(row) != COLS:
            raise ValueError(f"seed row has length {len(row)}, expected {COLS}: {row!r}")
        for ch in row:
            alive = 1 if ch == "#" else 0
            grid.append(alive)
            age.append(alive)
    if sum(grid) != 60:
        raise ValueError(f"seed population is {sum(grid)}, expected 60")
    return grid, age


def level(age: int) -> int:
    if age <= 0:
        return 0
    if age <= 1:
        return 1
    if age <= 3:
        return 2
    if age <= 7:
        return 3
    return 4


def step(grid: list[int], age: list[int]) -> tuple[list[int], list[int]]:
    next_grid = [0] * N
    next_age = [0] * N
    for r in range(ROWS):
        for c in range(COLS):
            i = r * COLS + c
            neighbours = 0
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    neighbours += grid[((r + dr) % ROWS) * COLS + ((c + dc) % COLS)]
            if grid[i] and neighbours in (2, 3):
                next_grid[i] = 1
                next_age[i] = min(age[i] + 1, AGE_CAP)
            elif not grid[i] and neighbours == 3:
                next_grid[i] = 1
                next_age[i] = 1
    return next_grid, next_age


def state_key(grid: list[int], age: list[int]) -> bytes:
    return bytes(level(a) if g else 0 for g, a in zip(grid, age))


def capture_cycle() -> list[bytes]:
    grid, age = parse_seed()
    # Warm up whole periods until grid+shade state is periodic. The grid is
    # already 1260-periodic; capped ages settle into the same period.
    for _ in range(10):
        start = state_key(grid, age)
        for _ in range(PERIOD):
            grid, age = step(grid, age)
        if state_key(grid, age) == start:
            break
    else:
        raise RuntimeError("grid+shade state did not become 1260-periodic")

    frames: list[bytes] = []
    for _ in range(PERIOD):
        if sum(grid) != 60:
            raise RuntimeError(f"population changed to {sum(grid)} during cycle")
        frames.append(state_key(grid, age))
        grid, age = step(grid, age)
    if state_key(grid, age) != frames[0]:
        raise RuntimeError("captured cycle does not loop cleanly")
    return frames


def fmt_fraction(numerator: int, denominator: int) -> str:
    text = f"{numerator / denominator:.6f}".rstrip("0").rstrip(".")
    return text or "0"


def translated(frame: bytes, dr: int, dc: int) -> bytes:
    out = bytearray(N)
    for r in range(ROWS):
        for c in range(COLS):
            out[r * COLS + c] = frame[((r - dr) % ROWS) * COLS + ((c - dc) % COLS)]
    return bytes(out)


def verify_translation_cycle(frames: list[bytes]) -> None:
    """All-SE gliders repeat phase every 4 gens, translated by (+1,+1)."""
    for t, frame in enumerate(frames):
        k = t // 4
        expected = translated(frames[t % 4], k % ROWS, k % COLS)
        if frame != expected:
            raise RuntimeError(f"translation property failed at generation {t}")


def render_svg(frames: list[bytes], theme_name: str) -> str:
    theme = THEMES[theme_name]
    colors = theme["colors"]
    cell = 13
    gap = 3
    label_w = 34
    pad = 16
    board_w = label_w + COLS * cell + (COLS - 1) * gap
    board_h = ROWS * cell + (ROWS - 1) * gap
    legend_h = 18
    width = board_w + pad * 2
    height = pad + board_h + 10 + legend_h + pad
    board_x = pad
    board_y = pad
    legend_y = board_y + board_h + 10

    out: list[str] = []
    out.append('<?xml version="1.0" encoding="UTF-8"?>')
    out.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="Animated Conway Game of Life on a 45 by 7 board">'
    )
    out.append("<title>Conway Game of Life</title>")
    out.append(
        "<desc>Twelve gliders on a toroidal 45 by 7 board. "
        "Cell shade shows age, using the Life Board contribution-style palette.</desc>"
    )
    out.append(
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" '
        f'fill="{theme["surface"]}" stroke="{theme["border"]}"/>'
    )

    font = "system-ui,-apple-system,'Segoe UI',sans-serif"
    for row, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        y = board_y + row * (cell + gap) + cell / 2
        out.append(
            f'<text x="{board_x}" y="{y:g}" font-family="{font}" font-size="10" '
            f'fill="{theme["muted"]}" dominant-baseline="middle">{label}</text>'
        )

    pitch = cell + gap
    cells_x = board_x + label_w
    cells_y = board_y
    cells_w = COLS * cell + (COLS - 1) * gap
    cells_h = ROWS * cell + (ROWS - 1) * gap

    # Static dead-cell grid.
    for r in range(ROWS):
        for c in range(COLS):
            x = cells_x + c * pitch
            y = cells_y + r * pitch
            out.append(
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{colors[0]}"/>'
            )

    # Four glider phases in defs; the visible board cycles phases every
    # generation and translates by (+1,+1) cells every 4 generations.
    out.append("<defs>")
    out.append(
        f'<clipPath id="board-clip"><rect x="{cells_x}" y="{cells_y}" '
        f'width="{cells_w}" height="{cells_h}"/></clipPath>'
    )
    for phase in range(4):
        out.append(f'<g id="phase{phase}">')
        frame = frames[phase]
        for r in range(ROWS):
            for c in range(COLS):
                value = frame[r * COLS + c]
                if value:
                    out.append(
                        f'<rect x="{c * pitch}" y="{r * pitch}" width="{cell}" '
                        f'height="{cell}" rx="3" fill="{colors[value]}"/>'
                    )
        out.append("</g>")
    out.append("</defs>")

    steps = PERIOD // 4
    translations = ";".join(
        f"{(k % COLS) * pitch} {(k % ROWS) * pitch}" for k in range(steps)
    )
    translation_times = ";".join(fmt_fraction(k, steps) for k in range(steps))
    phase_duration = 4 / FPS
    total_duration = PERIOD / FPS

    out.append(f'<g clip-path="url(#board-clip)">')
    out.append(f'<g transform="translate({cells_x} {cells_y})">')
    out.append("<g>")
    out.append(
        f'<animateTransform attributeName="transform" type="translate" '
        f'calcMode="discrete" values="{translations}" keyTimes="{translation_times}" '
        f'dur="{total_duration:g}s" repeatCount="indefinite"/>'
    )
    for oy in (-ROWS * pitch, 0, ROWS * pitch):
        for ox in (-COLS * pitch, 0, COLS * pitch):
            out.append(f'<g transform="translate({ox} {oy})">')
            for phase in range(4):
                values = ";".join("1" if p == phase else "0" for p in range(4))
                initial_opacity = "1" if phase == 0 else "0"
                out.append(
                    f'<use href="#phase{phase}" opacity="{initial_opacity}">'
                    f'<animate attributeName="opacity" calcMode="discrete" '
                    f'values="{values}" keyTimes="0;0.25;0.5;0.75" '
                    f'dur="{phase_duration:g}s" repeatCount="indefinite"/></use>'
                )
            out.append("</g>")
    out.append("</g>")
    out.append("</g>")
    out.append("</g>")

    # Legend, matching the HTML board: Newborn -> Veteran.
    swatch = 11
    legend_gap = 4
    newborn_w = 58
    veteran_w = 50
    swatches_w = len(colors[1:]) * swatch + (len(colors[1:]) - 1) * legend_gap
    legend_w = newborn_w + 6 + swatches_w + 6 + veteran_w
    legend_x = width - pad - legend_w
    out.append(
        f'<text x="{legend_x}" y="{legend_y + 9}" font-family="{font}" font-size="11" '
        f'fill="{theme["muted"]}">Newborn</text>'
    )
    x = legend_x + newborn_w + 6
    for color in colors[1:]:
        out.append(
            f'<rect x="{x}" y="{legend_y}" width="{swatch}" height="{swatch}" rx="2" fill="{color}"/>'
        )
        x += swatch + legend_gap
    out.append(
        f'<text x="{x + 2}" y="{legend_y + 9}" font-family="{font}" font-size="11" '
        f'fill="{theme["muted"]}">Veteran</text>'
    )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main() -> None:
    frames = capture_cycle()
    verify_translation_cycle(frames)
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent if script_dir.name == "scripts" else script_dir
    out_dir = repo_root / "assets"
    out_dir.mkdir(parents=True, exist_ok=True)
    for theme_name, filename in (("light", "life.svg"), ("dark", "life-dark.svg")):
        svg = render_svg(frames, theme_name)
        path = out_dir / filename
        path.write_text(svg, encoding="utf-8")
        print(f"{path}: {len(svg.encode('utf-8'))} bytes")


if __name__ == "__main__":
    main()
