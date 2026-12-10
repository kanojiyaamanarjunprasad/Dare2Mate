
import numpy as np
import pandas as pd
import chess

from pathlib import Path

# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

PROCESSED_DIR = (
    PROJECT_ROOT / "ai" / "dataset" / "processed"
)

FEATURES_DIR = (
    PROJECT_ROOT / "ai" / "dataset" / "features"
)

DATASETS = {
    "train": {
        "csv": PROCESSED_DIR / "train.csv",
        "npz": FEATURES_DIR / "train_features.npz",
    },
    "validation": {
        "csv": PROCESSED_DIR / "validation.csv",
        "npz": FEATURES_DIR / "validation_features.npz",
    },
    "test": {
        "csv": PROCESSED_DIR / "test.csv",
        "npz": FEATURES_DIR / "test_features.npz",
    },
}

EXPECTED_PLANES = 18
BOARD_SIZE = 8
TOTAL_MOVE_CLASSES = 20480

PROMOTION_MAP = {
    None: 0,
    chess.QUEEN: 1,
    chess.ROOK: 2,
    chess.BISHOP: 3,
    chess.KNIGHT: 4,
}


# --------------------------------------------------
# 2. ENCODE MOVE FOR VERIFICATION
# --------------------------------------------------

def encode_move(move):

    promotion_index = PROMOTION_MAP.get(
        move.promotion
    )

    if promotion_index is None:
        raise ValueError(
            f"Unsupported promotion: {move.promotion}"
        )

    return (
        (move.from_square * 64 + move.to_square) * 5
        + promotion_index
    )


# --------------------------------------------------
# 3. VERIFY ONE DATASET
# --------------------------------------------------

def verify_dataset(dataset_name, csv_path, npz_path):

    print("\n" + "=" * 60)
    print(f"VERIFYING {dataset_name.upper()} DATASET")
    print("=" * 60)

    # Check files.
    if not csv_path.exists():
        raise FileNotFoundError(
            f"CSV file not found: {csv_path}"
        )

    if not npz_path.exists():
        raise FileNotFoundError(
            f"Feature file not found: {npz_path}"
        )

    # Load original CSV.
    df = pd.read_csv(csv_path)

    # Load numerical features.
    with np.load(npz_path, allow_pickle=False) as data:

        required_keys = [
            "X",
            "y",
            "game_number",
            "feature_names",
        ]

        missing_keys = [
            key for key in required_keys
            if key not in data.files
        ]

        if missing_keys:
            raise ValueError(
                f"Missing arrays in NPZ: {missing_keys}"
            )

        X = data["X"]
        y = data["y"]
        game_numbers = data["game_number"]
        feature_names = data["feature_names"]

        # --------------------------------------------------
        # Check shapes
        # --------------------------------------------------

        expected_X_shape = (
            len(df),
            EXPECTED_PLANES,
            BOARD_SIZE,
            BOARD_SIZE
        )

        if X.shape != expected_X_shape:
            raise ValueError(
                f"Incorrect X shape: {X.shape}. "
                f"Expected: {expected_X_shape}"
            )

        if y.shape != (len(df),):
            raise ValueError(
                f"Incorrect y shape: {y.shape}"
            )

        if game_numbers.shape != (len(df),):
            raise ValueError(
                "Incorrect game_number array shape."
            )

        # --------------------------------------------------
        # Check data types
        # --------------------------------------------------

        if X.dtype != np.uint8:
            raise ValueError(
                f"Incorrect X dtype: {X.dtype}"
            )

        if y.dtype != np.int32:
            raise ValueError(
                f"Incorrect y dtype: {y.dtype}"
            )

        # --------------------------------------------------
        # Check binary board features
        # --------------------------------------------------

        if not np.isin(X, [0, 1]).all():
            raise ValueError(
                "X contains values other than 0 and 1."
            )

        # --------------------------------------------------
        # Check target move range
        # --------------------------------------------------

        if np.any(y < 0) or np.any(
            y >= TOTAL_MOVE_CLASSES
        ):
            raise ValueError(
                "Target move contains an invalid class."
            )

        # --------------------------------------------------
        # Check game numbers match CSV
        # --------------------------------------------------

        csv_game_numbers = df[
            "game_number"
        ].to_numpy()

        if not np.array_equal(
            game_numbers,
            csv_game_numbers
        ):
            raise ValueError(
                "Game numbers do not match the CSV."
            )

        # --------------------------------------------------
        # Recalculate target labels
        # --------------------------------------------------

        print("\nChecking target move encoding...")

        for index, uci in enumerate(
            df["target_move_uci"]
        ):

            move = chess.Move.from_uci(
                str(uci).strip()
            )

            expected_label = encode_move(move)

            if y[index] != expected_label:
                raise ValueError(
                    f"Target mismatch at row {index}. "
                    f"Saved: {y[index]}, "
                    f"Expected: {expected_label}"
                )

        # --------------------------------------------------
        # Check feature names
        # --------------------------------------------------

        if len(feature_names) != EXPECTED_PLANES:
            raise ValueError(
                "Incorrect number of feature names."
            )

        # --------------------------------------------------
        # Display results
        # --------------------------------------------------

        print("\nDataset verification results:")

        print(f"CSV samples: {len(df):,}")
        print(f"Feature samples: {len(X):,}")

        print(f"Input shape: {X.shape}")
        print(f"Target shape: {y.shape}")

        print(f"Input dtype: {X.dtype}")
        print(f"Target dtype: {y.dtype}")

        print(f"Feature planes: {len(feature_names)}")
        print(
            f"Unique games: "
            f"{df['game_number'].nunique():,}"
        )

        print(
            f"Unique target classes: "
            f"{len(np.unique(y)):,}"
        )

        print("\nFeature names:")
        for index, name in enumerate(feature_names):
            print(f"{index + 1:02d}. {name}")

        print(
            "\nTarget encoding verification: PASSED"
        )

    print(
        f"\n{dataset_name.upper()} DATASET: PASSED"
    )

    return len(df)


# --------------------------------------------------
# 4. MAIN VERIFICATION
# --------------------------------------------------

def main():

    print("=" * 60)
    print("DARE2MATE - FEATURE VERIFICATION")
    print("=" * 60)

    total_samples = 0

    for dataset_name, paths in DATASETS.items():

        samples = verify_dataset(
            dataset_name,
            paths["csv"],
            paths["npz"]
        )

        total_samples += samples

    # --------------------------------------------------
    # FINAL SUMMARY
    # --------------------------------------------------

    print("\n" + "=" * 60)
    print("ALL FEATURE DATASETS VERIFIED")
    print("=" * 60)

    print(f"\nTotal verified samples: {total_samples:,}")

    print("\nTraining: PASSED")
    print("Validation: PASSED")
    print("Testing: PASSED")

    print("\nAll feature files match their original CSV datasets.")

    print("Dare2Mate feature verification completed successfully.")


# --------------------------------------------------
# 5. ENTRY POINT
# --------------------------------------------------

if __name__ == "__main__":
    main()
