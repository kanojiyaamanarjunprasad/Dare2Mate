
import sys
from pathlib import Path

import chess

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.evaluation.predict_move import (
    get_piece_risk_snapshot,
    calculate_incremental_capture_risk,
    get_piece_value
)


def display_risks(board, piece_color, title):

    print("\n" + "=" * 65)
    print(title)
    print("=" * 65)

    risks = get_piece_risk_snapshot(
        board,
        piece_color
    )

    for square, risk in sorted(risks.items()):

        piece = board.piece_at(square)

        if piece is None:
            continue

        print(
            f"{piece.symbol():>3} "
            f"{chess.square_name(square):>4} "
            f"Value: {get_piece_value(piece):>4.1f} "
            f"Risk: {risk:>5.2f}"
        )


def main():

    fen = "4k3/8/8/8/8/8/3Rp3/3Q3K w - - 0 1"

    board = chess.Board(fen)

    moving_color = chess.WHITE

    move = chess.Move.from_uci("d2c2")

    print("DARE2MATE - INCREMENTAL RISK DEBUGGER")

    print("\nInitial position:")
    print(board)

    if move not in board.legal_moves:
        raise ValueError("Candidate move is illegal.")

    display_risks(
        board,
        moving_color,
        "WHITE PIECE RISK BEFORE CANDIDATE MOVE"
    )

    after_board = board.copy(stack=False)
    after_board.push(move)

    print("\nCandidate move:", board.san(move))

    print("\nPosition after candidate move:")
    print(after_board)

    display_risks(
        after_board,
        moving_color,
        "WHITE PIECE RISK AFTER CANDIDATE MOVE"
    )

    total_risk = calculate_incremental_capture_risk(
        board,
        move
    )

    print("\n" + "=" * 65)
    print(f"FINAL INCREMENTAL RISK: {total_risk:.2f}")
    print("=" * 65)


if __name__ == "__main__":
    main()
