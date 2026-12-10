
import chess
import chess.pgn
import numpy as np
import pandas as pd

from pathlib import Path


# ==========================================================
# 1. PROJECT CONFIGURATION
# ==========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_ROOT / "ai" / "dataset" / "raw"

PROCESSED_DIR = PROJECT_ROOT / "ai" / "dataset" / "processed"

FEATURES_DIR = PROJECT_ROOT / "ai" / "dataset" / "features"

USERNAME = "AK_314285714"

HISTORY_LENGTH = 4

BASE_CHANNELS = 18
HISTORY_CHANNELS = HISTORY_LENGTH * 2

TOTAL_CHANNELS = BASE_CHANNELS + HISTORY_CHANNELS

BOARD_SIZE = 8

DATASETS = {
    "train": PROCESSED_DIR / "train.csv",
    "validation": PROCESSED_DIR / "validation.csv",
    "test": PROCESSED_DIR / "test.csv",
}

BASE_FEATURE_FILES = {
    "train": FEATURES_DIR / "train_features.npz",
    "validation": FEATURES_DIR / "validation_features.npz",
    "test": FEATURES_DIR / "test_features.npz",
}


# ==========================================================
# 2. FEATURE NAMES
# ==========================================================

HISTORY_FEATURE_NAMES = []

for move_index in range(1, HISTORY_LENGTH + 1):

    HISTORY_FEATURE_NAMES.append(
        f"history_move_{move_index}_from"
    )

    HISTORY_FEATURE_NAMES.append(
        f"history_move_{move_index}_to"
    )


# ==========================================================
# 3. FIND ORIGINAL PGN
# ==========================================================

def find_pgn_file():

    pgn_files = list(
        RAW_DIR.glob("lichess_AK_314285714_*.pgn")
    )

    if len(pgn_files) != 1:

        raise FileNotFoundError(
            f"Expected exactly one PGN file, "
            f"found {len(pgn_files)}"
        )

    return pgn_files[0]


# ==========================================================
# 4. ENCODE PREVIOUS MOVE HISTORY
# ==========================================================

def encode_move_history(previous_moves):

    """
    Encode the previous four half-moves.

    Output shape:
        (8, 8, 8)

    Each previous move receives two planes:

        Plane 0: from-square of oldest move
        Plane 1: to-square of oldest move

        Plane 2: from-square of second move
        Plane 3: to-square of second move

        Plane 4: from-square of third move
        Plane 5: to-square of third move

        Plane 6: from-square of latest move
        Plane 7: to-square of latest move

    Missing history is zero-padded at the beginning.
    """

    history = np.zeros(
        (
            HISTORY_CHANNELS,
            BOARD_SIZE,
            BOARD_SIZE
        ),
        dtype=np.uint8
    )

    # Keep only the latest four half-moves.
    previous_moves = list(previous_moves)[-HISTORY_LENGTH:]

    # Left padding: older missing moves remain zero.
    starting_plane = (
        HISTORY_LENGTH - len(previous_moves)
    ) * 2

    for index, move in enumerate(previous_moves):

        plane_index = starting_plane + index * 2

        from_rank = chess.square_rank(
            move.from_square
        )

        from_file = chess.square_file(
            move.from_square
        )

        to_rank = chess.square_rank(
            move.to_square
        )

        to_file = chess.square_file(
            move.to_square
        )

        history[
            plane_index,
            from_rank,
            from_file
        ] = 1

        history[
            plane_index + 1,
            to_rank,
            to_file
        ] = 1

    return history


# ==========================================================
# 5. RECONSTRUCT HISTORY FROM ORIGINAL PGN
# ==========================================================

def reconstruct_all_histories(pgn_path):

    print("\n" + "=" * 60)
    print("RECONSTRUCTING CHESS MOVE HISTORIES")
    print("=" * 60)

    histories = {}

    total_games = 0
    eligible_games = 0
    total_user_positions = 0

    with pgn_path.open(
        "r",
        encoding="utf-8-sig"
    ) as pgn_file:

        while True:

            game = chess.pgn.read_game(pgn_file)

            if game is None:
                break

            total_games += 1

            white = game.headers.get("White", "")
            black = game.headers.get("Black", "")

            if white.lower() == USERNAME.lower():

                user_color = chess.WHITE

            elif black.lower() == USERNAME.lower():

                user_color = chess.BLACK

            else:
                continue

            # Match the original extraction rules.
            if game.headers.get("SetUp") == "1":
                continue

            if not any(game.mainline_moves()):
                continue

            eligible_games += 1

            board = game.board()

            for move_number, move in enumerate(
                game.mainline_moves(),
                start=1
            ):

                if move not in board.legal_moves:

                    raise ValueError(
                        f"Illegal PGN move in game "
                        f"{total_games}: {move.uci()}"
                    )

                # Save history before the user's target move.
                if board.turn == user_color:

                    key = (
                        total_games,
                        move_number
                    )

                    if key in histories:

                        raise ValueError(
                            f"Duplicate history key: {key}"
                        )

                    histories[key] = encode_move_history(
                        board.move_stack
                    )

                    total_user_positions += 1

                # Apply both players' moves.
                board.push(move)

    print(f"Total PGN games: {total_games:,}")
    print(f"Eligible games: {eligible_games:,}")

    print(
        f"Reconstructed user positions: "
        f"{total_user_positions:,}"
    )

    return histories


# ==========================================================
# 6. PROCESS ONE DATASET
# ==========================================================

def process_dataset(
    dataset_name,
    histories
):

    print("\n" + "=" * 60)
    print(f"PROCESSING {dataset_name.upper()} HISTORY FEATURES")
    print("=" * 60)

    csv_path = DATASETS[dataset_name]

    npz_path = BASE_FEATURE_FILES[dataset_name]

    if not csv_path.exists():

        raise FileNotFoundError(
            f"Processed CSV not found: {csv_path}"
        )

    if not npz_path.exists():

        raise FileNotFoundError(
            f"Original feature file not found: {npz_path}"
        )

    df = pd.read_csv(csv_path)

    required_columns = [
        "game_number",
        "move_number",
    ]

    for column in required_columns:

        if column not in df.columns:

            raise ValueError(
                f"Missing column {column} in {csv_path}"
            )

    with np.load(
        npz_path,
        allow_pickle=False
    ) as data:

        X_original = data["X"].copy()

        y = data["y"].copy()

        game_numbers = data["game_number"].copy()

    # ------------------------------------------------------
    # Verify original feature alignment
    # ------------------------------------------------------

    if len(df) != len(X_original):

        raise ValueError(
            f"{dataset_name}: CSV and NPZ sample counts differ."
        )

    if not np.array_equal(
        df["game_number"].to_numpy(),
        game_numbers
    ):

        raise ValueError(
            f"{dataset_name}: Game numbers do not match."
        )

    if X_original.shape[1:] != (
        BASE_CHANNELS,
        BOARD_SIZE,
        BOARD_SIZE
    ):

        raise ValueError(
            f"Unexpected original feature shape: "
            f"{X_original.shape}"
        )

    # ------------------------------------------------------
    # Build history features
    # ------------------------------------------------------

    sample_count = len(df)

    X_history = np.zeros(
        (
            sample_count,
            HISTORY_CHANNELS,
            BOARD_SIZE,
            BOARD_SIZE
        ),
        dtype=np.uint8
    )

    missing_histories = 0

    for index, row in enumerate(
        df[
            ["game_number", "move_number"]
        ].itertuples(index=False, name=None)
    ):

        game_number, move_number = row

        key = (
            int(game_number),
            int(move_number)
        )

        if key not in histories:

            missing_histories += 1

            raise ValueError(
                f"Missing move history for "
                f"{dataset_name} row {index}, key {key}"
            )

        X_history[index] = histories[key]

    # ------------------------------------------------------
    # Combine original and history features
    # ------------------------------------------------------

    X_combined = np.concatenate(
        [
            X_original,
            X_history
        ],
        axis=1
    )

    expected_shape = (
        sample_count,
        TOTAL_CHANNELS,
        BOARD_SIZE,
        BOARD_SIZE
    )

    if X_combined.shape != expected_shape:

        raise ValueError(
            f"Unexpected combined shape: "
            f"{X_combined.shape}"
        )

    if not np.isin(X_combined, [0, 1]).all():

        raise ValueError(
            "Combined features contain invalid values."
        )

    # ------------------------------------------------------
    # Save separate experimental dataset
    # ------------------------------------------------------

    output_path = (
        FEATURES_DIR
        / f"{dataset_name}_history_features.npz"
    )

    feature_names = (
        [f"original_{i}" for i in range(BASE_CHANNELS)]
        + HISTORY_FEATURE_NAMES
    )

    np.savez_compressed(
        output_path,
        X=X_combined,
        y=y,
        game_number=game_numbers,
        feature_names=np.array(feature_names)
    )

    # ------------------------------------------------------
    # Report
    # ------------------------------------------------------

    print(f"Samples: {sample_count:,}")

    print(
        f"Original channels: {BASE_CHANNELS}"
    )

    print(
        f"History channels: {HISTORY_CHANNELS}"
    )

    print(
        f"Total channels: {TOTAL_CHANNELS}"
    )

    print(
        f"Missing histories: {missing_histories}"
    )

    print(
        f"Combined feature shape: {X_combined.shape}"
    )

    print(f"\nSaved: {output_path}")

    return sample_count


# ==========================================================
# 7. MAIN EXECUTION
# ==========================================================

def main():

    print("=" * 60)
    print("DARE2MATE - EXPERIMENTAL HISTORY FEATURES")
    print("=" * 60)

    FEATURES_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    pgn_path = find_pgn_file()

    print(f"\nPGN file: {pgn_path.name}")

    # Reconstruct histories once.
    histories = reconstruct_all_histories(
        pgn_path
    )

    total_samples = 0

    # Process train, validation and test.
    for dataset_name in [
        "train",
        "validation",
        "test"
    ]:

        total_samples += process_dataset(
            dataset_name,
            histories
        )

    print("\n" + "=" * 60)
    print("HISTORY FEATURE ENGINEERING COMPLETED")
    print("=" * 60)

    print(
        f"Total processed samples: {total_samples:,}"
    )

    print("\nGenerated experimental files:")

    for dataset_name in [
        "train",
        "validation",
        "test"
    ]:

        print(
            FEATURES_DIR
            / f"{dataset_name}_history_features.npz"
        )

    print("\nOriginal datasets and checkpoints were not modified.")

    print("=" * 60)


if __name__ == "__main__":

    main()
