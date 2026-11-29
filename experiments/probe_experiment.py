"""Measure separate-chaining probe counts across hash-table load factors."""

import csv
import math
import random
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.hash_table import HashTable

TABLE_SIZE = 4093
PROBES_PER_KIND = 2000
RANDOM_SEED = 20261129
TARGET_LOAD_FACTORS = tuple(step / 4 for step in range(1, 17))


@dataclass(frozen=True)
class ExperimentResult:
    target_load_factor: float
    actual_load_factor: float
    entry_count: int
    success_average: float
    success_theoretical: float
    failure_average: float
    failure_theoretical: float


def _measure_load_factor(target_load_factor: float, rng: random.Random) -> ExperimentResult:
    entry_count = round(target_load_factor * TABLE_SIZE)
    table = HashTable(initial_capacity=TABLE_SIZE, max_load=None)
    keys = []

    for index in range(entry_count):
        token = rng.getrandbits(128)
        key = f"https://u{token:032x}.example.test/{index}"
        table.put(key, index)
        keys.append(key)

    if table.capacity != TABLE_SIZE or len(table) != entry_count:
        raise RuntimeError("table capacity or entry count changed unexpectedly")

    success_comparisons = 0
    for _ in range(PROBES_PER_KIND):
        table.get(rng.choice(keys))
        success_comparisons += table.last_comparisons

    failure_comparisons = 0
    for trial in range(PROBES_PER_KIND):
        token = rng.getrandbits(128)
        missing_key = f"https://missing.example.test/{trial}/{token:032x}"
        try:
            table.get(missing_key)
        except KeyError:
            failure_comparisons += table.last_comparisons
        else:
            raise RuntimeError("a failure probe unexpectedly found a stored URL")

    actual_load_factor = len(table) / table.capacity
    return ExperimentResult(
        target_load_factor=target_load_factor,
        actual_load_factor=actual_load_factor,
        entry_count=entry_count,
        success_average=success_comparisons / PROBES_PER_KIND,
        success_theoretical=1 + actual_load_factor / 2,
        failure_average=failure_comparisons / PROBES_PER_KIND,
        failure_theoretical=actual_load_factor,
    )


def _write_csv(results: list[ExperimentResult], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(
            (
                "target_load_factor",
                "actual_load_factor",
                "entry_count",
                "probe_count_per_kind",
                "success_average_comparisons",
                "success_theoretical",
                "failure_average_comparisons",
                "failure_theoretical",
            )
        )
        for result in results:
            writer.writerow(
                (
                    f"{result.target_load_factor:.2f}",
                    f"{result.actual_load_factor:.6f}",
                    result.entry_count,
                    PROBES_PER_KIND,
                    f"{result.success_average:.6f}",
                    f"{result.success_theoretical:.6f}",
                    f"{result.failure_average:.6f}",
                    f"{result.failure_theoretical:.6f}",
                )
            )


def _write_svg(results: list[ExperimentResult], path: Path) -> None:
    width = 960
    height = 560
    left = 82
    right = 32
    top = 88
    bottom = 72
    plot_width = width - left - right
    plot_height = height - top - bottom
    series = (
        ("Success measured", "success_average", "#1769aa"),
        ("Success theoretical", "success_theoretical", "#72a9d8"),
        ("Failure measured", "failure_average", "#d1495b"),
        ("Failure theoretical", "failure_theoretical", "#e89a9a"),
    )
    max_value = max(
        max(result.success_average, result.success_theoretical,
            result.failure_average, result.failure_theoretical)
        for result in results
    )
    y_max = max(1, math.ceil(max_value))

    def x_position(load_factor: float) -> float:
        return left + load_factor / 4 * plot_width

    def y_position(value: float) -> float:
        return top + (y_max - value) / y_max * plot_height

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="480" y="32" text-anchor="middle" font-family="sans-serif" '
        'font-size="20">Separate-chaining probe counts</text>',
    ]

    for tick in range(y_max + 1):
        y = y_position(tick)
        lines.append(
            f'<line x1="{left}" y1="{y:.2f}" x2="{width - right}" y2="{y:.2f}" '
            'stroke="#dddddd"/>'
        )
        lines.append(
            f'<text x="{left - 12}" y="{y + 4:.2f}" text-anchor="end" '
            f'font-family="sans-serif" font-size="12">{tick}</text>'
        )

    for half_tick in range(9):
        load_factor = half_tick / 2
        x = x_position(load_factor)
        lines.append(
            f'<line x1="{x:.2f}" y1="{top}" x2="{x:.2f}" '
            f'y2="{height - bottom}" stroke="#eeeeee"/>'
        )
        lines.append(
            f'<text x="{x:.2f}" y="{height - bottom + 22}" text-anchor="middle" '
            f'font-family="sans-serif" font-size="12">{load_factor:.1f}</text>'
        )

    lines.extend(
        (
            f'<line x1="{left}" y1="{height - bottom}" x2="{width - right}" '
            f'y2="{height - bottom}" stroke="#333333"/>',
            f'<line x1="{left}" y1="{top}" x2="{left}" y2="{height - bottom}" '
            'stroke="#333333"/>',
            f'<text x="{left + plot_width / 2:.2f}" y="{height - 20}" '
            'text-anchor="middle" font-family="sans-serif" font-size="14">'
            'Actual load factor (alpha)</text>',
            f'<text x="22" y="{top + plot_height / 2:.2f}" '
            'text-anchor="middle" font-family="sans-serif" font-size="14" '
            f'transform="rotate(-90 22 {top + plot_height / 2:.2f})">'
            'Average compared nodes</text>',
        )
    )

    for series_index, (label, attribute, color) in enumerate(series):
        points = " ".join(
            f"{x_position(result.actual_load_factor):.2f},"
            f"{y_position(getattr(result, attribute)):.2f}"
            for result in results
        )
        lines.append(
            f'<polyline points="{points}" fill="none" stroke="{color}" '
            'stroke-width="2"/>'
        )
        for result in results:
            lines.append(
                f'<circle cx="{x_position(result.actual_load_factor):.2f}" '
                f'cy="{y_position(getattr(result, attribute)):.2f}" r="2.5" '
                f'fill="{color}"/>'
            )

        legend_x = left + (series_index % 2) * 310
        legend_y = 56 + (series_index // 2) * 20
        lines.append(
            f'<line x1="{legend_x}" y1="{legend_y}" x2="{legend_x + 24}" '
            f'y2="{legend_y}" stroke="{color}" stroke-width="3"/>'
        )
        lines.append(
            f'<text x="{legend_x + 32}" y="{legend_y + 4}" '
            f'font-family="sans-serif" font-size="12">{label}</text>'
        )

    lines.append("</svg>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    rng = random.Random(RANDOM_SEED)
    results = [
        _measure_load_factor(load_factor, rng)
        for load_factor in TARGET_LOAD_FACTORS
    ]
    output_directory = Path(__file__).resolve().parent
    csv_path = output_directory / "results.csv"
    svg_path = output_directory / "results.svg"
    _write_csv(results, csv_path)
    _write_svg(results, svg_path)

    print(
        "target alpha | actual alpha | entries | success measured/theory "
        "| failure measured/theory"
    )
    for result in results:
        print(
            f"{result.target_load_factor:11.2f} | "
            f"{result.actual_load_factor:12.6f} | "
            f"{result.entry_count:7d} | "
            f"{result.success_average:.4f}/{result.success_theoretical:.4f} | "
            f"{result.failure_average:.4f}/{result.failure_theoretical:.4f}"
        )
    print(f"\nSeed: {RANDOM_SEED}; probes per kind: {PROBES_PER_KIND}")
    print(f"CSV: {csv_path}")
    print(f"SVG: {svg_path}")


if __name__ == "__main__":
    main()
