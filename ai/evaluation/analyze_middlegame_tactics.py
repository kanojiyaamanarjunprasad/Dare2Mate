
import json
import random
from collections import Counter
from pathlib import Path

import chess
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
EVALUATION_DIR = PROJECT_ROOT / "ai" / "evaluation"

INPUT_FILE = EVALUATION_DIR / "prediction_errors.csv"
SUMMARY_FILE = EVALUATION_DIR / "middlegame_tactical_summary.json"
SAMPLES_FILE = EVALUATION_DIR / "middlegame_tactical_samples.csv"

RANDOM_SEED = 42
MAX_SAMPLES = 60
MAX_SAMPLES_PER_GAME = 2


PIECE_NAMES = {
    chess.PAWN: "pawn",
    chess.KNIGHT: "knight",
    chess.BISHOP: "bishop",
    chess.ROOK: "rook",
    chess.QUEEN: "queen",
    chess.KING: "king",
}


def get_captured_piece(board, move):
    """Return the type of piece captured by a move."""

    if not board.is_capture(move):
        return "none"

    if board.is_en_passant(move):
        return "pawn"

    captured_piece = board.piece_at(move.to_square)

    if captured_piece is None:
        return "unknown"

    return PIECE_NAMES[captured_piece.piece_type]


def analyze_move(board, move):
    """Extract tactical properties of a legal move."""

    is_capture = board.is_capture(move)
    is_check = board.gives_check(move)

    return {
        "is_capture": is_capture,
        "is_check": is_check,
        "is_promotion": move.promotion is not None,
        "is_castling": board.is_castling(move),
        "captured_piece": get_captured_piece(board, move),
        "is_quiet_move": (
            not is_capture
            and not is_check
            and move.promotion is None
        ),
    }


def percentage(count, total):
    if total == 0:
        return 0.0

    return round(count / total * 100, 2)


def main():

    print("\nDARE2MATE - MIDDLEGAME TACTICAL ERROR ANALYSIS")
    print("=" * 60)

    if not INPUT_FILE.exists():
        print(f"ERROR: Input file not found:\n{INPUT_FILE}")
        return

    df = pd.read_csv(INPUT_FILE)

    required_columns = [
        "chess_phase",
        "fen",
        "actual_move_uci",
        "predicted_top1_uci",
        "actual_move_san",
        "predicted_top1_san",
        "game_number",
        "move_number",
        "player_color",
    ]

    missing = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing:
        print("ERROR: Missing columns:", missing)
        return

    middle = df[
        df["chess_phase"].astype(str).str.lower() == "middlegame"
    ].copy()

    print("Incorrect middlegame predictions:", len(middle))

    if middle.empty:
        print("No middlegame errors found.")
        return

    actual_capture_counts = Counter()
    predicted_capture_counts = Counter()

    actual_check_counts = Counter()
    predicted_check_counts = Counter()

    capture_piece_counts = Counter()
    tactical_combinations = Counter()

    analyzed_rows = []
    failed_rows = 0
    check_positions = 0

    for index, row in middle.iterrows():

        try:
            board = chess.Board(str(row["fen"]))

            actual_move = chess.Move.from_uci(
                str(row["actual_move_uci"])
            )

            predicted_move = chess.Move.from_uci(
                str(row["predicted_top1_uci"])
            )

            if actual_move not in board.legal_moves:
                failed_rows += 1
                continue

            if predicted_move not in board.legal_moves:
                failed_rows += 1
                continue

            actual = analyze_move(board, actual_move)
            predicted = analyze_move(board, predicted_move)

            if board.is_check():
                check_positions += 1

            actual_capture_counts[
                "capture" if actual["is_capture"] else "not_capture"
            ] += 1

            predicted_capture_counts[
                "capture" if predicted["is_capture"] else "not_capture"
            ] += 1

            actual_check_counts[
                "check" if actual["is_check"] else "not_check"
            ] += 1

            predicted_check_counts[
                "check" if predicted["is_check"] else "not_check"
            ] += 1

            if actual["is_capture"]:
                capture_piece_counts[actual["captured_piece"]] += 1

            if predicted["is_capture"]:
                predicted_capture_counts[
                    "captured_" + predicted["captured_piece"]
                ] += 1

            if actual["is_capture"] and not predicted["is_capture"]:
                combination = "missed_capture"

            elif actual["is_check"] and not predicted["is_check"]:
                combination = "missed_check"

            elif actual["is_capture"] and predicted["is_capture"]:
                combination = "both_capture"

            elif actual["is_check"] and predicted["is_check"]:
                combination = "both_check"

            elif actual["is_quiet_move"] and predicted["is_quiet_move"]:
                combination = "both_quiet"

            else:
                combination = "other"

            tactical_combinations[combination] += 1

            analyzed_rows.append({

                "validation_index": index,
                "game_number": row["game_number"],
                "move_number": row["move_number"],
                "player_color": row["player_color"],

                "fen": row["fen"],

                "actual_move_san": row["actual_move_san"],
                "predicted_move_san": row["predicted_top1_san"],

                "actual_move_uci": actual_move.uci(),
                "predicted_move_uci": predicted_move.uci(),

                "actual_capture": actual["is_capture"],
                "predicted_capture": predicted["is_capture"],

                "actual_captured_piece": actual["captured_piece"],
                "predicted_captured_piece": predicted["captured_piece"],

                "actual_check": actual["is_check"],
                "predicted_check": predicted["is_check"],

                "actual_promotion": actual["is_promotion"],
                "predicted_promotion": predicted["is_promotion"],

                "actual_castling": actual["is_castling"],
                "predicted_castling": predicted["is_castling"],

                "actual_quiet_move": actual["is_quiet_move"],
                "predicted_quiet_move": predicted["is_quiet_move"],

                "tactical_category": combination,

                "board_was_in_check": board.is_check(),

            })

        except Exception:
            failed_rows += 1

    results = pd.DataFrame(analyzed_rows)

    total = len(results)

    if total == 0:
        print("ERROR: No positions could be analyzed.")
        return

    # Select samples from different games.
    # No more than two samples from any one game.

    sample_frames = []

    for _, game_group in results.groupby("game_number"):

        selected = game_group.sample(
            n=min(MAX_SAMPLES_PER_GAME, len(game_group)),
            random_state=RANDOM_SEED
        )

        sample_frames.append(selected)

    if sample_frames:
        samples = pd.concat(sample_frames, ignore_index=True)

        if len(samples) > MAX_SAMPLES:
            samples = samples.sample(
                n=MAX_SAMPLES,
                random_state=RANDOM_SEED
            )

        samples = samples.sort_values(
            ["game_number", "move_number"]
        )

        samples.to_csv(SAMPLES_FILE, index=False)

    summary = {

        "total_incorrect_middlegame_predictions": len(middle),

        "successfully_analyzed": total,

        "failed_positions": failed_rows,

        "positions_where_player_was_in_check": check_positions,

        "actual_capture_counts": dict(actual_capture_counts),

        "predicted_capture_counts": dict(predicted_capture_counts),

        "actual_check_counts": dict(actual_check_counts),

        "predicted_check_counts": dict(predicted_check_counts),

        "actual_captured_piece_counts": dict(capture_piece_counts),

        "tactical_combinations": dict(tactical_combinations),

        "percentages": {

            "actual_moves_that_were_captures":
                percentage(actual_capture_counts["capture"], total),

            "predicted_moves_that_were_captures":
                percentage(predicted_capture_counts["capture"], total),

            "actual_moves_that_gave_check":
                percentage(actual_check_counts["check"], total),

            "predicted_moves_that_gave_check":
                percentage(predicted_check_counts["check"], total),

            "missed_capture_percentage":
                percentage(tactical_combinations["missed_capture"], total),

            "missed_check_percentage":
                percentage(tactical_combinations["missed_check"], total),

        },

    }

    with open(SUMMARY_FILE, "w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4)

    print("\n" + "=" * 60)
    print("ACTUAL MOVES VS MODEL PREDICTIONS")
    print("=" * 60)

    print("\nCAPTURES")
    print("Actual captures:",
          actual_capture_counts["capture"],
          f"({percentage(actual_capture_counts['capture'], total)}%)")

    print("Predicted captures:",
          predicted_capture_counts["capture"],
          f"({percentage(predicted_capture_counts['capture'], total)}%)")

    print("\nCHECKS")
    print("Actual checks:",
          actual_check_counts["check"],
          f"({percentage(actual_check_counts['check'], total)}%)")

    print("Predicted checks:",
          predicted_check_counts["check"],
          f"({percentage(predicted_check_counts['check'], total)}%)")

    print("\nPIECES CAPTURED BY YOUR ACTUAL MOVES")

    for piece, count in capture_piece_counts.most_common():
        print(f"{piece}: {count}")

    print("\nTACTICAL ERROR CATEGORIES")

    for category, count in tactical_combinations.most_common():
        print(
            f"{category}: {count} "
            f"({percentage(count, total)}%)"
        )

    print("\nPositions where the player was in check:",
          check_positions)

    print("\nSuccessfully analyzed:", total)
    print("Failed positions:", failed_rows)

    print("\nFiles saved:")
    print(SUMMARY_FILE)
    print(SAMPLES_FILE)

    print("\nTactical analysis completed successfully!")


if __name__ == "__main__":
    main()
