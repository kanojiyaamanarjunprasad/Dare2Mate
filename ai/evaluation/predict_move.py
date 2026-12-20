
import sys
import json
from pathlib import Path

import chess
import numpy as np
import torch

# ---------------------------------------------------------
# PROJECT PATHS
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.models.chess_history_cnn import create_history_model


CHECKPOINT_PATH = (
    PROJECT_ROOT
    / "ai"
    / "training"
    / "checkpoints"
    / "best_model_history_finetune_exp1_recovery.pth"
)

MAPPING_PATH = (
    PROJECT_ROOT
    / "ai"
    / "training"
    / "move_class_mapping.json"
)

INPUT_CHANNELS = 26
BOARD_CHANNELS = 18
HISTORY_HALF_MOVES = 4
HISTORY_CHANNELS = 8
BOARD_SIZE = 8

DEFAULT_TOP_K = 5

# ---------------------------------------------------------
# TACTICAL SAFETY SETTINGS
# ---------------------------------------------------------

PIECE_VALUES = {
    chess.PAWN: 1.0,
    chess.KNIGHT: 3.0,
    chess.BISHOP: 3.0,
    chess.ROOK: 5.0,
    chess.QUEEN: 9.0,
    chess.KING: 0.0
}

TACTICAL_RISK_WEIGHT = 0.70
MINIMUM_SIGNIFICANT_RISK = 0.5

# ---------------------------------------------------------
# DEVICE
# ---------------------------------------------------------

DEVICE = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)


# ---------------------------------------------------------
# BOARD ENCODING
# ---------------------------------------------------------

def encode_board(board):

    features = np.zeros(
        (BOARD_CHANNELS, BOARD_SIZE, BOARD_SIZE),
        dtype=np.uint8
    )

    piece_to_channel = {
        chess.PAWN: 0,
        chess.KNIGHT: 1,
        chess.BISHOP: 2,
        chess.ROOK: 3,
        chess.QUEEN: 4,
        chess.KING: 5
    }

    for square, piece in board.piece_map().items():

        row = chess.square_rank(square)
        col = chess.square_file(square)

        channel = piece_to_channel[piece.piece_type]

        if piece.color == chess.BLACK:
            channel += 6

        features[channel, row, col] = 1

    if board.turn == chess.WHITE:
        features[12, :, :] = 1

    if board.has_kingside_castling_rights(chess.WHITE):
        features[13, :, :] = 1

    if board.has_queenside_castling_rights(chess.WHITE):
        features[14, :, :] = 1

    if board.has_kingside_castling_rights(chess.BLACK):
        features[15, :, :] = 1

    if board.has_queenside_castling_rights(chess.BLACK):
        features[16, :, :] = 1

    if board.ep_square is not None:

        row = chess.square_rank(board.ep_square)
        col = chess.square_file(board.ep_square)

        features[17, row, col] = 1

    return features


# ---------------------------------------------------------
# HISTORY ENCODING
# ---------------------------------------------------------

def encode_move_history(previous_moves):

    history_features = np.zeros(
        (HISTORY_CHANNELS, BOARD_SIZE, BOARD_SIZE),
        dtype=np.uint8
    )

    previous_moves = previous_moves[-HISTORY_HALF_MOVES:]

    starting_plane = (
        HISTORY_HALF_MOVES - len(previous_moves)
    ) * 2

    for index, move in enumerate(previous_moves):

        plane_index = starting_plane + index * 2

        from_row = chess.square_rank(move.from_square)
        from_col = chess.square_file(move.from_square)

        to_row = chess.square_rank(move.to_square)
        to_col = chess.square_file(move.to_square)

        history_features[plane_index, from_row, from_col] = 1
        history_features[plane_index + 1, to_row, to_col] = 1

    return history_features


# ---------------------------------------------------------
# COMBINE FEATURES
# ---------------------------------------------------------

def encode_position(board, previous_moves):

    board_features = encode_board(board)
    history_features = encode_move_history(previous_moves)

    combined_features = np.concatenate(
        [board_features, history_features],
        axis=0
    )

    if combined_features.shape != (INPUT_CHANNELS, 8, 8):
        raise ValueError(
            f"Incorrect feature shape: {combined_features.shape}"
        )

    return combined_features


# ---------------------------------------------------------
# MOVE ENCODING
# ---------------------------------------------------------

def encode_move(move):

    promotion_mapping = {
        None: 0,
        chess.QUEEN: 1,
        chess.ROOK: 2,
        chess.BISHOP: 3,
        chess.KNIGHT: 4
    }

    promotion_index = promotion_mapping.get(move.promotion)

    if promotion_index is None:
        raise ValueError(
            f"Unsupported promotion type: {move.promotion}"
        )

    return (
        (move.from_square * 64 + move.to_square) * 5
        + promotion_index
    )


# ---------------------------------------------------------
# TACTICAL SAFETY HELPERS
# ---------------------------------------------------------

def get_captured_piece(board, move):

    if not board.is_capture(move):
        return None

    if board.is_en_passant(move):

        captured_square = (
            move.to_square - 8
            if board.turn == chess.WHITE
            else move.to_square + 8
        )

        return board.piece_at(captured_square)

    return board.piece_at(move.to_square)


def get_captured_square(board, move):

    if board.is_en_passant(move):

        return (
            move.to_square - 8
            if board.turn == chess.WHITE
            else move.to_square + 8
        )

    return move.to_square


def get_piece_value(piece):

    if piece is None:
        return 0.0

    return PIECE_VALUES.get(piece.piece_type, 0.0)


def get_castling_rook_squares(board, move):
    """
    Return (rook_origin, rook_destination) for castling.
    """

    if not board.is_castling(move):
        return None

    rank = chess.square_rank(move.from_square)

    if chess.square_file(move.to_square) > chess.square_file(
        move.from_square
    ):
        return (
            chess.square(7, rank),
            chess.square(5, rank)
        )

    return (
        chess.square(0, rank),
        chess.square(3, rank)
    )


def calculate_piece_capture_risk(
    board,
    target_square,
    attacker_color
):
    """
    Estimate the immediate material gain available from
    legally capturing a particular piece.

    The attacking piece's value is recorded BEFORE its move.
    This is important for pawn promotions: a pawn remains
    valued as a pawn for this exchange calculation, even
    when it promotes during the capture.

    If the attacking piece can be legally recaptured,
    subtract its original value from the captured piece's
    value.

    This is a limited one-reply estimate, not full SEE.
    """

    target_piece = board.piece_at(target_square)

    if target_piece is None:
        return 0.0

    if target_piece.color == attacker_color:
        return 0.0

    attack_board = board.copy(stack=False)

    # Evaluate the position as if the opponent had the move.
    attack_board.turn = attacker_color

    # Do not give the hypothetical opponent an en-passant
    # opportunity belonging to the actual side to move.
    if attacker_color != board.turn:
        attack_board.ep_square = None

    maximum_gain = 0.0

    for opponent_move in list(attack_board.legal_moves):

        if not attack_board.is_capture(opponent_move):
            continue

        captured_square = get_captured_square(
            attack_board,
            opponent_move
        )

        if captured_square != target_square:
            continue

        captured_piece = get_captured_piece(
            attack_board,
            opponent_move
        )

        if captured_piece is None:
            continue

        captured_value = get_piece_value(captured_piece)

        # Record the attacking piece BEFORE its move.
        # A promoting pawn must be valued as a pawn.
        original_attacking_piece = attack_board.piece_at(
            opponent_move.from_square
        )

        original_attacking_piece_value = get_piece_value(
            original_attacking_piece
        )

        response_board = attack_board.copy(stack=False)
        response_board.push(opponent_move)

        # Check whether the capturing piece can be legally
        # recaptured on its destination square.
        can_be_recaptured = any(
            response_board.is_capture(reply)
            and reply.to_square == opponent_move.to_square
            for reply in response_board.legal_moves
        )

        if can_be_recaptured:

            estimated_gain = (
                captured_value
                - original_attacking_piece_value
            )

        else:

            estimated_gain = captured_value

        estimated_gain = max(0.0, estimated_gain)

        maximum_gain = max(
            maximum_gain,
            estimated_gain
        )

    return maximum_gain


def get_piece_risk_snapshot(board, piece_color):
    """
    Calculate immediate capture risk for every piece
    belonging to one color.

    The returned dictionary is indexed by board square.
    """

    opponent_color = not piece_color

    risk_snapshot = {}

    for square, piece in board.piece_map().items():

        if piece.color != piece_color:
            continue

        risk_snapshot[square] = (
            calculate_piece_capture_risk(
                board,
                square,
                opponent_color
            )
        )

    return risk_snapshot


def calculate_incremental_capture_risk(
    board,
    candidate_move
):
    """
    Measure the increase in immediate capture risk caused
    by a candidate move.

    Existing vulnerabilities are measured before the move.
    New vulnerabilities are measured after the move.

    Only positive increases are considered.

    The returned value is the largest newly introduced
    immediate material risk for any individual piece.

    This does not evaluate deeper tactics, positional
    compensation, mating attacks, or full exchange sequences.
    """

    if candidate_move not in board.legal_moves:
        raise ValueError("Candidate move is not legal.")

    moving_color = board.turn

    # 1. Measure existing risk before the candidate move.
    before_risks = get_piece_risk_snapshot(
        board,
        moving_color
    )

    # 2. Apply the candidate move.
    after_board = board.copy(stack=False)
    after_board.push(candidate_move)

    if after_board.is_game_over():
        return 0.0

    # 3. Measure risk after the candidate move.
    after_risks = get_piece_risk_snapshot(
        after_board,
        moving_color
    )

    # 4. Match pieces before and after the move.
    after_to_before_square = {
        square: square
        for square in after_risks
    }

    after_to_before_square[
        candidate_move.to_square
    ] = candidate_move.from_square

    # Castling also moves a rook.
    rook_squares = get_castling_rook_squares(
        board,
        candidate_move
    )

    if rook_squares is not None:

        rook_origin, rook_destination = rook_squares

        after_to_before_square[
            rook_destination
        ] = rook_origin

    # 5. Calculate only newly introduced risk.
    largest_incremental_risk = 0.0

    for after_square, after_risk in after_risks.items():

        before_square = after_to_before_square.get(
            after_square
        )

        if before_square is None:
            before_risk = 0.0
        else:
            before_risk = before_risks.get(
                before_square,
                0.0
            )

        incremental_risk = max(
            0.0,
            after_risk - before_risk
        )

        largest_incremental_risk = max(
            largest_incremental_risk,
            incremental_risk
        )

    return largest_incremental_risk


def calculate_immediate_capture_risk(board, candidate_move):
    """
    Compatibility wrapper for existing evaluation scripts.

    The returned value represents incremental immediate
    capture risk rather than all opponent captures after
    a candidate move.
    """

    return calculate_incremental_capture_risk(
        board,
        candidate_move
    )


def calculate_tactical_penalty(board, candidate_move):

    material_risk = calculate_incremental_capture_risk(
        board,
        candidate_move
    )

    if material_risk < MINIMUM_SIGNIFICANT_RISK:
        return 0.0, material_risk

    penalty = material_risk * TACTICAL_RISK_WEIGHT

    return penalty, material_risk


def calculate_moved_piece_absolute_risk(
    board,
    candidate_move
):
    """
    Calculate the absolute immediate capture risk of the
    piece moved by a candidate move, at its destination square.

    Unlike incremental risk, this does not subtract the
    piece's previous vulnerability.

    This diagnostic applies to the moved piece only. It does
    not represent the total risk of every piece on the board.
    """

    if candidate_move not in board.legal_moves:
        raise ValueError("Candidate move is not legal.")

    moving_color = board.turn

    after_board = board.copy(stack=False)
    after_board.push(candidate_move)

    if after_board.is_game_over():
        return 0.0

    return calculate_piece_capture_risk(
        after_board,
        candidate_move.to_square,
        not moving_color
    )


# ---------------------------------------------------------
# LOAD MOVE MAPPING
# ---------------------------------------------------------

def load_move_mapping():

    if not MAPPING_PATH.exists():
        raise FileNotFoundError(
            f"Move mapping file not found: {MAPPING_PATH}"
        )

    with open(MAPPING_PATH, "r", encoding="utf-8") as file:
        mapping_data = json.load(file)

    original_to_compact = mapping_data["original_to_compact"]
    compact_to_original = mapping_data["compact_to_original"]

    original_to_compact = {
        int(original_id): int(compact_id)
        for original_id, compact_id in original_to_compact.items()
    }

    if isinstance(compact_to_original, dict):

        compact_to_original = {
            int(compact_id): int(original_id)
            for compact_id, original_id in compact_to_original.items()
        }

    else:

        compact_to_original = [
            int(original_id)
            for original_id in compact_to_original
        ]

    for original_id, compact_id in original_to_compact.items():

        if isinstance(compact_to_original, dict):

            reverse_id = compact_to_original.get(compact_id)

        else:

            if compact_id >= len(compact_to_original):
                raise ValueError(
                    "Move mapping contains an invalid compact ID."
                )

            reverse_id = compact_to_original[compact_id]

        if reverse_id != original_id:
            raise ValueError(
                "Move mapping validation failed."
            )

    print(f"Loaded {len(original_to_compact)} move classes.")

    return original_to_compact, compact_to_original


# ---------------------------------------------------------
# LOAD TRAINED MODEL
# ---------------------------------------------------------

def load_trained_model(number_of_classes):

    if not CHECKPOINT_PATH.exists():
        raise FileNotFoundError(
            f"History model checkpoint not found: {CHECKPOINT_PATH}"
        )

    checkpoint = torch.load(
        CHECKPOINT_PATH,
        map_location=DEVICE
    )

    checkpoint_channels = checkpoint.get("input_channels")

    if checkpoint_channels != INPUT_CHANNELS:
        raise ValueError(
            f"Expected {INPUT_CHANNELS} input channels, "
            f"but checkpoint contains {checkpoint_channels}."
        )

    checkpoint_classes = checkpoint.get("number_of_move_classes")

    if checkpoint_classes != number_of_classes:
        raise ValueError(
            f"Move class mismatch. Mapping has {number_of_classes} "
            f"classes, checkpoint has {checkpoint_classes}."
        )

    model = create_history_model(
        device=DEVICE,
        num_move_classes=number_of_classes
    )

    model.load_state_dict(checkpoint["model_state_dict"])

    model.to(DEVICE)
    model.eval()

    print("\nHistory CNN loaded successfully.")
    print(f"Checkpoint: {CHECKPOINT_PATH.name}")
    print(f"Training epoch: {checkpoint.get('epoch', 'Unknown')}")
    print(
        "Best validation loss: "
        f"{checkpoint.get('best_validation_loss', 'Unknown')}"
    )
    print(f"Input channels: {INPUT_CHANNELS}")
    print(f"History half-moves: {HISTORY_HALF_MOVES}")
    print(f"Device: {DEVICE}")

    return model


# ---------------------------------------------------------
# PREDICT LEGAL MOVES WITH TACTICAL RANKING
# ---------------------------------------------------------

def predict_moves(
    board,
    previous_moves,
    model,
    original_to_compact,
    top_k=DEFAULT_TOP_K
):
    """
    Preserve the original prediction interface.

    Ranking:
        CNN log probability - incremental tactical penalty

    Returned score:
        Original CNN softmax probability.

    Additional diagnostic fields:
        style_score
        moved_piece_absolute_risk
        tactical_risk
        tactical_penalty
        adjusted_log_score
    """

    if board.is_game_over():
        print("\nThis position is already game over.")
        return []

    if top_k <= 0:
        return []

    features = encode_position(board, previous_moves)

    input_tensor = torch.tensor(
        features,
        dtype=torch.float32
    ).unsqueeze(0).to(DEVICE)

    with torch.no_grad():

        logits = model(input_tensor)

        probabilities = torch.softmax(logits, dim=1)[0]

        log_probabilities = torch.log_softmax(
            logits,
            dim=1
        )[0]

    legal_predictions = []

    for move in board.legal_moves:

        original_move_id = encode_move(move)

        compact_move_id = original_to_compact.get(
            original_move_id
        )

        if compact_move_id is None:
            continue

        if compact_move_id >= probabilities.shape[0]:
            continue

        style_probability = probabilities[
            compact_move_id
        ].item()

        style_log_probability = log_probabilities[
            compact_move_id
        ].item()

        tactical_penalty, tactical_risk = (
            calculate_tactical_penalty(
                board,
                move
            )
        )

        absolute_risk = calculate_moved_piece_absolute_risk(
            board,
            move
        )

        adjusted_log_score = (
            style_log_probability - tactical_penalty
        )

        legal_predictions.append({
            "move": move,
            "uci": move.uci(),
            "san": board.san(move),
            "score": style_probability,
            "style_score": style_probability,
            "moved_piece_absolute_risk": absolute_risk,
            "tactical_risk": tactical_risk,
            "tactical_penalty": tactical_penalty,
            "adjusted_log_score": adjusted_log_score
        })

    legal_predictions.sort(
        key=lambda item: item["adjusted_log_score"],
        reverse=True
    )

    return legal_predictions[:top_k]


# ---------------------------------------------------------
# PARSE UCI HISTORY
# ---------------------------------------------------------

def parse_uci_history(history_input):

    if not history_input.strip():
        return []

    tokens = history_input.strip().split()

    parsed_moves = []

    for token in tokens:

        try:
            move = chess.Move.from_uci(token)

        except ValueError as error:

            raise ValueError(
                f"Invalid UCI move: {token}"
            ) from error

        if move == chess.Move.null():
            raise ValueError(
                "Null moves are not supported in move history."
            )

        parsed_moves.append(move)

    return parsed_moves


# ---------------------------------------------------------
# BUILD BOARD FROM INPUT
# ---------------------------------------------------------

def get_board_and_history():

    print("\nPOSITION INPUT")
    print("-" * 55)

    fen_input = input(
        "Enter current FEN (press Enter for starting position): "
    ).strip()

    history_input = input(
        "\nEnter history in UCI format, separated by spaces.\n"
        "With a FEN: enter the previous up to 4 half-moves.\n"
        "Without a FEN: enter the full game move sequence from "
        "the starting position.\n"
        "Press Enter if history is unavailable:\n> "
    ).strip()

    supplied_moves = parse_uci_history(history_input)

    if fen_input:

        try:
            board = chess.Board(fen_input)

        except ValueError as error:

            raise ValueError("Invalid FEN provided.") from error

        if not board.is_valid():
            raise ValueError(
                "The supplied FEN represents an invalid chess position."
            )

        if len(supplied_moves) > HISTORY_HALF_MOVES:
            raise ValueError(
                "When using a FEN, provide no more than four "
                "previous half-moves."
            )

        previous_moves = supplied_moves

        if not previous_moves:
            print(
                "\nWARNING: No move history supplied. "
                "The eight history channels will be zero-padded."
            )

        return board, previous_moves

    if supplied_moves:

        board = chess.Board()

        for move in supplied_moves:

            if move not in board.legal_moves:
                raise ValueError(
                    f"Illegal move in supplied game history: "
                    f"{move.uci()}"
                )

            board.push(move)

        previous_moves = board.move_stack[-HISTORY_HALF_MOVES:]

        if board.is_valid():
            return board, previous_moves

        raise ValueError(
            "The reconstructed board position is invalid."
        )

    return chess.Board(), []


# ---------------------------------------------------------
# DISPLAY PREDICTIONS
# ---------------------------------------------------------

def display_predictions(board, predictions):

    print("\nCURRENT BOARD")
    print("-" * 55)
    print(board)

    print("\nTACTICALLY ADJUSTED LEGAL MOVE PREDICTIONS")
    print("-" * 95)

    if not predictions:
        print(
            "No legal moves were found in the trained move mapping."
        )
        return

    print(
        f"{'Rank':<6}"
        f"{'SAN':<10}"
        f"{'UCI':<10}"
        f"{'Score':<13}"
        f"{'Abs Risk':<12}"
        f"{'New Risk':<12}"
    )

    print("-" * 95)

    for index, prediction in enumerate(predictions, start=1):

        print(
            f"{index:<6}"
            f"{prediction['san']:<10}"
            f"{prediction['uci']:<10}"
            f"{prediction['score'] * 100:<13.4f}"
            f"{prediction['moved_piece_absolute_risk']:<12.2f}"
            f"{prediction['tactical_risk']:<12.2f}"
        )

    print("-" * 95)

    print(
        "\nScore: Original CNN softmax probability over all "
        "trained move classes."
    )

    print(
        "Abs Risk: Estimated immediate material gain available "
        "from capturing the moved piece at its destination."
    )

    print(
        "New Risk: Largest newly introduced immediate material "
        "risk across your pieces, in pawn units."
    )

    print(
        "Ranking: CNN preference adjusted using incremental "
        "tactical risk."
    )

    print(
        "\nNote: These are limited one-reply estimates. They do not "
        "evaluate full exchange sequences, deeper tactics, mating "
        "attacks, or positional compensation."
    )


# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------

def main():

    print("=" * 60)
    print("              DARE2MATE - HISTORY CNN")
    print("       INCREMENTAL TACTICAL SAFETY EXPERIMENT")
    print("=" * 60)

    print(f"\nUsing device: {DEVICE}")

    original_to_compact, compact_to_original = (
        load_move_mapping()
    )

    number_of_classes = len(compact_to_original)

    model = load_trained_model(number_of_classes)

    board, previous_moves = get_board_and_history()

    print("\nPOSITION INFORMATION")
    print("-" * 55)
    print(f"Side to move: {'White' if board.turn else 'Black'}")
    print(f"Legal moves: {board.legal_moves.count()}")
    print(f"History moves supplied: {len(previous_moves)}")

    top_k_input = input(
        f"\nHow many predictions do you want? "
        f"(default {DEFAULT_TOP_K}): "
    ).strip()

    if top_k_input:

        try:
            top_k = int(top_k_input)

            if top_k <= 0:
                raise ValueError

        except ValueError:
            print("Invalid number. Using default Top-5.")
            top_k = DEFAULT_TOP_K

    else:
        top_k = DEFAULT_TOP_K

    predictions = predict_moves(
        board=board,
        previous_moves=previous_moves,
        model=model,
        original_to_compact=original_to_compact,
        top_k=top_k
    )

    display_predictions(board, predictions)

    print("\nPrediction completed.")
    print("=" * 60)


if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        print("\nPrediction cancelled by user.")

    except Exception as error:
        print(f"\nERROR: {error}")
        raise
