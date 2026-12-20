
import sys
import csv
import json
import random
from pathlib import Path

import chess
import chess.pgn

# ---------------------------------------------------------
# PROJECT PATHS
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.evaluation import predict_move


PGN_PATH = (
    PROJECT_ROOT
    / "ai"
    / "dataset"
    / "raw"
    / "lichess_AK_314285714_2026-12-06 (1).pgn"
)

OUTPUT_DIR = PROJECT_ROOT / "ai" / "evaluation"

# New output files: previous reports remain untouched.
CSV_PATH = (
    OUTPUT_DIR
    / "tactical_prediction_accuracy_comparison.csv"
)

JSON_PATH = (
    OUTPUT_DIR
    / "tactical_prediction_accuracy_summary.json"
)

LICHESS_USERNAME = "AK_314285714"

SAMPLE_SIZE = 300
RANDOM_SEED = 42
HIGH_RISK_THRESHOLD = 3.0


# ---------------------------------------------------------
# COLLECT HISTORICAL USER POSITIONS
# ---------------------------------------------------------

def collect_user_positions():

    if not PGN_PATH.exists():
        raise FileNotFoundError(
            f"PGN dataset not found: {PGN_PATH}"
        )

    rng = random.Random(RANDOM_SEED)

    selected_positions = []
    total_eligible_positions = 0
    total_games = 0
    skipped_custom_games = 0
    skipped_games_without_username = 0

    print("\nReading historical PGN dataset...")
    print(f"Dataset: {PGN_PATH.name}")

    with open(
        PGN_PATH,
        "r",
        encoding="utf-8",
        errors="replace"
    ) as pgn_file:

        while True:

            game = chess.pgn.read_game(pgn_file)

            if game is None:
                break

            total_games += 1

            white_name = game.headers.get("White", "")
            black_name = game.headers.get("Black", "")

            username = LICHESS_USERNAME.lower()

            if white_name.lower() == username:
                user_color = chess.WHITE

            elif black_name.lower() == username:
                user_color = chess.BLACK

            else:
                skipped_games_without_username += 1
                continue

            # Only standard starting positions.
            board = game.board()

            if board.fen() != chess.STARTING_FEN:
                skipped_custom_games += 1
                continue

            for actual_move in game.mainline_moves():

                if board.turn == user_color:

                    total_eligible_positions += 1

                    record = {
                        "board": board.copy(stack=False),
                        "previous_moves": list(
                            board.move_stack[-4:]
                        ),
                        "actual_move": actual_move.uci(),
                        "game_number": total_games,
                        "ply": board.ply()
                    }

                    # Reproducible reservoir sampling.
                    if len(selected_positions) < SAMPLE_SIZE:

                        selected_positions.append(record)

                    else:

                        replacement_index = rng.randrange(
                            total_eligible_positions
                        )

                        if replacement_index < SAMPLE_SIZE:

                            selected_positions[
                                replacement_index
                            ] = record

                board.push(actual_move)

            if total_games % 250 == 0:
                print(
                    f"Games read: {total_games} | "
                    f"Eligible positions: "
                    f"{total_eligible_positions}"
                )

    print("\nPGN collection completed.")
    print(f"Games read: {total_games}")

    print(
        "Games without matching username: "
        f"{skipped_games_without_username}"
    )

    print(
        "Custom-position games skipped: "
        f"{skipped_custom_games}"
    )

    print(
        "Eligible user positions: "
        f"{total_eligible_positions}"
    )

    print(
        "Selected sample: "
        f"{len(selected_positions)}"
    )

    return selected_positions


# ---------------------------------------------------------
# RANKING HELPERS
# ---------------------------------------------------------

def get_rankings(predictions):

    # Original CNN ranking uses original style score.
    original_ranked = sorted(
        predictions,
        key=lambda item: item["style_score"],
        reverse=True
    )

    # Adjusted ranking uses tactical-risk-adjusted score.
    adjusted_ranked = sorted(
        predictions,
        key=lambda item: item["adjusted_log_score"],
        reverse=True
    )

    return original_ranked, adjusted_ranked


def calculate_top_k_accuracy(ranked, actual_move, k):

    top_moves = [
        item["uci"]
        for item in ranked[:k]
    ]

    return actual_move in top_moves


def get_top_moves(ranked, k=5):

    return [
        item["uci"]
        for item in ranked[:k]
    ]


# ---------------------------------------------------------
# EVALUATE ORIGINAL AND ADJUSTED RANKINGS
# ---------------------------------------------------------

def evaluate_positions(positions, model, original_to_compact):

    results = []

    total = len(positions)
    skipped_positions = 0

    print("\nEvaluating historical positions...")
    print("Using the same trained checkpoint for both rankings.")

    for index, position in enumerate(positions, start=1):

        board = position["board"]
        previous_moves = position["previous_moves"]
        actual_move = position["actual_move"]

        try:

            if not board.is_valid():
                skipped_positions += 1
                continue

            actual_chess_move = chess.Move.from_uci(
                actual_move
            )

            if actual_chess_move not in board.legal_moves:
                skipped_positions += 1
                continue

            legal_move_count = board.legal_moves.count()

            predictions = predict_move.predict_moves(
                board=board,
                previous_moves=previous_moves,
                model=model,
                original_to_compact=original_to_compact,
                top_k=legal_move_count
            )

        except Exception as error:

            print(
                f"\nSkipping position {index}: {error}"
            )

            skipped_positions += 1
            continue

        if not predictions:
            skipped_positions += 1
            continue

        original_ranked, adjusted_ranked = get_rankings(
            predictions
        )

        if not original_ranked or not adjusted_ranked:
            skipped_positions += 1
            continue

        original_best = original_ranked[0]
        adjusted_best = adjusted_ranked[0]

        # -------------------------------------------------
        # TOP-K ACCURACY
        # -------------------------------------------------

        original_top1 = calculate_top_k_accuracy(
            original_ranked, actual_move, 1
        )

        original_top3 = calculate_top_k_accuracy(
            original_ranked, actual_move, 3
        )

        original_top5 = calculate_top_k_accuracy(
            original_ranked, actual_move, 5
        )

        adjusted_top1 = calculate_top_k_accuracy(
            adjusted_ranked, actual_move, 1
        )

        adjusted_top3 = calculate_top_k_accuracy(
            adjusted_ranked, actual_move, 3
        )

        adjusted_top5 = calculate_top_k_accuracy(
            adjusted_ranked, actual_move, 5
        )

        # -------------------------------------------------
        # TARGET COVERAGE
        # -------------------------------------------------

        represented_moves = {
            item["uci"]
            for item in predictions
        }

        target_represented = (
            actual_move in represented_moves
        )

        # -------------------------------------------------
        # TACTICAL RISK
        # -------------------------------------------------

        original_risk = float(
            original_best["tactical_risk"]
        )

        adjusted_risk = float(
            adjusted_best["tactical_risk"]
        )

        risk_reduced = adjusted_risk < original_risk

        move_changed = (
            original_best["uci"] != adjusted_best["uci"]
        )

        # -------------------------------------------------
        # SAVE POSITION RESULT
        # -------------------------------------------------

        results.append({

            "game_number": position["game_number"],
            "ply": position["ply"],
            "fen": board.fen(),

            "actual_user_move": actual_move,
            "target_represented": target_represented,

            "original_top_move": original_best["uci"],

            "original_top_style_score": (
                original_best["style_score"]
            ),

            "original_top_incremental_risk": original_risk,

            "original_top_5": " ".join(
                get_top_moves(original_ranked, 5)
            ),

            "original_top1_correct": original_top1,
            "original_top3_correct": original_top3,
            "original_top5_correct": original_top5,

            "adjusted_top_move": adjusted_best["uci"],

            "adjusted_top_style_score": (
                adjusted_best["style_score"]
            ),

            "adjusted_top_incremental_risk": adjusted_risk,

            "adjusted_top_5": " ".join(
                get_top_moves(adjusted_ranked, 5)
            ),

            "adjusted_top1_correct": adjusted_top1,
            "adjusted_top3_correct": adjusted_top3,
            "adjusted_top5_correct": adjusted_top5,

            "actual_move_retained_in_adjusted_top5": (
                adjusted_top5
            ),

            "move_changed": move_changed,
            "risk_reduced": risk_reduced
        })

        if index % 25 == 0 or index == total:

            print(
                f"Processed {index}/{total} positions | "
                f"Valid evaluations: {len(results)}"
            )

    print(
        f"\nSkipped positions: {skipped_positions}"
    )

    return results, skipped_positions


# ---------------------------------------------------------
# SAVE CSV
# ---------------------------------------------------------

def save_csv(results):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    if not results:
        print("\nNo results available to save.")
        return

    fieldnames = list(results[0].keys())

    with open(
        CSV_PATH,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(results)

    print(f"\nCSV saved: {CSV_PATH}")


# ---------------------------------------------------------
# ACCURACY SUMMARY HELPER
# ---------------------------------------------------------

def accuracy_summary(results, prefix):

    total = len(results)

    if total == 0:
        return {
            "top_1_percent": 0,
            "top_3_percent": 0,
            "top_5_percent": 0
        }

    top1 = sum(
        row[f"{prefix}_top1_correct"]
        for row in results
    )

    top3 = sum(
        row[f"{prefix}_top3_correct"]
        for row in results
    )

    top5 = sum(
        row[f"{prefix}_top5_correct"]
        for row in results
    )

    return {

        "top_1_correct": top1,
        "top_1_percent": round(
            top1 / total * 100, 2
        ),

        "top_3_correct": top3,
        "top_3_percent": round(
            top3 / total * 100, 2
        ),

        "top_5_correct": top5,
        "top_5_percent": round(
            top5 / total * 100, 2
        )
    }


# ---------------------------------------------------------
# CALCULATE FINAL SUMMARY
# ---------------------------------------------------------

def calculate_summary(
    results,
    selected_count,
    skipped_positions
):

    if not results:
        return {
            "selected_positions": selected_count,
            "evaluated_positions": 0,
            "skipped_positions": skipped_positions,
            "error": "No positions were successfully evaluated."
        }

    total = len(results)

    changed = sum(
        row["move_changed"]
        for row in results
    )

    reduced = sum(
        row["risk_reduced"]
        for row in results
    )

    represented = sum(
        row["target_represented"]
        for row in results
    )

    original_risks = [
        row["original_top_incremental_risk"]
        for row in results
    ]

    adjusted_risks = [
        row["adjusted_top_incremental_risk"]
        for row in results
    ]

    original_mean = sum(original_risks) / total
    adjusted_mean = sum(adjusted_risks) / total

    original_high_risk = sum(
        risk >= HIGH_RISK_THRESHOLD
        for risk in original_risks
    )

    adjusted_high_risk = sum(
        risk >= HIGH_RISK_THRESHOLD
        for risk in adjusted_risks
    )

    original_accuracy = accuracy_summary(
        results, "original"
    )

    adjusted_accuracy = accuracy_summary(
        results, "adjusted"
    )

    # Actual historical move retained in adjusted Top-5.
    adjusted_top5_retained = sum(
        row["actual_move_retained_in_adjusted_top5"]
        for row in results
    )

    summary = {

        "project": "Dare2Mate",

        "experiment": (
            "Original History CNN vs "
            "Experiment 1 Recovery with incremental "
            "tactical-risk adjustment"
        ),

        "checkpoint": str(
            predict_move.CHECKPOINT_PATH.relative_to(
                PROJECT_ROOT
            )
        ),

        "dataset": PGN_PATH.name,

        "sampling": {
            "sample_size_requested": SAMPLE_SIZE,
            "random_seed": RANDOM_SEED,
            "selected_positions": selected_count,
            "evaluated_positions": total,
            "skipped_positions": skipped_positions
        },

        "target_coverage": {
            "represented_targets": represented,
            "unrepresented_targets": total - represented,
            "coverage_percent": round(
                represented / total * 100, 2
            )
        },

        "original_cnn_accuracy": original_accuracy,

        "adjusted_cnn_accuracy": adjusted_accuracy,

        "accuracy_difference_percentage_points": {

            "top_1": round(
                adjusted_accuracy["top_1_percent"]
                - original_accuracy["top_1_percent"],
                2
            ),

            "top_3": round(
                adjusted_accuracy["top_3_percent"]
                - original_accuracy["top_3_percent"],
                2
            ),

            "top_5": round(
                adjusted_accuracy["top_5_percent"]
                - original_accuracy["top_5_percent"],
                2
            )
        },

        "adjusted_actual_move_retention": {
            "actual_moves_in_adjusted_top5": (
                adjusted_top5_retained
            ),
            "percentage": round(
                adjusted_top5_retained / total * 100,
                2
            )
        },

        "incremental_tactical_risk": {

            "original_average": round(
                original_mean, 4
            ),

            "adjusted_average": round(
                adjusted_mean, 4
            ),

            "average_risk_reduction": round(
                original_mean - adjusted_mean,
                4
            ),

            "original_high_risk_positions": (
                original_high_risk
            ),

            "adjusted_high_risk_positions": (
                adjusted_high_risk
            ),

            "high_risk_threshold": HIGH_RISK_THRESHOLD
        },

        "ranking_changes": {
            "positions_where_top_move_changed": changed,
            "positions_where_risk_decreased": reduced,
            "risk_weight": predict_move.TACTICAL_RISK_WEIGHT
        },

        "notes": [
            "Both rankings use the same Experiment 1 Recovery checkpoint.",
            "Original ranking uses the model style score.",
            "Adjusted ranking uses the existing incremental tactical-risk adjustment.",
            "Only the user's historical moves are used as target labels.",
            "Opponent moves are used only as board and history context.",
            "Only legal moves returned by the prediction system are ranked.",
            "Unrepresented actual moves count as incorrect.",
            "Tactical risk is an approximate one-reply material-risk estimate.",
            "This experiment does not measure objective chess strength.",
            "The sample is reproducible using the fixed random seed."
        ]
    }

    return summary


# ---------------------------------------------------------
# PRINT SUMMARY
# ---------------------------------------------------------

def print_summary(summary):

    print("\n" + "=" * 75)
    print("DARE2MATE - PREDICTION ACCURACY COMPARISON")
    print("=" * 75)

    if "error" in summary:
        print(summary["error"])
        return

    print("\nDATASET")

    print(
        "Selected positions:",
        summary["sampling"]["selected_positions"]
    )

    print(
        "Evaluated positions:",
        summary["sampling"]["evaluated_positions"]
    )

    print(
        "Skipped positions:",
        summary["sampling"]["skipped_positions"]
    )

    print("\nTARGET COVERAGE")

    print(
        "Represented targets:",
        summary["target_coverage"]["represented_targets"]
    )

    print(
        "Coverage:",
        summary["target_coverage"]["coverage_percent"],
        "%"
    )

    print("\nTOP-K ACCURACY")

    print(
        f"{'Metric':<15}"
        f"{'Original CNN':<18}"
        f"{'Adjusted CNN':<18}"
        f"{'Difference':<15}"
    )

    print("-" * 66)

    original = summary["original_cnn_accuracy"]
    adjusted = summary["adjusted_cnn_accuracy"]
    difference = summary["accuracy_difference_percentage_points"]

    for metric in ("top_1", "top_3", "top_5"):

        print(
            f"{metric.upper():<15}"
            f"{original[metric + '_percent']:<18.2f}"
            f"{adjusted[metric + '_percent']:<18.2f}"
            f"{difference[metric]:+.2f} pp"
        )

    print("\nINCREMENTAL TACTICAL RISK")

    risk = summary["incremental_tactical_risk"]

    print(
        "Original average:",
        risk["original_average"]
    )

    print(
        "Adjusted average:",
        risk["adjusted_average"]
    )

    print(
        "Average risk reduction:",
        risk["average_risk_reduction"]
    )

    print(
        "Original high-risk positions:",
        risk["original_high_risk_positions"]
    )

    print(
        "Adjusted high-risk positions:",
        risk["adjusted_high_risk_positions"]
    )

    print("\nRANKING CHANGES")

    changes = summary["ranking_changes"]

    print(
        "Top move changed:",
        changes["positions_where_top_move_changed"]
    )

    print(
        "Positions with reduced risk:",
        changes["positions_where_risk_decreased"]
    )

    print(
        "\nActual move retained in adjusted Top-5:",
        summary["adjusted_actual_move_retention"]["percentage"],
        "%"
    )

    print("\nCheckpoint:")
    print(summary["checkpoint"])

    print("\n" + "=" * 75)


# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------

def main():

    print("=" * 75)
    print("DARE2MATE - HISTORICAL PREDICTION ACCURACY EXPERIMENT")
    print("=" * 75)

    print("\nActive checkpoint:")
    print(predict_move.CHECKPOINT_PATH.name)

    positions = collect_user_positions()

    if not positions:
        print("\nNo eligible positions found.")
        return

    print("\nLoading existing History CNN...")

    original_to_compact, compact_to_original = (
        predict_move.load_move_mapping()
    )

    model = predict_move.load_trained_model(
        len(compact_to_original)
    )

    results, skipped_positions = evaluate_positions(
        positions,
        model,
        original_to_compact
    )

    if not results:
        print("\nNo successful evaluations. No report generated.")
        return

    save_csv(results)

    summary = calculate_summary(
        results,
        len(positions),
        skipped_positions
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        JSON_PATH,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            summary,
            file,
            indent=4
        )

    print_summary(summary)

    print("\nDetailed CSV:")
    print(CSV_PATH)

    print("\nSummary JSON:")
    print(JSON_PATH)

    print("\nEvaluation completed.")


if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        print("\nEvaluation cancelled.")

    except Exception as error:
        print(f"\nERROR: {error}")
        raise
