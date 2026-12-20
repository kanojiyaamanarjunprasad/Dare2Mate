
import sys
import csv
import json
import random
from pathlib import Path

import chess
import chess.pgn

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.evaluation.predict_move import (
    calculate_immediate_capture_risk,
    PIECE_VALUES
)

# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------

PGN_PATH = (
    PROJECT_ROOT
    / "ai"
    / "dataset"
    / "raw"
    / "lichess_AK_314285714_2026-12-06 (1).pgn"
)

OUTPUT_DIR = PROJECT_ROOT / "ai" / "evaluation"

CSV_PATH = (
    OUTPUT_DIR
    / "historical_move_sacrifice_analysis.csv"
)

JSON_PATH = (
    OUTPUT_DIR
    / "historical_move_sacrifice_summary.json"
)

USERNAME = "AK_314285714"

SAMPLE_LIMIT = 2000
RANDOM_SEED = 42


# ---------------------------------------------------------
# MATERIAL HELPERS
# ---------------------------------------------------------

def get_piece_value(piece):

    if piece is None:
        return 0.0

    return PIECE_VALUES.get(piece.piece_type, 0.0)


def get_captured_piece(board, move):

    if not board.is_capture(move):
        return None

    if board.is_en_passant(move):

        square = (
            move.to_square - 8
            if board.turn == chess.WHITE
            else move.to_square + 8
        )

        return board.piece_at(square)

    return board.piece_at(move.to_square)


# ---------------------------------------------------------
# ANALYZE ACTUAL HISTORICAL EXCHANGE
# ---------------------------------------------------------

def analyze_actual_move(
    board,
    user_move,
    opponent_reply,
    user_reply
):

    moving_piece = board.piece_at(user_move.from_square)

    moved_piece_value = get_piece_value(moving_piece)

    # Calculate the immediate risk estimate for this move.
    estimated_risk = calculate_immediate_capture_risk(
        board,
        user_move
    )

    position_after_user_move = board.copy(stack=False)
    position_after_user_move.push(user_move)

    # Identify what the opponent actually captured.
    opponent_capture_piece = get_captured_piece(
        position_after_user_move,
        opponent_reply
    )

    opponent_captured_moved_piece = (
        opponent_capture_piece is not None
        and opponent_reply.to_square == user_move.to_square
    )

    opponent_captured_piece_value = get_piece_value(
        opponent_capture_piece
    )

    opponent_attacker = position_after_user_move.piece_at(
        opponent_reply.from_square
    )

    opponent_attacker_value = get_piece_value(
        opponent_attacker
    )

    position_after_opponent_reply = (
        position_after_user_move.copy(stack=False)
    )

    opponent_reply_legal = (
        opponent_reply in position_after_user_move.legal_moves
    )

    if opponent_reply_legal:
        position_after_opponent_reply.push(opponent_reply)

    # Check whether the user's next actual move recaptured
    # the opponent's capturing piece on the same square.
    user_recaptured_attacker = False
    user_recapture_piece_value = 0.0

    if (
        opponent_reply_legal
        and user_reply is not None
        and user_reply in position_after_opponent_reply.legal_moves
        and opponent_captured_moved_piece
    ):

        recaptured_piece = get_captured_piece(
            position_after_opponent_reply,
            user_reply
        )

        user_recaptured_attacker = (
            recaptured_piece is not None
            and user_reply.to_square == opponent_reply.to_square
        )

        if user_recaptured_attacker:
            user_recapture_piece_value = get_piece_value(
                recaptured_piece
            )

    # Isolated material result of this capture/recapture.
    #
    # Positive: material lost by the user.
    # Zero: equal exchange.
    # Negative: favourable exchange for the user.
    #
    # This is not a full evaluation of the position.
    if opponent_captured_moved_piece:

        net_exchange_loss = (
            opponent_captured_piece_value
            - user_recapture_piece_value
        )

    else:
        net_exchange_loss = 0.0

    return {
        "user_move": user_move.uci(),

        "moving_piece": (
            chess.piece_name(moving_piece.piece_type)
            if moving_piece
            else "unknown"
        ),

        "moving_piece_value": moved_piece_value,

        "user_move_was_capture": board.is_capture(user_move),

        "estimated_immediate_risk": estimated_risk,

        "actual_opponent_reply": opponent_reply.uci(),

        "opponent_reply_was_capture": (
            opponent_capture_piece is not None
        ),

        "opponent_captured_moved_piece": (
            opponent_captured_moved_piece
        ),

        "opponent_captured_piece_value": (
            opponent_captured_piece_value
        ),

        "opponent_attacker_value": (
            opponent_attacker_value
        ),

        "user_reply": (
            user_reply.uci()
            if user_reply is not None
            else ""
        ),

        "user_recaptured_attacker": (
            user_recaptured_attacker
        ),

        "user_recapture_piece_value": (
            user_recapture_piece_value
        ),

        "net_exchange_material_loss": net_exchange_loss
    }


# ---------------------------------------------------------
# COLLECT A SAMPLE ACROSS THE COMPLETE DATASET
# ---------------------------------------------------------

def collect_records():

    if not PGN_PATH.exists():
        raise FileNotFoundError(
            f"PGN file not found: {PGN_PATH}"
        )

    rng = random.Random(RANDOM_SEED)

    selected_records = []

    total_games = 0
    eligible_positions = 0
    custom_games = 0
    games_without_user = 0

    print("Reading the complete historical PGN dataset...")
    print(f"Sample limit: {SAMPLE_LIMIT}")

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

            if white_name.lower() == USERNAME.lower():
                user_color = chess.WHITE

            elif black_name.lower() == USERNAME.lower():
                user_color = chess.BLACK

            else:
                games_without_user += 1
                continue

            board = game.board()

            if board.fen() != chess.STARTING_FEN:
                custom_games += 1
                continue

            moves = list(game.mainline_moves())

            for index, user_move in enumerate(moves):

                if board.turn != user_color:
                    board.push(user_move)
                    continue

                opponent_index = index + 1
                user_reply_index = index + 2

                if opponent_index >= len(moves):
                    board.push(user_move)
                    continue

                opponent_reply = moves[opponent_index]

                user_reply = (
                    moves[user_reply_index]
                    if user_reply_index < len(moves)
                    else None
                )

                eligible_positions += 1

                record = analyze_actual_move(
                    board,
                    user_move,
                    opponent_reply,
                    user_reply
                )

                record["game_number"] = total_games
                record["ply"] = board.ply() + 1

                # Reservoir sampling across all eligible games.
                if len(selected_records) < SAMPLE_LIMIT:

                    selected_records.append(record)

                else:

                    replacement_index = rng.randrange(
                        eligible_positions
                    )

                    if replacement_index < SAMPLE_LIMIT:

                        selected_records[
                            replacement_index
                        ] = record

                board.push(user_move)

                # The next loop iteration processes the opponent's move.
                # The normal board traversal then continues.

            if total_games % 250 == 0:

                print(
                    f"Games read: {total_games} | "
                    f"Eligible moves: {eligible_positions} | "
                    f"Sample: {len(selected_records)}"
                )

    print("\nDataset collection completed.")
    print(f"Games read: {total_games}")
    print(f"Games without matching username: {games_without_user}")
    print(f"Custom-position games skipped: {custom_games}")
    print(f"Eligible user moves: {eligible_positions}")
    print(f"Selected sample: {len(selected_records)}")

    return selected_records, total_games, eligible_positions


# ---------------------------------------------------------
# BUILD SUMMARY
# ---------------------------------------------------------

def build_summary(records, games, eligible_positions):

    total = len(records)

    if total == 0:
        raise ValueError("No historical records collected.")

    high_risk = [
        row for row in records
        if row["estimated_immediate_risk"] >= 3.0
    ]

    opponent_captured_moved_piece = [
        row for row in records
        if row["opponent_captured_moved_piece"]
    ]

    recaptured = [
        row for row in opponent_captured_moved_piece
        if row["user_recaptured_attacker"]
    ]

    not_recaptured = [
        row for row in opponent_captured_moved_piece
        if not row["user_recaptured_attacker"]
    ]

    favourable_or_equal = [
        row for row in opponent_captured_moved_piece
        if row["net_exchange_material_loss"] <= 0
    ]

    unfavourable_exchange = [
        row for row in opponent_captured_moved_piece
        if row["net_exchange_material_loss"] > 0
    ]

    actual_capture_moves = [
        row for row in records
        if row["user_move_was_capture"]
    ]

    risk_total = sum(
        row["estimated_immediate_risk"]
        for row in records
    )

    exchange_loss_total = sum(
        row["net_exchange_material_loss"]
        for row in opponent_captured_moved_piece
    )

    summary = {
        "games_read": games,
        "eligible_user_moves_in_dataset": eligible_positions,
        "sampled_user_moves": total,

        "sample_average_immediate_risk": round(
            risk_total / total,
            4
        ),

        "moves_with_estimated_risk_3_or_more": len(high_risk),

        "user_capture_moves": len(actual_capture_moves),

        "opponent_actually_captured_moved_piece": (
            len(opponent_captured_moved_piece)
        ),

        "captured_moved_piece_and_user_recaptured_attacker": (
            len(recaptured)
        ),

        "captured_moved_piece_not_recaptured_in_next_reply": (
            len(not_recaptured)
        ),

        "equal_or_favourable_immediate_exchange": (
            len(favourable_or_equal)
        ),

        "unfavourable_immediate_exchange": (
            len(unfavourable_exchange)
        ),

        "average_net_exchange_material_loss_when_moved_piece_captured": (
            round(
                exchange_loss_total
                / len(opponent_captured_moved_piece),
                4
            )
            if opponent_captured_moved_piece
            else 0.0
        ),

        "interpretation": (
            "The analysis samples positions across the complete PGN. "
            "It measures only the immediate capture and the user's "
            "next actual recapture on the same square. It does not "
            "evaluate later tactical compensation, checkmate threats, "
            "positional compensation, or objective sacrifice quality. "
            "A move not recaptured immediately is not automatically "
            "a blunder."
        )
    }

    return summary


# ---------------------------------------------------------
# SAVE RESULTS
# ---------------------------------------------------------

def save_results(records, summary):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    if records:

        with open(
            CSV_PATH,
            "w",
            newline="",
            encoding="utf-8"
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=list(records[0].keys())
            )

            writer.writeheader()
            writer.writerows(records)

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


# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------

def main():

    print("=" * 70)
    print("DARE2MATE - FULL HISTORICAL EXCHANGE ANALYSIS")
    print("=" * 70)

    records, games, eligible_positions = collect_records()

    if not records:
        print("No eligible records found.")
        return

    summary = build_summary(
        records,
        games,
        eligible_positions
    )

    save_results(records, summary)

    print("\nHISTORICAL EXCHANGE SUMMARY")
    print("-" * 70)

    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\nCSV saved:", CSV_PATH)
    print("JSON saved:", JSON_PATH)

    print("\nAnalysis completed.")


if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        print("\nAnalysis cancelled.")

    except Exception as error:
        print(f"\nERROR: {error}")
        raise
