"""Compare separate chaining and linear probing at matching load factors."""

import csv
import math
import random
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.hash_table import HashTable
from src.linear_probe import LinearProbeHashTable

TABLE_CAPACITY = 4093
PROBES_PER_KIND = 2000
RANDOM_SEED = 20261129
TARGET_LOAD_FACTORS = tuple(step / 10 for step in range(1, 10))


@dataclass(frozen=True)
class ExperimentResult:
    target_load_factor: float
    actual_load_factor: float
    entry_count: int
    chaining_success_measured: float
    chaining_success_theoretical: float
    chaining_failure_measured: float
    chaining_failure_theoretical: float
    linear_success_measured: float
    linear_success_theoretical: float
    linear_failure_measured: float
    linear_failure_theoretical: float


def _random_url(rng: random.Random, index: int, namespace: str) -> str:
    token = rng.getrandbits(128)
    return f"https://{namespace}{token:032x}.example.test/{index}"


def _mean_success_probes(table: object, keys: list[str], indexes: list[int]) -> float:
    total = 0
    for index in indexes:
        table.get(keys[index])
        total += table.last_comparisons
    return total / len(indexes)


def _mean_failure_probes(table: object, keys: list[str]) -> float:
    total = 0
    for key in keys:
        try:
            table.get(key)
        except KeyError:
            total += table.last_comparisons
        else:
            raise RuntimeError(f"failure probe unexpectedly found a key: {key}")
    return total / len(keys)


def _measure_load_factor(
    target_load_factor: float, rng: random.Random
) -> ExperimentResult:
    entry_count = round(target_load_factor * TABLE_CAPACITY)
    insertion_keys = [
        _random_url(rng, index, "u")
        for index in range(entry_count)
    ]
    success_indexes = [
        rng.randrange(entry_count)
        for _ in range(PROBES_PER_KIND)
    ]
    failure_keys = [
        _random_url(rng, index, "missing")
        for index in range(PROBES_PER_KIND)
    ]

    chaining = HashTable(initial_capacity=TABLE_CAPACITY, max_load=None)
    linear = LinearProbeHashTable(
        initial_capacity=TABLE_CAPACITY, max_load=None
    )
    for index, key in enumerate(insertion_keys):
        chaining.put(key, index)
        linear.put(key, index)

    if (
        chaining.capacity != TABLE_CAPACITY
        or linear.capacity != TABLE_CAPACITY
        or len(chaining) != entry_count
        or len(linear) != entry_count
    ):
        raise RuntimeError("tables have unexpected capacity or entry count")

    actual_load_factor = len(chaining) / chaining.capacity
    if len(linear) / linear.capacity != actual_load_factor:
        raise RuntimeError("the tables have different actual load factors")

    chaining_success = _mean_success_probes(
        chaining, insertion_keys, success_indexes
    )
    linear_success = _mean_success_probes(
        linear, insertion_keys, success_indexes
    )
    chaining_failure = _mean_failure_probes(chaining, failure_keys)
    linear_failure = _mean_failure_probes(linear, failure_keys)

    return ExperimentResult(
        target_load_factor=target_load_factor,
        actual_load_factor=actual_load_factor,
        entry_count=entry_count,
        chaining_success_measured=chaining_success,
        chaining_success_theoretical=1 + actual_load_factor / 2,
        chaining_failure_measured=chaining_failure,
        chaining_failure_theoretical=actual_load_factor,
        linear_success_measured=linear_success,
        linear_success_theoretical=0.5
        * (1 + 1 / (1 - actual_load_factor)),
        linear_failure_measured=linear_failure,
        linear_failure_theoretical=0.5
        * (1 + 1 / (1 - actual_load_factor) ** 2),
    )


def _write_csv(results: list[ExperimentResult], path: Path) -> None:
    columns = (
        "target_load_factor",
        "actual_load_factor",
        "entry_count",
        "table_capacity",
        "probe_count_per_kind",
        "chaining_success_measured",
        "chaining_success_theoretical",
        "chaining_failure_measured",
        "chaining_failure_theoretical",
        "linear_success_measured",
        "linear_success_theoretical",
        "linear_failure_measured",
        "linear_failure_theoretical",
    )
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        for result in results:
            writer.writerow(
                {
                    "target_load_factor": f"{result.target_load_factor:.1f}",
                    "actual_load_factor": f"{result.actual_load_factor:.8f}",
                    "entry_count": result.entry_count,
                    "table_capacity": TABLE_CAPACITY,
                    "probe_count_per_kind": PROBES_PER_KIND,
                    "chaining_success_measured": f"{result.chaining_success_measured:.6f}",
                    "chaining_success_theoretical": f"{result.chaining_success_theoretical:.6f}",
                    "chaining_failure_measured": f"{result.chaining_failure_measured:.6f}",
                    "chaining_failure_theoretical": f"{result.chaining_failure_theoretical:.6f}",
                    "linear_success_measured": f"{result.linear_success_measured:.6f}",
                    "linear_success_theoretical": f"{result.linear_success_theoretical:.6f}",
                    "linear_failure_measured": f"{result.linear_failure_measured:.6f}",
                    "linear_failure_theoretical": f"{result.linear_failure_theoretical:.6f}",
                }
            )


def _write_svg(results: list[ExperimentResult], path: Path) -> None:
    width = 1120
    height = 960
    left = 96
    right = 42
    panel_height = 330
    panel_top = (112, 536)
    plot_width = width - left - right
    series = (
        ("Chaining measured", "chaining", "measured", "#1769aa", ""),
        ("Chaining theory", "chaining", "theoretical", "#1769aa", "7 5"),
        ("Linear probing measured", "linear", "measured", "#d1495b", ""),
        ("Linear probing theory", "linear", "theoretical", "#d1495b", "7 5"),
    )

    panels = (
        (
            "Successful search",
            "Average compared nodes / probed slots",
            (
                "chaining_success_measured",
                "chaining_success_theoretical",
                "linear_success_measured",
                "linear_success_theoretical",
            ),
        ),
        (
            "Failed search",
            "Average compared nodes / probed slots",
            (
                "chaining_failure_measured",
                "chaining_failure_theoretical",
                "linear_failure_measured",
                "linear_failure_theoretical",
            ),
        ),
    )

    def x_position(load_factor: float) -> float:
        return left + load_factor / 0.9 * plot_width

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="560" y="34" text-anchor="middle" font-family="sans-serif" '
        'font-size="22">Hash table probe comparison (capacity 4093)</text>',
    ]

    for index, (label, _, _, color, dash) in enumerate(series):
        x = left + (index % 2) * 470
        y = 68 + (index // 2) * 24
        dash_attribute = f' stroke-dasharray="{dash}"' if dash else ""
        lines.append(
            f'<line x1="{x}" y1="{y}" x2="{x + 30}" y2="{y}" '
            f'stroke="{color}" stroke-width="3"{dash_attribute}/>'
        )
        lines.append(
            f'<text x="{x + 40}" y="{y + 4}" font-family="sans-serif" '
            f'font-size="13">{label}</text>'
        )

    for panel_index, (title, y_label, attributes) in enumerate(panels):
        top = panel_top[panel_index]
        bottom = top + panel_height
        panel_values = [
            getattr(result, attribute)
            for result in results
            for attribute in attributes
        ]
        y_max = max(1, math.ceil(max(panel_values) * 1.08))

        def y_position(value: float) -> float:
            return top + (y_max - value) / y_max * panel_height

        lines.append(
            f'<text x="{left}" y="{top - 22}" font-family="sans-serif" '
            f'font-size="18" font-weight="bold">{title}</text>'
        )
        for tick in range(y_max + 1):
            y = y_position(tick)
            lines.append(
                f'<line x1="{left}" y1="{y:.2f}" x2="{width - right}" '
                f'y2="{y:.2f}" stroke="#dddddd"/>'
            )
            lines.append(
                f'<text x="{left - 12}" y="{y + 4:.2f}" text-anchor="end" '
                f'font-family="sans-serif" font-size="12">{tick}</text>'
            )

        for tick in range(1, 10):
            load_factor = tick / 10
            x = x_position(load_factor)
            lines.append(
                f'<line x1="{x:.2f}" y1="{top}" x2="{x:.2f}" '
                f'y2="{bottom}" stroke="#eeeeee"/>'
            )
            lines.append(
                f'<text x="{x:.2f}" y="{bottom + 20}" text-anchor="middle" '
                f'font-family="sans-serif" font-size="12">{load_factor:.1f}</text>'
            )

        lines.extend(
            (
                f'<line x1="{left}" y1="{bottom}" x2="{width - right}" '
                f'y2="{bottom}" stroke="#333333"/>',
                f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" '
                'stroke="#333333"/>',
                f'<text x="{left + plot_width / 2:.2f}" y="{bottom + 48}" '
                'text-anchor="middle" font-family="sans-serif" font-size="14">'
                'Actual load factor (alpha)</text>',
                f'<text x="24" y="{top + panel_height / 2:.2f}" '
                'text-anchor="middle" font-family="sans-serif" font-size="13" '
                f'transform="rotate(-90 24 {top + panel_height / 2:.2f})">'
                f'{y_label}</text>',
            )
        )

        for series_index, (_, _, _, color, dash) in enumerate(series):
            attribute = attributes[series_index]
            points = " ".join(
                f"{x_position(result.actual_load_factor):.2f},"
                f"{y_position(getattr(result, attribute)):.2f}"
                for result in results
            )
            dash_attribute = f' stroke-dasharray="{dash}"' if dash else ""
            lines.append(
                f'<polyline points="{points}" fill="none" stroke="{color}" '
                f'stroke-width="2.5"{dash_attribute}/>'
            )
            for result in results:
                lines.append(
                    f'<circle cx="{x_position(result.actual_load_factor):.2f}" '
                    f'cy="{y_position(getattr(result, attribute)):.2f}" r="3" '
                    f'fill="{color}"/>'
                )

    lines.append("</svg>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    rng = random.Random(RANDOM_SEED)
    results = [
        _measure_load_factor(target_load_factor, rng)
        for target_load_factor in TARGET_LOAD_FACTORS
    ]
    output_directory = Path(__file__).resolve().parent
    csv_path = output_directory / "compare_results.csv"
    svg_path = output_directory / "compare_results.svg"
    _write_csv(results, csv_path)
    _write_svg(results, svg_path)

    print(
        "target | actual | entries | chaining success measured/theory "
        "| linear success measured/theory | chaining failure measured/theory "
        "| linear failure measured/theory"
    )
    for result in results:
        print(
            f"{result.target_load_factor:>4.1f} | "
            f"{result.actual_load_factor:.6f} | "
            f"{result.entry_count:>4d} | "
            f"{result.chaining_success_measured:.4f}/"
            f"{result.chaining_success_theoretical:.4f} | "
            f"{result.linear_success_measured:.4f}/"
            f"{result.linear_success_theoretical:.4f} | "
            f"{result.chaining_failure_measured:.4f}/"
            f"{result.chaining_failure_theoretical:.4f} | "
            f"{result.linear_failure_measured:.4f}/"
            f"{result.linear_failure_theoretical:.4f}"
        )
    print(
        f"\nSeed: {RANDOM_SEED}; table capacity: {TABLE_CAPACITY}; "
        f"probes per kind and algorithm: {PROBES_PER_KIND}"
    )
    print(f"CSV: {csv_path}")
    print(f"SVG: {svg_path}")


if __name__ == "__main__":
    main()
