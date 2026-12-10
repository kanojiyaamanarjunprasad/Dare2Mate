
import pandas as pd
import numpy as np
import chess

from pathlib import Path

# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

PROCESSED_DIR = (
    PROJECT_ROOT
    / "ai"
    / "dataset"
    / "processed"
)

FEATURES_DIR = (
    PROJECT_ROOT
    / "ai"
    / "dataset"
    / "features"
)

# --------------------------------------------------
# 2. DATASET CONFIGURATION
# --------------------------------------------------

DATASETS = {
    "train": PROCESSED_DIR / "train.csv",
    "validation": PROCESSED_DIR / "validation.csv",
    "test": PROCESSED_DIR / "test.csv",
}

REQUIRED_COLUMNS = [
    "game_number",
    "fen",
    "target_move_uci",
    "player_color",
]

# 12 piece planes + 1 turn plane
# + 4 castling planes + 1 en passant plane.
NUMBER_OF_PLANES = 18

BOARD_SIZE = 8

# Promotion encoding:
# 0 = No promotion
# 1 = Queen
# 2 = Rook
# 3 = Bishop
# 4 = Knight

PROMOTION_MAP = {
    None: 0,
    chess.QUEEN: 1,
    chess.ROOK: 2,
    chess.BISHOP: 3,
    chess.KNIGHT: 4,
}

# --------------------------------------------------
# 3. FEATURE NAMES
# --------------------------------------------------

FEATURE_NAMES = [
    "white_pawns",
    "white_knights",
    "white_bishops",
    "white_rooks",
    "white_queens",
    "white_kings",

    "black_pawns",
    "black_knights",
    "black_bishops",
    "black_rooks",
    "black_queens",
    "black_kings",

    "white_to_move",

    "white_kingside_castling",
    "white_queenside_castling",
    "black_kingside_castling",
    "black_queenside_castling",

    "en_passant_square",
]

# --------------------------------------------------
# 4. ENCODE CHESSBOARD POSITION
# --------------------------------------------------

def encode_board(board):
    """
    Convert a chessboard into numerical features.

    Output shape:
        (18, 8, 8)

    Data type:
        uint8
    """

    features = np.zeros(
        (NUMBER_OF_PLANES, BOARD_SIZE, BOARD_SIZE),
        dtype=np.uint8
    )

    # --------------------------------------------------
    # Piece positions: planes 0 to 11
    # --------------------------------------------------

    for square, piece in board.piece_map().items():

        piece_index = piece.piece_type - 1

        if piece.color == chess.WHITE:
            plane_index = piece_index
        else:
            plane_index = piece_index + 6

        rank = chess.square_rank(square)
        file = chess.square_file(square)

        features[plane_index, rank, file] = 1

    # --------------------------------------------------
    # Side to move: plane 12
    # --------------------------------------------------

    if board.turn == chess.WHITE:
        features[12, :, :] = 1

    # --------------------------------------------------
    # Castling rights: planes 13 to 16
    # --------------------------------------------------

    if board.has_kingside_castling_rights(chess.WHITE):
        features[13, :, :] = 1

    if board.has_queenside_castling_rights(chess.WHITE):
        features[14, :, :] = 1

    if board.has_kingside_castling_rights(chess.BLACK):
        features[15, :, :] = 1

    if board.has_queenside_castling_rights(chess.BLACK):
        features[16, :, :] = 1

    # --------------------------------------------------
    # En passant square: plane 17
    # --------------------------------------------------

    if board.ep_square is not None:

        rank = chess.square_rank(board.ep_square)
        file = chess.square_file(board.ep_square)

        features[17, rank, file] = 1

    return features


# --------------------------------------------------
# 5. ENCODE TARGET MOVE
# --------------------------------------------------

def encode_move(move):
    """
    Convert a chess move into a numerical class.

    Formula:
        ((from_square * 64) + to_square) * 5
        + promotion_index

    Total possible classes:
        64 * 64 * 5 = 20,480
    """

    promotion_index = PROMOTION_MAP.get(
        move.promotion
    )

    if promotion_index is None:
        raise ValueError(
            f"Unsupported promotion piece: {move.promotion}"
        )

    move_class = (
        (move.from_square * 64 + move.to_square) * 5
        + promotion_index
    )

    return move_class


# --------------------------------------------------
# 6. PROCESS ONE DATASET
# --------------------------------------------------

def process_dataset(dataset_name, input_path):

    print("\n" + "=" * 60)
    print(f"PROCESSING: {dataset_name.upper()} DATASET")
    print("=" * 60)

    if not input_path.exists():
        raise FileNotFoundError(
            f"Dataset not found: {input_path}"
        )

    df = pd.read_csv(input_path)

    print(f"Loaded samples: {len(df):,}")

    # Check required columns.
    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing columns: {missing_columns}"
        )

    if df.empty:
        raise ValueError(
            f"{dataset_name} dataset is empty."
        )

    if df[REQUIRED_COLUMNS].isnull().any().any():
        raise ValueError(
            f"{dataset_name} dataset contains missing values."
        )

    # --------------------------------------------------
    # Allocate feature and target arrays
    # --------------------------------------------------

    sample_count = len(df)

    X = np.zeros(
        (
            sample_count,
            NUMBER_OF_PLANES,
            BOARD_SIZE,
            BOARD_SIZE
        ),
        dtype=np.uint8
    )

    y = np.zeros(
        sample_count,
        dtype=np.int32
    )

    game_numbers = df["game_number"].to_numpy()

    # --------------------------------------------------
    # Convert each row
    # --------------------------------------------------

    for index, row in enumerate(
        df[
            [
                "game_number",
                "fen",
                "target_move_uci",
                "player_color"
            ]
        ].itertuples(index=False, name=None)
    ):

        game_number, fen, uci, player_color = row

        # Reconstruct chessboard.
        try:
            board = chess.Board(str(fen))

        except (ValueError, TypeError) as error:
            raise ValueError(
                f"Invalid FEN in {dataset_name}, "
                f"row {index}, game {game_number}: {error}"
            )

        if not board.is_valid():
            raise ValueError(
                f"Invalid chess position in {dataset_name}, "
                f"row {index}, game {game_number}."
            )

        # Check player's color.
        player_color = str(player_color).strip().lower()

        if player_color not in ["white", "black"]:
            raise ValueError(
                f"Invalid player color in row {index}."
            )

        expected_turn = (
            chess.WHITE
            if player_color == "white"
            else chess.BLACK
        )

        if board.turn != expected_turn:
            raise ValueError(
                f"Wrong player turn in row {index}, "
                f"game {game_number}."
            )

        # Convert UCI to chess move.
        try:
            move = chess.Move.from_uci(str(uci).strip())

        except (ValueError, TypeError) as error:
            raise ValueError(
                f"Invalid UCI move in row {index}: {error}"
            )

        # Ensure target move is legal.
        if move not in board.legal_moves:
            raise ValueError(
                f"Illegal target move in row {index}, "
                f"game {game_number}: {uci}"
            )

        # Encode board and target move.
        X[index] = encode_board(board)
        y[index] = encode_move(move)

    # --------------------------------------------------
    # Verify generated arrays
    # --------------------------------------------------

    expected_shape = (
        sample_count,
        NUMBER_OF_PLANES,
        BOARD_SIZE,
        BOARD_SIZE
    )

    if X.shape != expected_shape:
        raise ValueError(
            f"Unexpected feature shape: {X.shape}"
        )

    if len(y) != sample_count:
        raise ValueError(
            "Feature and target sample counts do not match."
        )

    if np.any(y < 0) or np.any(y >= 20480):
        raise ValueError(
            "Target move encoding is outside the valid range."
        )

    # --------------------------------------------------
    # Save compressed feature dataset
    # --------------------------------------------------

    FEATURES_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = (
        FEATURES_DIR
        / f"{dataset_name}_features.npz"
    )

    np.savez_compressed(
        output_path,
        X=X,
        y=y,
        game_number=game_numbers,
        feature_names=np.array(FEATURE_NAMES)
    )

    # --------------------------------------------------
    # Display information
    # --------------------------------------------------

    print("\nFeature conversion completed.")

    print(f"Input shape: {X.shape}")
    print(f"Target shape: {y.shape}")

    print(f"Feature data type: {X.dtype}")
    print(f"Target data type: {y.dtype}")

    print(f"Number of chessboard planes: {NUMBER_OF_PLANES}")
    print(f"Number of move classes: {20480:,}")

    print(f"\nSaved file: {output_path}")

    return sample_count


# --------------------------------------------------
# 7. MAIN EXECUTION
# --------------------------------------------------

def main():

    print("=" * 60)
    print("DARE2MATE - CHESS FEATURE ENGINEERING")
    print("=" * 60)

    total_samples = 0

    for dataset_name, input_path in DATASETS.items():

        processed_samples = process_dataset(
            dataset_name,
            input_path
        )

        total_samples += processed_samples

    # --------------------------------------------------
    # Final summary
    # --------------------------------------------------

    print("\n" + "=" * 60)
    print("FEATURE ENGINEERING COMPLETED")
    print("=" * 60)

    print(f"\nTotal processed samples: {total_samples:,}")

    print("\nGenerated files:")

    print(
        FEATURES_DIR / "train_features.npz"
    )

    print(
        FEATURES_DIR / "validation_features.npz"
    )

    print(
        FEATURES_DIR / "test_features.npz"
    )

    print("\nAll three datasets were converted successfully.")

    print("Original CSV datasets remain unchanged.")


# --------------------------------------------------
# 8. PROGRAM ENTRY POINT
# --------------------------------------------------

if __name__ == "__main__":
    main()
