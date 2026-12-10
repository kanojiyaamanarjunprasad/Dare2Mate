
import chess
import chess.pgn
import numpy as np
import pandas as pd

from collections import deque
from pathlib import Path


# ==========================================================
# 1. PROJECT CONFIGURATION
# ==========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_ROOT / "ai" / "dataset" / "raw"

PROCESSED_DIR = PROJECT_ROOT / "ai" / "dataset" / "processed"

FEATURES_DIR = PROJECT_ROOT / "ai" / "dataset" / "features"

USERNAME = "AK_314285714"

HISTORY_LENGTH = 8

HISTORY_FEATURES = 7

BOARD_SIZE = 8

DATASET_NAMES = [
    "train",
    "validation"
]


# ==========================================================
# 2. FEATURE ENCODING
# ==========================================================

# Piece encoding:
# 0 = padding / no piece
# 1-6 = White pawn, knight, bishop, rook, queen, king
# 7-12 = Black pawn, knight, bishop, rook, queen, king

PIECE_OFFSET = 6

# Promotion encoding:
# 0 = no promotion
# 1 = queen
# 2 = rook
# 3 = bishop
# 4 = knight
# 5 = reserved

PROMOTION_MAPPING = {

    chess.QUEEN: 1,

    chess.ROOK: 2,

    chess.BISHOP: 3,

    chess.KNIGHT: 4

}

# Move flags:
# Bit 0 = capture
# Bit 1 = en passant
# Bit 2 = castling
# Bit 3 = gives check

CAPTURE_FLAG = 1

EN_PASSANT_FLAG = 2

CASTLING_FLAG = 4

CHECK_FLAG = 8

# Padding:
# From square = 64
# To square = 64
# Moving piece = 0
# Captured piece = 0
# Promotion = 0
# Player color = 2
# Move flags = 0


# ==========================================================
# 3. FIND ORIGINAL PGN
# ==========================================================

def find_pgn_file():

    pgn_files = list(
        RAW_DIR.glob(
            "lichess_AK_314285714_*.pgn"
        )
    )

    if len(pgn_files) != 1:

        raise FileNotFoundError(
            "Expected exactly one original PGN file. "
            f"Found: {len(pgn_files)}"
        )

    return pgn_files[0]


# ==========================================================
# 4. ENCODE CHESS PIECES
# ==========================================================

def encode_piece(piece):

    if piece is None:

        return 0

    piece_value = piece.piece_type

    if piece.color == chess.BLACK:

        piece_value += PIECE_OFFSET

    return piece_value


# ==========================================================
# 5. ENCODE ONE HISTORICAL MOVE
# ==========================================================

def encode_one_move(board, move):

    if move not in board.legal_moves:

        raise ValueError(
            f"Illegal move encountered: {move.uci()}"
        )

    # Moving piece before the move.
    moving_piece = board.piece_at(
        move.from_square
    )

    if moving_piece is None:

        raise ValueError(
            f"No moving piece at {move.from_square}"
        )

    moving_piece_id = encode_piece(
        moving_piece
    )

    # Captured piece.
    captured_piece = board.piece_at(
        move.to_square
    )

    # En passant captures a pawn from another square.
    is_en_passant = board.is_en_passant(move)

    if is_en_passant:

        captured_piece = board.piece_at(

            move.to_square
            - 8 if board.turn == chess.WHITE
            else move.to_square + 8

        )

    captured_piece_id = encode_piece(
        captured_piece
    )

    # Promotion.
    promotion_id = PROMOTION_MAPPING.get(
        move.promotion,
        0
    )

    # Player color.
    player_color = (
        0 if board.turn == chess.WHITE else 1
    )

    # Move flags.
    move_flags = 0

    if board.is_capture(move):

        move_flags |= CAPTURE_FLAG

    if is_en_passant:

        move_flags |= EN_PASSANT_FLAG

    if board.is_castling(move):

        move_flags |= CASTLING_FLAG

    # Check detection must happen after the move.
    board.push(move)

    if board.is_check():

        move_flags |= CHECK_FLAG

    # Restore the board.
    board.pop()

    return [

        int(move.from_square),

        int(move.to_square),

        int(moving_piece_id),

        int(captured_piece_id),

        int(promotion_id),

        int(player_color),

        int(move_flags)

    ]


# ==========================================================
# 6. ENCODE PREVIOUS EIGHT HALF-MOVES
# ==========================================================

def encode_history(previous_moves):

    history = np.zeros(

        (
            HISTORY_LENGTH,
            HISTORY_FEATURES
        ),

        dtype=np.int64

    )

    # Padding values.
    history[:, 0] = 64

    history[:, 1] = 64

    history[:, 5] = 2

    # Keep the latest eight moves.
    previous_moves = list(
        previous_moves
    )[-HISTORY_LENGTH:]

    # Left padding.
    starting_index = (
        HISTORY_LENGTH - len(previous_moves)
    )

    for index, move_features in enumerate(
        previous_moves
    ):

        history[
            starting_index + index
        ] = move_features

    return history


# ==========================================================
# 7. RECONSTRUCT HISTORIES FROM PGN
# ==========================================================

def reconstruct_histories(pgn_path):

    print("\n" + "=" * 65)

    print(
        "RECONSTRUCTING EIGHT HALF-MOVE HISTORIES"
    )

    print("=" * 65)

    histories = {}

    total_games = 0

    eligible_games = 0

    total_user_positions = 0

    with pgn_path.open(

        "r",

        encoding="utf-8-sig"

    ) as pgn_file:

        while True:

            game = chess.pgn.read_game(
                pgn_file
            )

            if game is None:

                break

            total_games += 1

            white = game.headers.get(
                "White",
                ""
            )

            black = game.headers.get(
                "Black",
                ""
            )

            if white.lower() == USERNAME.lower():

                user_color = chess.WHITE

            elif black.lower() == USERNAME.lower():

                user_color = chess.BLACK

            else:

                continue

            # Match the existing extraction rules.
            if game.headers.get("SetUp") == "1":

                continue

            if not any(game.mainline_moves()):

                continue

            eligible_games += 1

            board = game.board()

            # Stores encoded moves chronologically.
            previous_moves = deque(
                maxlen=HISTORY_LENGTH
            )

            for move_number, move in enumerate(

                game.mainline_moves(),

                start=1

            ):

                if move not in board.legal_moves:

                    raise ValueError(
                        f"Illegal PGN move in game "
                        f"{total_games}: {move.uci()}"
                    )

                # Save history before the target move.
                if board.turn == user_color:

                    key = (
                        total_games,
                        move_number
                    )

                    if key in histories:

                        raise ValueError(
                            f"Duplicate history key: {key}"
                        )

                    histories[key] = encode_history(
                        previous_moves
                    )

                    total_user_positions += 1

                # Encode this move before applying it.
                move_features = encode_one_move(
                    board,
                    move
                )

                # Add both players' moves as context.
                previous_moves.append(
                    move_features
                )

                # Apply move to reconstruct next position.
                board.push(move)

    print(
        f"Total PGN games: {total_games:,}"
    )

    print(
        f"Eligible games: {eligible_games:,}"
    )

    print(
        f"Reconstructed user positions: "
        f"{total_user_positions:,}"
    )

    print(
        f"Stored histories: {len(histories):,}"
    )

    return histories


# ==========================================================
# 8. VALIDATE HISTORY ENCODING
# ==========================================================

def validate_history_array(X):

    if X.ndim != 3:

        raise ValueError(
            f"Expected 3D history array, got {X.shape}"
        )

    if X.shape[1:] != (
        HISTORY_LENGTH,
        HISTORY_FEATURES
    ):

        raise ValueError(
            f"Unexpected history shape: {X.shape}"
        )

    limits = [

        (0, 64),

        (0, 64),

        (0, 12),

        (0, 12),

        (0, 5),

        (0, 2),

        (0, 15)

    ]

    for feature_index, (minimum, maximum) in enumerate(
        limits
    ):

        values = X[:, :, feature_index]

        if np.any(values < minimum):

            raise ValueError(
                f"Invalid minimum in feature "
                f"{feature_index}"
            )

        if np.any(values > maximum):

            raise ValueError(
                f"Invalid maximum in feature "
                f"{feature_index}"
            )

    # Padding positions must use consistent values.
    padding_mask = (
        (X[:, :, 0] == 64)
        & (X[:, :, 1] == 64)
    )

    if np.any(
        X[:, :, 2][padding_mask] != 0
    ):

        raise ValueError(
            "Invalid moving-piece padding."
        )

    if np.any(
        X[:, :, 3][padding_mask] != 0
    ):

        raise ValueError(
            "Invalid captured-piece padding."
        )

    if np.any(
        X[:, :, 4][padding_mask] != 0
    ):

        raise ValueError(
            "Invalid promotion padding."
        )

    if np.any(
        X[:, :, 5][padding_mask] != 2
    ):

        raise ValueError(
            "Invalid player-color padding."
        )

    if np.any(
        X[:, :, 6][padding_mask] != 0
    ):

        raise ValueError(
            "Invalid move-flags padding."
        )

    return True


# ==========================================================
# 9. PROCESS TRAIN OR VALIDATION DATASET
# ==========================================================

def process_dataset(
    dataset_name,
    histories
):

    print("\n" + "=" * 65)

    print(
        f"PROCESSING {dataset_name.upper()} DATA"
    )

    print("=" * 65)

    csv_path = (
        PROCESSED_DIR
        / f"{dataset_name}.csv"
    )

    base_feature_path = (
        FEATURES_DIR
        / f"{dataset_name}_features.npz"
    )

    if not csv_path.exists():

        raise FileNotFoundError(
            f"CSV file not found: {csv_path}"
        )

    if not base_feature_path.exists():

        raise FileNotFoundError(
            f"Base feature file not found: "
            f"{base_feature_path}"
        )

    df = pd.read_csv(csv_path)

    required_columns = {

        "game_number",

        "move_number",

        "player_color",

        "fen",

        "target_move_uci"

    }

    missing_columns = (
        required_columns.difference(df.columns)
    )

    if missing_columns:

        raise ValueError(
            f"Missing CSV columns: "
            f"{sorted(missing_columns)}"
        )

    with np.load(

        base_feature_path,

        allow_pickle=False

    ) as data:

        required_keys = {

            "X",

            "y",

            "game_number"

        }

        missing_keys = (
            required_keys.difference(data.files)
        )

        if missing_keys:

            raise KeyError(
                f"Missing NPZ keys: "
                f"{sorted(missing_keys)}"
            )

        X_board = data["X"]

        game_numbers = data["game_number"].copy()

    if len(df) != len(X_board):

        raise ValueError(
            f"{dataset_name}: CSV and base "
            "feature sample counts differ."
        )

    if not np.array_equal(

        df["game_number"].to_numpy(),

        game_numbers

    ):

        raise ValueError(
            f"{dataset_name}: Game number alignment failed."
        )

    X_history = np.zeros(

        (
            len(df),
            HISTORY_LENGTH,
            HISTORY_FEATURES
        ),

        dtype=np.int64

    )

    for index, row in enumerate(

        df[
            ["game_number", "move_number"]
        ].itertuples(

            index=False,

            name=None

        )

    ):

        game_number, move_number = row

        key = (
            int(game_number),
            int(move_number)
        )

        if key not in histories:

            raise ValueError(
                f"Missing history for "
                f"{dataset_name} row {index}: {key}"
            )

        X_history[index] = histories[key]

    validate_history_array(
        X_history
    )

    # ------------------------------------------------------
    # Save separate GRU history features.
    # ------------------------------------------------------

    output_path = (

        FEATURES_DIR

        / f"{dataset_name}_gru_history.npz"

    )

    np.savez_compressed(

        output_path,

        X_history=X_history,

        game_number=game_numbers,

        move_number=df[
            "move_number"
        ].to_numpy(dtype=np.int64)

    )

    print(
        f"Samples: {len(X_history):,}"
    )

    print(
        f"History shape: {X_history.shape}"
    )

    print(
        f"Data type: {X_history.dtype}"
    )

    print(
        f"Saved: {output_path}"
    )

    return len(X_history)


# ==========================================================
# 10. MAIN
# ==========================================================

def main():

    print("\n" + "=" * 65)

    print(
        "DARE2MATE CNN-GRU FEATURE PREPROCESSING"
    )

    print("=" * 65)

    FEATURES_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    pgn_path = find_pgn_file()

    print(
        f"\nPGN file: {pgn_path.name}"
    )

    # Reconstruct histories once.
    histories = reconstruct_histories(
        pgn_path
    )

    total_samples = 0

    # Only train and validation are processed.
    # Test data is deliberately excluded.
    for dataset_name in DATASET_NAMES:

        total_samples += process_dataset(

            dataset_name,

            histories

        )

    print("\n" + "=" * 65)

    print(
        "CNN-GRU HISTORY PREPROCESSING COMPLETED"
    )

    print("=" * 65)

    print(
        f"Total processed samples: "
        f"{total_samples:,}"
    )

    print("\nGenerated files:")

    for dataset_name in DATASET_NAMES:

        print(

            FEATURES_DIR
            / f"{dataset_name}_gru_history.npz"

        )

    print(
        "\nTest dataset was not processed."
    )

    print(
        "Original datasets and checkpoints "
        "were not modified."
    )

    print("=" * 65)


if __name__ == "__main__":

    main()
