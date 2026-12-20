
import sys
from pathlib import Path

import chess

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.evaluation.predict_move import (
    calculate_piece_capture_risk,
    calculate_incremental_capture_risk
)


def main():

    fen = "4k3/8/8/8/8/8/3Rp3/3Q3K w - - 0 1"

    board = chess.Board(fen)

    move = chess.Move.from_uci("d1f1")

    print("=" * 65)
    print("DARE2MATE - MOVED PIECE RISK DIAGNOSTIC")
    print("=" * 65)

    print("\nInitial position:")
    print(board)

    if move not in board.legal_moves:
        raise ValueError("Qf1 is not legal.")

    before_risk = calculate_piece_capture_risk(
        board,
        chess.D1,
        chess.BLACK
    )

    after_board = board.copy(stack=False)
    after_board.push(move)

    after_risk = calculate_piece_capture_risk(
        after_board,
        chess.F1,
        chess.BLACK
    )

    incremental_risk = calculate_incremental_capture_risk(
        board,
        move
    )

    print("\nCandidate move: Qf1")
    print("\nQueen risk at original square d1:", before_risk)
    print("Queen risk at destination square f1:", after_risk)
    print("Current incremental risk:", incremental_risk)

    print("\nExpected diagnostic interpretation:")
    print("- Original queen vulnerability is evaluated at d1.")
    print("- New queen vulnerability is evaluated at f1.")
    print("- The destination-square risk must not be hidden")
    print("  merely because the queen was already vulnerable.")

    print("\nPosition after Qf1:")
    print(after_board)

    print("\n" + "=" * 65)


if __name__ == "__main__":
    main()
