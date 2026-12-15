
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


# Active model: History CNN Fine-tuning Experiment 1 Recovery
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
# DEVICE
# ---------------------------------------------------------

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")


# ---------------------------------------------------------
# BOARD ENCODING: ORIGINAL 18 CHANNELS
# ---------------------------------------------------------

def encode_board(board):
    """
    Encode a chess board into the original 18 feature planes.

    Channels:
        0-5   : White pieces P, N, B, R, Q, K
        6-11  : Black pieces P, N, B, R, Q, K
        12    : White-to-move indicator
        13-16 : Castling rights WK, WQ, BK, BQ
        17    : En-passant square
    """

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

    # Piece placement
    for square, piece in board.piece_map().items():

        row = chess.square_rank(square)
        col = chess.square_file(square)

        channel = piece_to_channel[piece.piece_type]

        if piece.color == chess.BLACK:
            channel += 6

        features[channel, row, col] = 1

    # Side to move
    if board.turn == chess.WHITE:
        features[12, :, :] = 1

    # Castling rights
    if board.has_kingside_castling_rights(chess.WHITE):
        features[13, :, :] = 1

    if board.has_queenside_castling_rights(chess.WHITE):
        features[14, :, :] = 1

    if board.has_kingside_castling_rights(chess.BLACK):
        features[15, :, :] = 1

    if board.has_queenside_castling_rights(chess.BLACK):
        features[16, :, :] = 1

    # En-passant square
    if board.ep_square is not None:

        row = chess.square_rank(board.ep_square)
        col = chess.square_file(board.ep_square)

        features[17, row, col] = 1

    return features


# ---------------------------------------------------------
# HISTORY ENCODING: 8 ADDITIONAL CHANNELS
# ---------------------------------------------------------

def encode_move_history(previous_moves):
    """
    Encode up to the previous four half-moves.

    Each half-move uses two planes:
        from-square plane
        to-square plane

    Moves must be supplied in chronological order.

    History channels:
        18 : Oldest move - from
        19 : Oldest move - to
        20 : Second move - from
        21 : Second move - to
        22 : Third move - from
        23 : Third move - to
        24 : Latest move - from
        25 : Latest move - to
    """

    history_features = np.zeros(
        (HISTORY_CHANNELS, BOARD_SIZE, BOARD_SIZE),
        dtype=np.uint8
    )

    # Keep only the latest four half-moves
    previous_moves = previous_moves[-HISTORY_HALF_MOVES:]

    # Left padding matches the training preprocessing
    starting_plane = (
        HISTORY_HALF_MOVES - len(previous_moves)
    ) * 2

    for index, move in enumerate(previous_moves):

        plane_index = starting_plane + (index * 2)

        from_row = chess.square_rank(move.from_square)
        from_col = chess.square_file(move.from_square)

        to_row = chess.square_rank(move.to_square)
        to_col = chess.square_file(move.to_square)

        history_features[plane_index, from_row, from_col] = 1
        history_features[plane_index + 1, to_row, to_col] = 1

    return history_features


# ---------------------------------------------------------
# COMBINE BOARD AND HISTORY FEATURES
# ---------------------------------------------------------

def encode_position(board, previous_moves):
    """
    Combine:
        Original 18 board channels
        8 history channels

    Final shape: (26, 8, 8)
    """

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
    """
    Convert a chess move into its original move ID.

    Promotion mapping:
        None   = 0
        Queen  = 1
        Rook   = 2
        Bishop = 3
        Knight = 4
    """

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

    original_move_id = (
        (move.from_square * 64 + move.to_square) * 5
        + promotion_index
    )

    return original_move_id


# ---------------------------------------------------------
# LOAD MOVE CLASS MAPPING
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

    # JSON object keys are strings. Convert them to integers.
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

    # Verify that both mappings are consistent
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

    print(
        f"Loaded {len(original_to_compact)} move classes."
    )

    return original_to_compact, compact_to_original


# ---------------------------------------------------------
# LOAD TRAINED HISTORY CNN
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
# PREDICT LEGAL MOVES
# ---------------------------------------------------------

def predict_moves(
    board,
    previous_moves,
    model,
    original_to_compact,
    top_k=DEFAULT_TOP_K
):
    """
    Predict the user's most likely moves.

    Only legal moves represented in the trained move mapping
    are considered.

    Scores are taken from the model's softmax probabilities.
    """

    if board.is_game_over():
        print("\nThis position is already game over.")
        return []

    features = encode_position(board, previous_moves)

    input_tensor = torch.tensor(
        features,
        dtype=torch.float32
    ).unsqueeze(0).to(DEVICE)

    with torch.no_grad():

        logits = model(input_tensor)

        probabilities = torch.softmax(logits, dim=1)[0]

    legal_predictions = []

    for move in board.legal_moves:

        original_move_id = encode_move(move)

        compact_move_id = original_to_compact.get(
            original_move_id
        )

        # Skip moves not represented in the training mapping
        if compact_move_id is None:
            continue

        if compact_move_id >= probabilities.shape[0]:
            continue

        score = probabilities[compact_move_id].item()

        legal_predictions.append({
            "move": move,
            "uci": move.uci(),
            "san": board.san(move),
            "score": score
        })

    legal_predictions.sort(
        key=lambda item: item["score"],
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

    # Case 1: User provides a FEN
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

    # Case 2: No FEN, but user provides full UCI game history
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

    # Case 3: Starting position, no history
    return chess.Board(), []


# ---------------------------------------------------------
# DISPLAY PREDICTIONS
# ---------------------------------------------------------

def display_predictions(board, predictions):

    print("\nCURRENT BOARD")
    print("-" * 55)
    print(board)

    print("\nLEGAL MOVE PREDICTIONS")
    print("-" * 55)

    if not predictions:
        print(
            "No legal moves were found in the trained move mapping."
        )
        return

    print(
        f"{'Rank':<8}"
        f"{'SAN':<12}"
        f"{'UCI':<12}"
        f"{'Model score':<15}"
    )

    print("-" * 55)

    for index, prediction in enumerate(predictions, start=1):

        print(
            f"{index:<8}"
            f"{prediction['san']:<12}"
            f"{prediction['uci']:<12}"
            f"{prediction['score'] * 100:.4f}%"
        )

    print("-" * 55)

    print(
        "\nNote: Model scores are softmax probabilities over "
        "all trained move classes. They are not probabilities "
        "renormalized only across legal moves."
    )


# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------

def main():

    print("=" * 60)
    print("              DARE2MATE - HISTORY CNN")
    print("=" * 60)

    print(f"\nUsing device: {DEVICE}")

    # Load move mapping
    original_to_compact, compact_to_original = (
        load_move_mapping()
    )

    number_of_classes = len(compact_to_original)

    # Load History CNN
    model = load_trained_model(number_of_classes)

    # Get current board and move history
    board, previous_moves = get_board_and_history()

    print("\nPOSITION INFORMATION")
    print("-" * 55)
    print(f"Side to move: {'White' if board.turn else 'Black'}")
    print(f"Legal moves: {board.legal_moves.count()}")
    print(f"History moves supplied: {len(previous_moves)}")

    # Ask how many predictions to display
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

    # Predict
    predictions = predict_moves(
        board=board,
        previous_moves=previous_moves,
        model=model,
        original_to_compact=original_to_compact,
        top_k=top_k
    )

    # Display results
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
