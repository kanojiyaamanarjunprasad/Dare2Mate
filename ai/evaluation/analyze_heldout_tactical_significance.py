
import csv
import json
import math
import random
from collections import defaultdict
from pathlib import Path

import chess


ROOT_DIR = Path(__file__).resolve().parents[2]

INPUT_CSV = (
    ROOT_DIR
    / "ai"
    / "evaluation"
    / "heldout_tactical_prediction_comparison.csv"
)

OUTPUT_JSON = (
    ROOT_DIR
    / "ai"
    / "evaluation"
    / "heldout_tactical_significance_report.json"
)

BOOTSTRAP_REPLICATES = 10000
RANDOM_SEED = 42

TOP_K_COLUMNS = {
    "top_1": ("original_top1_correct", "adjusted_top1_correct"),
    "top_3": ("original_top3_correct", "adjusted_top3_correct"),
    "top_5": ("original_top5_correct", "adjusted_top5_correct"),
}

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
}


def parse_bool(value):
    return str(value).strip().lower() in {
        "true", "1", "yes"
    }


def normalize_color(value):
    value = str(value).strip().lower()

    if value in {"white", "w", "1"}:
        return "White"

    if value in {"black", "b", "0"}:
        return "Black"

    return "Unknown"


def determine_game_phase(fen):
    """
    Approximate phase classification using remaining
    non-pawn material.

    Opening: material > 45
    Middlegame: material > 20
    Endgame: otherwise
    """
    board = chess.Board(fen)

    material = 0

    for piece_type, value in PIECE_VALUES.items():
        material += (
            len(board.pieces(piece_type, chess.WHITE))
            + len(board.pieces(piece_type, chess.BLACK))
        ) * value

    if material > 45:
        return "Opening"

    if material > 20:
        return "Middlegame"

    return "Endgame"


def load_rows():
    if not INPUT_CSV.exists():
        raise FileNotFoundError(
            f"Input CSV not found: {INPUT_CSV}"
        )

    rows = []

    with INPUT_CSV.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        reader = csv.DictReader(file)

        required_columns = {
            "game_number",
            "player_color",
            "fen",
            *[
                column
                for pair in TOP_K_COLUMNS.values()
                for column in pair
            ],
        }

        missing = required_columns - set(reader.fieldnames or [])

        if missing:
            raise ValueError(
                f"Missing CSV columns: {sorted(missing)}"
            )

        for row in reader:
            row["_game"] = str(row["game_number"])
            row["_color"] = normalize_color(row["player_color"])
            row["_phase"] = determine_game_phase(row["fen"])

            for metric, (original_col, adjusted_col) in (
                TOP_K_COLUMNS.items()
            ):
                row[f"_{metric}_original"] = parse_bool(
                    row[original_col]
                )
                row[f"_{metric}_adjusted"] = parse_bool(
                    row[adjusted_col]
                )

            rows.append(row)

    return rows


def mcnemar_exact(original_values, adjusted_values):
    """
    Two-sided exact McNemar test.

    b: original incorrect, adjusted correct
    c: original correct, adjusted incorrect
    """
    improved = 0
    worsened = 0

    for original, adjusted in zip(
        original_values,
        adjusted_values
    ):
        if not original and adjusted:
            improved += 1
        elif original and not adjusted:
            worsened += 1

    discordant = improved + worsened

    if discordant == 0:
        p_value = 1.0
    else:
        smaller = min(improved, worsened)

        probability = sum(
            math.comb(discordant, k)
            for k in range(smaller + 1)
        ) / (2 ** discordant)

        p_value = min(1.0, 2.0 * probability)

    return {
        "original_wrong_adjusted_correct": improved,
        "original_correct_adjusted_wrong": worsened,
        "discordant_positions": discordant,
        "exact_mcnemar_p_value": p_value,
    }


def calculate_accuracy(values):
    if not values:
        return 0.0

    return sum(values) / len(values) * 100.0


def grouped_accuracy(rows, group_field):
    groups = defaultdict(list)

    for row in rows:
        groups[row[group_field]].append(row)

    result = {}

    for group_name, group_rows in sorted(groups.items()):
        metrics = {}

        for metric in TOP_K_COLUMNS:
            original = [
                row[f"_{metric}_original"]
                for row in group_rows
            ]

            adjusted = [
                row[f"_{metric}_adjusted"]
                for row in group_rows
            ]

            metrics[metric] = {
                "original_percent": round(
                    calculate_accuracy(original), 2
                ),
                "adjusted_percent": round(
                    calculate_accuracy(adjusted), 2
                ),
                "difference_percentage_points": round(
                    calculate_accuracy(adjusted)
                    - calculate_accuracy(original),
                    2
                ),
            }

        result[group_name] = {
            "positions": len(group_rows),
            "metrics": metrics,
        }

    return result


def cluster_bootstrap(rows, metric):
    """
    Resample complete games rather than individual positions.
    This accounts for positions being clustered within games.
    """
    games = defaultdict(list)

    for row in rows:
        games[row["_game"]].append(row)

    game_ids = list(games.keys())

    if len(game_ids) < 2:
        raise ValueError(
            "At least two games are required for bootstrap."
        )

    rng = random.Random(RANDOM_SEED)
    differences = []

    for _ in range(BOOTSTRAP_REPLICATES):
        sampled_ids = [
            rng.choice(game_ids)
            for _ in range(len(game_ids))
        ]

        original_correct = 0
        adjusted_correct = 0
        total_positions = 0

        for game_id in sampled_ids:
            for row in games[game_id]:
                original_correct += int(
                    row[f"_{metric}_original"]
                )

                adjusted_correct += int(
                    row[f"_{metric}_adjusted"]
                )

                total_positions += 1

        if total_positions:
            difference = (
                adjusted_correct - original_correct
            ) / total_positions * 100.0

            differences.append(difference)

    differences.sort()

    lower_index = int(
        0.025 * len(differences)
    )

    upper_index = min(
        len(differences) - 1,
        int(0.975 * len(differences))
    )

    return {
        "games": len(game_ids),
        "bootstrap_replicates": BOOTSTRAP_REPLICATES,
        "confidence_level": "95%",
        "difference_percentage_points": round(
            sum(differences) / len(differences), 3
        ),
        "confidence_interval_lower": round(
            differences[lower_index], 3
        ),
        "confidence_interval_upper": round(
            differences[upper_index], 3
        ),
        "interpretation": (
            "The interval is entirely above zero."
            if differences[lower_index] > 0
            else (
                "The interval includes zero."
                if differences[upper_index] >= 0
                else "The interval is entirely below zero."
            )
        ),
    }


def main():
    rows = load_rows()

    print("=" * 65)
    print("HELD-OUT TACTICAL ADJUSTMENT: SIGNIFICANCE ANALYSIS")
    print("=" * 65)

    print(f"Evaluated positions: {len(rows)}")

    game_count = len({
        row["_game"] for row in rows
    })

    print(f"Distinct games: {game_count}")

    paired_results = {}

    for metric in TOP_K_COLUMNS:
        original = [
            row[f"_{metric}_original"]
            for row in rows
        ]

        adjusted = [
            row[f"_{metric}_adjusted"]
            for row in rows
        ]

        result = mcnemar_exact(original, adjusted)

        result["original_accuracy_percent"] = round(
            calculate_accuracy(original), 2
        )

        result["adjusted_accuracy_percent"] = round(
            calculate_accuracy(adjusted), 2
        )

        result["difference_percentage_points"] = round(
            calculate_accuracy(adjusted)
            - calculate_accuracy(original),
            2
        )

        result["game_cluster_bootstrap"] = (
            cluster_bootstrap(rows, metric)
        )

        paired_results[metric] = result

        print(f"\n{metric.upper()}")
        print(
            "Original -> adjusted:",
            result["original_accuracy_percent"],
            "->",
            result["adjusted_accuracy_percent"],
            "%"
        )
        print(
            "Accuracy difference:",
            result["difference_percentage_points"],
            "percentage points"
        )
        print(
            "Incorrect -> correct:",
            result["original_wrong_adjusted_correct"]
        )
        print(
            "Correct -> incorrect:",
            result["original_correct_adjusted_wrong"]
        )
        print(
            "Exact McNemar p-value:",
            f"{result['exact_mcnemar_p_value']:.6f}"
        )
        print(
            "Game-cluster bootstrap 95% CI:",
            result["game_cluster_bootstrap"][
                "confidence_interval_lower"
            ],
            "to",
            result["game_cluster_bootstrap"][
                "confidence_interval_upper"
            ],
            "percentage points"
        )

    phase_results = grouped_accuracy(rows, "_phase")
    color_results = grouped_accuracy(rows, "_color")

    report = {
        "experiment": (
            "Statistical reliability analysis of held-out "
            "tactical-risk adjustment"
        ),
        "input_csv": str(
            INPUT_CSV.relative_to(ROOT_DIR)
        ),
        "total_positions": len(rows),
        "distinct_games": game_count,
        "paired_tests": paired_results,
        "accuracy_by_game_phase": phase_results,
        "accuracy_by_player_color": color_results,
        "method_notes": [
            "McNemar tests compare paired position-level outcomes.",
            "The exact McNemar test assumes independent pairs.",
            "Positions within the same game may be correlated.",
            "Game-cluster bootstrap resamples complete games.",
            "Game phase is an approximate material-based classification.",
            "This analysis does not measure objective chess strength.",
        ],
    }

    OUTPUT_JSON.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8"
    )

    print("\nACCURACY BY GAME PHASE")

    for phase, result in phase_results.items():
        top1 = result["metrics"]["top_1"]

        print(
            f"{phase}: {result['positions']} positions | "
            f"Original {top1['original_percent']}% | "
            f"Adjusted {top1['adjusted_percent']}% | "
            f"Difference {top1['difference_percentage_points']} pp"
        )

    print("\nACCURACY BY PLAYER COLOR")

    for color, result in color_results.items():
        top1 = result["metrics"]["top_1"]

        print(
            f"{color}: {result['positions']} positions | "
            f"Original {top1['original_percent']}% | "
            f"Adjusted {top1['adjusted_percent']}% | "
            f"Difference {top1['difference_percentage_points']} pp"
        )

    print("\nReport saved:")
    print(OUTPUT_JSON)

    print("\nAnalysis completed.")


if __name__ == "__main__":
    main()
