
import sys
from pathlib import Path

import chess

# ---------------------------------------------------------
# PROJECT PATH
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.evaluation.predict_move import (
    calculate_incremental_capture_risk,
    get_piece_value,
    calculate_piece_capture_risk
)


# ---------------------------------------------------------
# TEST UTILITIES
# ---------------------------------------------------------

TOTAL_TESTS = 0
PASSED_TESTS = 0
FAILED_TESTS = 0
KNOWN_LIMITATIONS = 0


def run_test(name, test_function):

    global TOTAL_TESTS
    global PASSED_TESTS
    global FAILED_TESTS
    global KNOWN_LIMITATIONS

    TOTAL_TESTS += 1

    print(f"\nTEST: {name}")
    print("-" * 65)

    try:

        result = test_function()

        if result == "KNOWN_LIMITATION":
            KNOWN_LIMITATIONS += 1
            print("RESULT: KNOWN LIMITATION")

        else:
            PASSED_TESTS += 1
            print("RESULT: PASS")

    except Exception as error:

        FAILED_TESTS += 1
        print("RESULT: FAIL")
        print(f"ERROR: {error}")


def assert_range(value, minimum, maximum, description):

    print(f"{description}: {value:.2f}")
    print(f"Expected range: {minimum:.2f} - {maximum:.2f}")

    if not minimum <= value <= maximum:
        raise AssertionError(
            f"Expected {minimum:.2f} to {maximum:.2f}, "
            f"received {value:.2f}"
        )


def assert_legal_move(board, move):

    if move not in board.legal_moves:
        raise AssertionError(
            f"Test move {move.uci()} is not legal."
        )


# ---------------------------------------------------------
# TEST 1
# PRE-EXISTING VULNERABILITY
# ---------------------------------------------------------

def test_preexisting_vulnerability():

    """
    The queen is already vulnerable before the candidate move.

    Moving the unrelated rook should not increase that risk.
    """

    fen = "4k3/8/8/8/8/8/4p3/R2QK3 w - - 0 1"

    board = chess.Board(fen)

    move = chess.Move.from_uci("a1a2")

    assert_legal_move(board, move)

    risk = calculate_incremental_capture_risk(
        board,
        move
    )

    assert_range(
        risk,
        0.0,
        0.1,
        "Incremental risk"
    )


# ---------------------------------------------------------
# TEST 2
# NEWLY EXPOSED PIECE
# ---------------------------------------------------------

def test_newly_exposed_piece():

    """
    The rook initially protects the queen on d1.

    Moving the rook away from the d-file removes that protection.

    The black pawn can then capture the queen without being
    recaptured by the rook.

    The risk should increase by approximately one pawn value.
    """

    fen = "4k3/8/8/8/8/8/3Rp3/3Q3K w - - 0 1"

    board = chess.Board(fen)

    move = chess.Move.from_uci("d2c2")

    assert_legal_move(board, move)

    risk = calculate_incremental_capture_risk(
        board,
        move
    )

    assert_range(
        risk,
        0.9,
        1.1,
        "Newly introduced risk"
    )


# ---------------------------------------------------------
# TEST 3
# FAVOURABLE EXCHANGE
# ---------------------------------------------------------

def test_favourable_exchange():

    """
    White rook captures a black queen on a4.

    Black pawn b5 can capture the rook on a4.

    White knight b6 can then recapture the pawn on a4.

    The estimated immediate material gain available to Black
    is therefore:

        Captured rook value - original pawn value
        5 - 1 = 4

    White has captured a queen worth 9.

    Expected net material advantage for White:

        9 - 4 = 5
    """

    fen = "7k/8/1N6/1p6/q7/8/8/R6K w - - 0 1"

    board = chess.Board(fen)

    move = chess.Move.from_uci("a1a4")

    assert_legal_move(board, move)

    captured_piece = board.piece_at(move.to_square)

    if captured_piece is None:
        raise AssertionError("Expected a captured queen.")

    captured_value = get_piece_value(captured_piece)

    assert_range(
        captured_value,
        8.9,
        9.1,
        "Value captured by candidate move"
    )

    after_board = board.copy(stack=False)
    after_board.push(move)

    rook_square = chess.A4

    rook = after_board.piece_at(rook_square)

    if rook is None or rook.piece_type != chess.ROOK:
        raise AssertionError("White rook was not placed on a4.")

    black_pawn_move = chess.Move.from_uci("b5a4")

    if black_pawn_move not in after_board.legal_moves:
        raise AssertionError(
            "Black pawn cannot legally capture the rook."
        )

    after_capture = after_board.copy(stack=False)
    after_capture.push(black_pawn_move)

    knight_recapture = chess.Move.from_uci("b6a4")

    if knight_recapture not in after_capture.legal_moves:
        raise AssertionError(
            "White knight cannot legally recapture the pawn."
        )

    risk = calculate_piece_capture_risk(
        after_board,
        rook_square,
        chess.BLACK
    )

    assert_range(
        risk,
        3.9,
        4.1,
        "Opponent's estimated net material gain"
    )

    net_advantage = captured_value - risk

    assert_range(
        net_advantage,
        4.9,
        5.1,
        "Estimated net material advantage for White"
    )


# ---------------------------------------------------------
# TEST 4
# PROTECTED PIECE
# ---------------------------------------------------------

def test_protected_piece():

    """
    A white pawn is attacked by a black rook.

    The white queen can recapture the rook.

    The opponent should not receive a positive net material
    gain from this capture sequence.
    """

    fen = "3r3k/8/8/8/3P4/4Q3/8/7K w - - 0 1"

    board = chess.Board(fen)

    move = chess.Move.from_uci("h1h2")

    assert_legal_move(board, move)

    risk = calculate_incremental_capture_risk(
        board,
        move
    )

    assert_range(
        risk,
        0.0,
        0.1,
        "Incremental risk"
    )


# ---------------------------------------------------------
# TEST 5
# PAWN PROMOTION DURING CAPTURE
# ---------------------------------------------------------

def test_pawn_promotion_capture():

    """
    Black pawn on e2 captures the white queen on d1
    and promotes.

    Before Rc2:
        The rook on d2 can recapture the promoted piece.
        The original attacking pawn is worth 1.
        Estimated risk = 9 - 1 = 8.

    After Rc2:
        The rook no longer protects d1.
        The promoted piece cannot be immediately recaptured.
        Estimated risk = 9.

    Expected incremental risk = 1.
    """

    fen = "4k3/8/8/8/8/8/3Rp3/3Q3K w - - 0 1"

    board = chess.Board(fen)

    candidate_move = chess.Move.from_uci("d2c2")

    assert_legal_move(board, candidate_move)

    queen_before = calculate_piece_capture_risk(
        board,
        chess.D1,
        chess.BLACK
    )

    assert_range(
        queen_before,
        7.9,
        8.1,
        "Queen risk before rook move"
    )

    after_board = board.copy(stack=False)
    after_board.push(candidate_move)

    queen_after = calculate_piece_capture_risk(
        after_board,
        chess.D1,
        chess.BLACK
    )

    assert_range(
        queen_after,
        8.9,
        9.1,
        "Queen risk after rook move"
    )

    incremental_risk = calculate_incremental_capture_risk(
        board,
        candidate_move
    )

    assert_range(
        incremental_risk,
        0.9,
        1.1,
        "Incremental promotion-related risk"
    )


# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------

def main():

    print("=" * 65)
    print("DARE2MATE - INCREMENTAL TACTICAL SAFETY TESTS")
    print("=" * 65)

    run_test(
        "Pre-existing vulnerability",
        test_preexisting_vulnerability
    )

    run_test(
        "Newly exposed piece",
        test_newly_exposed_piece
    )

    run_test(
        "Favourable exchange",
        test_favourable_exchange
    )

    run_test(
        "Protected piece",
        test_protected_piece
    )

    run_test(
        "Pawn promotion during capture",
        test_pawn_promotion_capture
    )

    print("\n" + "=" * 65)
    print("TEST SUMMARY")
    print("=" * 65)

    print(f"Total tests: {TOTAL_TESTS}")
    print(f"Passed: {PASSED_TESTS}")
    print(f"Failed: {FAILED_TESTS}")
    print(f"Known limitations: {KNOWN_LIMITATIONS}")

    print("=" * 65)

    if FAILED_TESTS:

        print("SOME TESTS FAILED - REVIEW REQUIRED")

    elif KNOWN_LIMITATIONS:

        print(
            "TESTS PASSED WITH KNOWN LIMITATIONS"
        )

    else:

        print("ALL TESTS PASSED")

    print("=" * 65)


if __name__ == "__main__":
    main()
