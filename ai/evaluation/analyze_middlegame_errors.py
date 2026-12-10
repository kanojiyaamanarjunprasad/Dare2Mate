
import json
from pathlib import Path

import pandas as pd
import chess


# --------------------------------------------------
# PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EVALUATION_DIR = PROJECT_ROOT / "ai" / "evaluation"

INPUT_FILE = EVALUATION_DIR / "prediction_errors.csv"

SUMMARY_FILE = EVALUATION_DIR / "middlegame_error_summary.json"
SAMPLES_FILE = EVALUATION_DIR / "middlegame_error_samples.csv"


# --------------------------------------------------
# HELPER: ANALYZE A CHESS MOVE
# --------------------------------------------------

def analyze_move(board, move):
    return {
        "is_capture": board.is_capture(move),
        "is_check": board.gives_check(move),
        "is_promotion": move.promotion is not None,
        "is_castling": board.is_castling(move),
        "is_en_passant": board.is_en_passant(move),
        "is_check_evasion": board.is_check(),
        "is_quiet_move": (
            not board.is_capture(move)
            and not board.gives_check(move)
            and move.promotion is None
        )
    }


def increment_counter(counter, features):
    for feature, value in features.items():
        if value:
            counter[feature] = counter.get(feature, 0) + 1


# --------------------------------------------------
# MAIN ANALYSIS
# --------------------------------------------------

def main():

    print("\nDare2Mate - Middlegame Error Analysis")
    print("=" * 50)

    if not INPUT_FILE.exists():
        print(f"ERROR: Input file not found: {INPUT_FILE}")
        return

    df = pd.read_csv(INPUT_FILE)

    required_columns = [
        "chess_phase",
        "fen",
        "actual_move_uci",
        "predicted_top1_uci",
        "player_color",
        "game_number",
        "move_number",
        "actual_move_san",
        "predicted_top1_san"
    ]

    missing = [col for col in required_columns if col not in df.columns]

    if missing:
        print("Missing required columns:", missing)
        return

    # Only incorrect middlegame predictions
    middle = df[
        df["chess_phase"].astype(str).str.lower() == "middlegame"
    ].copy()

    print("Total incorrect middlegame predictions:", len(middle))

    if middle.empty:
        print("No middlegame errors found.")
        return

    # --------------------------------------------------
    # COUNTERS
    # --------------------------------------------------

    actual_counts = {}
    predicted_counts = {}

    color_counts = {}
    check_positions = 0

    analyzed_rows = []
    failed_rows = 0

    # --------------------------------------------------
    # ANALYZE EACH POSITION
    # --------------------------------------------------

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

            actual_features = analyze_move(board, actual_move)
            predicted_features = analyze_move(board, predicted_move)

            increment_counter(actual_counts, actual_features)
            increment_counter(predicted_counts, predicted_features)

            if board.is_check():
                check_positions += 1

            color = str(row["player_color"]).lower()
            color_counts[color] = color_counts.get(color, 0) + 1

            analyzed_rows.append({

                "validation_index": index,
                "game_number": row["game_number"],
                "move_number": row["move_number"],
                "player_color": row["player_color"],
                "fen": row["fen"],

                "actual_move_uci": actual_move.uci(),
                "actual_move_san": row["actual_move_san"],

                "predicted_move_uci": predicted_move.uci(),
                "predicted_move_san": row["predicted_top1_san"],

                "actual_capture": actual_features["is_capture"],
                "actual_check": actual_features["is_check"],
                "actual_promotion": actual_features["is_promotion"],
                "actual_castling": actual_features["is_castling"],
                "actual_en_passant": actual_features["is_en_passant"],
                "actual_check_evasion": actual_features["is_check_evasion"],

                "predicted_capture": predicted_features["is_capture"],
                "predicted_check": predicted_features["is_check"],
                "predicted_promotion": predicted_features["is_promotion"],
                "predicted_castling": predicted_features["is_castling"],
                "predicted_en_passant": predicted_features["is_en_passant"],
                "predicted_check_evasion": predicted_features["is_check_evasion"]

            })

        except Exception:
            failed_rows += 1

    # --------------------------------------------------
    # SAVE SAMPLE POSITIONS
    # --------------------------------------------------

    results_df = pd.DataFrame(analyzed_rows)

    if not results_df.empty:
        results_df.head(30).to_csv(SAMPLES_FILE, index=False)

    # --------------------------------------------------
    # BUILD SUMMARY
    # --------------------------------------------------

    summary = {
        "total_incorrect_middlegame_predictions": len(middle),
        "successfully_analyzed": len(results_df),
        "failed_positions": failed_rows,
        "positions_where_player_was_in_check": check_positions,
        "color_distribution": color_counts,
        "actual_move_features": actual_counts,
        "predicted_move_features": predicted_counts
    }

    with open(SUMMARY_FILE, "w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4)

    # --------------------------------------------------
    # DISPLAY RESULTS
    # --------------------------------------------------

    print("\n" + "=" * 50)
    print("ACTUAL MOVES - MISSED BY THE MODEL")
    print("=" * 50)

    for feature, count in actual_counts.items():
        percentage = count / len(results_df) * 100
        print(f"{feature}: {count} ({percentage:.2f}%)")

    print("\n" + "=" * 50)
    print("MODEL'S PREDICTED MOVES")
    print("=" * 50)

    for feature, count in predicted_counts.items():
        percentage = count / len(results_df) * 100
        print(f"{feature}: {count} ({percentage:.2f}%)")

    print("\nColor distribution:", color_counts)

    print("\nSuccessfully analyzed:", len(results_df))
    print("Failed positions:", failed_rows)

    print("\nFiles saved:")
    print(SUMMARY_FILE)
    print(SAMPLES_FILE)

    print("\nAnalysis completed successfully!")


if __name__ == "__main__":
    main()
