
import sys
from pathlib import Path

import chess

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.evaluation.predict_move import (
    calculate_immediate_capture_risk,
    calculate_tactical_penalty,
)


def run_test(name, fen, uci, minimum, maximum):

    board = chess.Board(fen)
    move = chess.Move.from_uci(uci)

    print(f"\nTEST: {name}")
    print("-" * 60)

    if not board.is_valid():
        print("RESULT: FAIL - Invalid test position.")
        return False

    if move not in board.legal_moves:
        print(f"RESULT: FAIL - Illegal move: {uci}")
        print(board)
        return False

    risk = calculate_immediate_capture_risk(board, move)

    passed = minimum <= risk <= maximum

    print(f"Move: {board.san(move)} ({uci})")
    print(f"Estimated material risk: {risk:.2f}")
    print(f"Expected range: {minimum:.2f} - {maximum:.2f}")

    print("RESULT: PASS" if passed else "RESULT: FAIL")

    return passed


def test_queen_hanging():

    return run_test(
        "Queen hanging to pawn",
        "4k3/8/4p3/8/8/8/8/3QK3 w - - 0 1",
        "d1d5",
        8.5,
        9.5
    )


def test_rook_hanging():

    return run_test(
        "Rook hanging to bishop",
        "6bk/8/8/8/8/8/8/3RK3 w - - 0 1",
        "d1d5",
        4.5,
        5.5
    )


def test_safe_queen_move():

    return run_test(
        "Safe queen move",
        "4k3/8/8/8/8/8/8/3QK3 w - - 0 1",
        "d1d4",
        0.0,
        0.0
    )


def test_knight_hanging():

    return run_test(
        "Knight hanging to pawn with king recapture",
        "4k3/8/8/8/8/4p3/8/1N2K3 w - - 0 1",
        "b1d2",
        1.9,
        2.1
    )


def test_en_passant():

    board = chess.Board(
        "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2"
    )

    move = chess.Move.from_uci("e5d6")

    print("\nTEST: En passant")
    print("-" * 60)

    if not board.is_valid() or move not in board.legal_moves:
        print("RESULT: FAIL - Invalid en passant setup.")
        return False

    if not board.is_en_passant(move):
        print("RESULT: FAIL - Move is not en passant.")
        return False

    test_board = board.copy(stack=False)
    test_board.push(move)

    passed = (
        test_board.piece_at(chess.D5) is None
        and test_board.piece_at(chess.D6) is not None
    )

    print("RESULT: PASS" if passed else "RESULT: FAIL")

    return passed


def test_penalty():

    board = chess.Board(
        "4k3/8/4p3/8/8/8/8/3QK3 w - - 0 1"
    )

    move = chess.Move.from_uci("d1d5")

    penalty, risk = calculate_tactical_penalty(board, move)

    passed = risk >= 8.5 and penalty > 0

    print("\nTEST: Tactical penalty")
    print("-" * 60)
    print(f"Risk: {risk:.2f}")
    print(f"Penalty: {penalty:.2f}")

    print("RESULT: PASS" if passed else "RESULT: FAIL")

    return passed


def main():

    print("=" * 60)
    print("DARE2MATE - TACTICAL SAFETY TESTS")
    print("=" * 60)

    tests = [
        test_queen_hanging,
        test_rook_hanging,
        test_safe_queen_move,
        test_knight_hanging,
        test_en_passant,
        test_penalty,
    ]

    results = []

    for test in tests:

        try:
            results.append(test())

        except Exception as error:
            print(f"\nERROR in {test.__name__}: {error}")
            results.append(False)

    passed = sum(results)
    failed = len(results) - passed

    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    print(f"Total: {len(results)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    if failed == 0:
        print("ALL TESTS PASSED")
    else:
        print("SOME TESTS FAILED - REVIEW BEFORE PROCEEDING")

    print("=" * 60)


if __name__ == "__main__":
    main()
