
import chess

PROJECT_FEN = "4k3/8/8/8/8/8/3Rp3/3Q3K w - - 0 1"
QUEEN_SQUARE = chess.D1

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}


def piece_value(piece):
    if piece is None:
        return 0
    return PIECE_VALUES[piece.piece_type]


def inspect_capture_sequence(board, attacker_color, target_square, title):
    print("\n" + "=" * 65)
    print(title)
    print("=" * 65)

    attack_board = board.copy(stack=False)
    attack_board.turn = attacker_color

    target_piece = attack_board.piece_at(target_square)

    if target_piece is None:
        print("Target square is empty.")
        return

    print(
        f"Target: {target_piece.symbol()} "
        f"on {chess.square_name(target_square)}"
    )

    captures = [
        move
        for move in attack_board.legal_moves
        if attack_board.is_capture(move)
        and move.to_square == target_square
    ]

    if not captures:
        print("No legal captures found.")
        return

    for index, capture in enumerate(captures, start=1):
        print(f"\nCapture option {index}:")
        print("Attacker move:", attack_board.san(capture))

        attacker_piece = attack_board.piece_at(capture.from_square)
        attacker_value = piece_value(attacker_piece)
        captured_value = piece_value(target_piece)

        response_board = attack_board.copy(stack=False)
        response_board.push(capture)

        landing_square = capture.to_square
        attacking_piece_after = response_board.piece_at(landing_square)

        print("Attacking piece:", attacker_piece)
        print("Attacking piece value:", attacker_value)
        print("Captured piece value:", captured_value)

        recaptures = [
            move
            for move in response_board.legal_moves
            if response_board.is_capture(move)
            and move.to_square == landing_square
        ]

        if recaptures:
            print("Legal immediate recaptures:")

            for recapture in recaptures:
                recapturing_piece = response_board.piece_at(
                    recapture.from_square
                )
                print(
                    " ",
                    response_board.san(recapture),
                    "| recapturing piece:",
                    recapturing_piece,
                )

            estimated_loss = max(
                0,
                captured_value - attacker_value
            )
            print("Estimated net material loss:", estimated_loss)
        else:
            print("No legal immediate recapture.")
            print("Estimated material loss:", captured_value)

        print("Position after opponent capture:")
        print(response_board)


def main():
    board = chess.Board(PROJECT_FEN)

    print("DARE2MATE - CAPTURE SEQUENCE DIAGNOSTIC")
    print("\nInitial position:")
    print(board)

    inspect_capture_sequence(
        board,
        chess.BLACK,
        QUEEN_SQUARE,
        "QUEEN RISK BEFORE ROOK MOVE",
    )

    candidate = chess.Move.from_uci("d2c2")

    if candidate not in board.legal_moves:
        print("\nCandidate move is not legal.")
        return

    after_board = board.copy(stack=False)
    after_board.push(candidate)

    print("\nCandidate move: Rc2")
    print("\nPosition after candidate:")
    print(after_board)

    inspect_capture_sequence(
        after_board,
        chess.BLACK,
        QUEEN_SQUARE,
        "QUEEN RISK AFTER ROOK MOVE",
    )


if __name__ == "__main__":
    main()
