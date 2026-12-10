
import numpy as np
import pandas as pd
import chess

from pathlib import Path


# ==========================================================
# 1. PROJECT PATHS
# ==========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

PROCESSED_DIR = (
    PROJECT_ROOT / "ai" / "dataset" / "processed"
)

FEATURES_DIR = (
    PROJECT_ROOT / "ai" / "dataset" / "features"
)


# ==========================================================
# 2. CONFIGURATION
# ==========================================================

DATASETS = {
    "train": {
        "csv": PROCESSED_DIR / "train.csv",
        "npz": FEATURES_DIR / "train_features.npz"
    },

    "validation": {
        "csv": PROCESSED_DIR / "validation.csv",
        "npz": FEATURES_DIR / "validation_features.npz"
    },

    "test": {
        "csv": PROCESSED_DIR / "test.csv",
        "npz": FEATURES_DIR / "test_features.npz"
    }
}


PROMOTION_MAP = {
    None: 0,
    chess.QUEEN: 1,
    chess.ROOK: 2,
    chess.BISHOP: 3,
    chess.KNIGHT: 4
}


# ==========================================================
# 3. MOVE ENCODING
# ==========================================================

def encode_move(uci_move):

    move = chess.Move.from_uci(uci_move)

    promotion_index = PROMOTION_MAP[move.promotion]

    move_class = (
        (move.from_square * 64 + move.to_square) * 5
        + promotion_index
    )

    return move_class


# ==========================================================
# 4. VERIFY ONE DATASET
# ==========================================================

def verify_dataset(name, csv_path, npz_path):

    print("\n" + "=" * 65)
    print(f"VERIFYING {name.upper()} DATASET")
    print("=" * 65)

    # ------------------------------------------------------
    # Check files
    # ------------------------------------------------------

    if not csv_path.exists():

        raise FileNotFoundError(
            f"CSV file not found: {csv_path}"
        )

    if not npz_path.exists():

        raise FileNotFoundError(
            f"Feature file not found: {npz_path}"
        )

    # ------------------------------------------------------
    # Load CSV
    # ------------------------------------------------------

    df = pd.read_csv(csv_path)

    if "target_move_uci" not in df.columns:

        raise ValueError(
            "CSV is missing target_move_uci column."
        )

    if "game_number" not in df.columns:

        raise ValueError(
            "CSV is missing game_number column."
        )

    if df["target_move_uci"].isna().any():

        raise ValueError(
            "CSV contains missing target moves."
        )

    # ------------------------------------------------------
    # Load NPZ
    # ------------------------------------------------------

    with np.load(npz_path, allow_pickle=False) as data:

        required_keys = [
            "X",
            "y",
            "game_number",
            "feature_names"
        ]

        missing_keys = [
            key for key in required_keys
            if key not in data.files
        ]

        if missing_keys:

            raise ValueError(
                f"NPZ missing keys: {missing_keys}"
            )

        X = data["X"]
        y = data["y"]
        game_numbers = data["game_number"]

        # --------------------------------------------------
        # Verify sample counts
        # --------------------------------------------------

        if len(df) != len(X) or len(df) != len(y):

            raise ValueError(
                "CSV, X and y sample counts do not match."
            )

        # --------------------------------------------------
        # Recalculate target labels from CSV
        # --------------------------------------------------

        expected_y = np.array(
            [
                encode_move(move)
                for move in df["target_move_uci"]
            ],
            dtype=np.int32
        )

        # --------------------------------------------------
        # Compare stored labels
        # --------------------------------------------------

        mismatches = np.flatnonzero(
            y != expected_y
        )

        print(f"\nCSV samples: {len(df):,}")
        print(f"Feature samples: {len(X):,}")
        print(f"Stored labels: {len(y):,}")

        print(
            f"Unique expected move classes: "
            f"{len(np.unique(expected_y)):,}"
        )

        print(
            f"Unique stored move classes: "
            f"{len(np.unique(y)):,}"
        )

        print(
            f"Label mismatches: "
            f"{len(mismatches):,}"
        )

        # --------------------------------------------------
        # Verify game-number alignment
        # --------------------------------------------------

        expected_games = df["game_number"].to_numpy()

        if not np.array_equal(
            game_numbers,
            expected_games
        ):

            raise ValueError(
                "Game number alignment failed."
            )

        print("Game number alignment: PASSED")

        # --------------------------------------------------
        # Verify feature dimensions
        # --------------------------------------------------

        expected_shape = (
            len(df),
            18,
            8,
            8
        )

        if X.shape != expected_shape:

            raise ValueError(
                f"Incorrect feature shape: {X.shape}"
            )

        print(f"Feature shape: {X.shape}")

        # --------------------------------------------------
        # Display mismatches if found
        # --------------------------------------------------

        if len(mismatches) > 0:

            print("\nFIRST LABEL MISMATCHES")
            print("-" * 65)

            for index in mismatches[:10]:

                print(
                    f"Sample: {index}, "
                    f"UCI: {df.iloc[index]['target_move_uci']}, "
                    f"Expected: {expected_y[index]}, "
                    f"Stored: {y[index]}"
                )

            raise ValueError(
                f"{name} dataset contains incorrect labels."
            )

        print("\nLabel verification: PASSED")
        print("Feature verification: PASSED")
        print("Dataset verification: PASSED")

    return len(df)


# ==========================================================
# 5. MAIN VERIFICATION
# ==========================================================

def main():

    print("\n" + "=" * 65)
    print("DARE2MATE TRAINING LABEL VERIFICATION")
    print("=" * 65)

    total_samples = 0

    for name, paths in DATASETS.items():

        samples = verify_dataset(
            name,
            paths["csv"],
            paths["npz"]
        )

        total_samples += samples

    print("\n" + "=" * 65)
    print("FINAL VERIFICATION SUMMARY")
    print("=" * 65)

    print(f"Total verified samples: {total_samples:,}")

    print("Training dataset: PASSED")
    print("Validation dataset: PASSED")
    print("Test dataset: PASSED")

    print("\nALL TRAINING LABELS VERIFIED SUCCESSFULLY")

    print("=" * 65)


# ==========================================================
# 6. PROGRAM ENTRY POINT
# ==========================================================

if __name__ == "__main__":

    main()
