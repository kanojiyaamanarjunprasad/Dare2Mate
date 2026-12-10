
import pandas as pd
import chess
from pathlib import Path


# ==========================================================
# 1. PROJECT PATHS
# ==========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATASET_DIR = PROJECT_ROOT / "ai" / "dataset" / "processed"

TRAIN_FILE = DATASET_DIR / "train.csv"
VALIDATION_FILE = DATASET_DIR / "validation.csv"
TEST_FILE = DATASET_DIR / "test.csv"


# ==========================================================
# 2. MOVE ENCODING CONFIGURATION
# ==========================================================

TOTAL_MOVE_CLASSES = 64 * 64 * 5

PROMOTION_MAP = {
    None: 0,
    chess.QUEEN: 1,
    chess.ROOK: 2,
    chess.BISHOP: 3,
    chess.KNIGHT: 4
}

TARGET_COLUMN = "target_move_uci"


# ==========================================================
# 3. ENCODE CHESS MOVES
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
# 4. LOAD DATASET
# ==========================================================

def load_dataset(file_path):

    if not file_path.exists():

        raise FileNotFoundError(
            f"Dataset file not found: {file_path}"
        )

    dataframe = pd.read_csv(file_path)

    required_columns = [
        TARGET_COLUMN,
        "game_number"
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in dataframe.columns
    ]

    if missing_columns:

        raise ValueError(
            f"Missing columns in {file_path.name}: "
            f"{missing_columns}"
        )

    if dataframe[TARGET_COLUMN].isna().any():

        raise ValueError(
            f"Missing target moves found in {file_path.name}"
        )

    return dataframe


# ==========================================================
# 5. ANALYZE MOVE CLASS COVERAGE
# ==========================================================

def main():

    print("\n" + "=" * 65)
    print("DARE2MATE MOVE CLASS COVERAGE ANALYSIS")
    print("=" * 65)

    # Load all three datasets.
    train_df = load_dataset(TRAIN_FILE)

    validation_df = load_dataset(VALIDATION_FILE)

    test_df = load_dataset(TEST_FILE)

    # Encode moves using the same encoding as feature preparation.
    train_classes = train_df[TARGET_COLUMN].apply(encode_move)

    validation_classes = (
        validation_df[TARGET_COLUMN].apply(encode_move)
    )

    test_classes = test_df[TARGET_COLUMN].apply(encode_move)

    # Get unique classes from each dataset.
    training_unique = set(train_classes.unique())

    validation_unique = set(validation_classes.unique())

    test_unique = set(test_classes.unique())

    # Identify classes absent from training.
    unseen_validation = validation_unique - training_unique

    unseen_test = test_unique - training_unique

    # Count individual samples with unseen classes.
    unseen_validation_samples = (
        ~validation_classes.isin(training_unique)
    ).sum()

    unseen_test_samples = (
        ~test_classes.isin(training_unique)
    ).sum()

    # Calculate percentages.
    validation_percentage = (
        unseen_validation_samples / len(validation_classes)
    ) * 100

    test_percentage = (
        unseen_test_samples / len(test_classes)
    ) * 100

    # Calculate coverage percentages.
    validation_coverage = 100 - validation_percentage

    test_coverage = 100 - test_percentage

    # ------------------------------------------------------
    # Dataset information
    # ------------------------------------------------------

    print("\nDATASET INFORMATION")
    print("-" * 65)

    print(f"Training samples:   {len(train_df):,}")
    print(f"Validation samples: {len(validation_df):,}")
    print(f"Test samples:       {len(test_df):,}")

    # ------------------------------------------------------
    # Unique move classes
    # ------------------------------------------------------

    print("\nUNIQUE MOVE CLASSES")
    print("-" * 65)

    print(f"Training unique classes:   {len(training_unique):,}")
    print(f"Validation unique classes: {len(validation_unique):,}")
    print(f"Test unique classes:       {len(test_unique):,}")

    print(f"Total possible classes:    {TOTAL_MOVE_CLASSES:,}")

    # ------------------------------------------------------
    # Unseen classes
    # ------------------------------------------------------

    print("\nUNSEEN MOVE CLASSES")
    print("-" * 65)

    print(f"Validation unseen classes: {len(unseen_validation):,}")
    print(f"Test unseen classes:       {len(unseen_test):,}")

    # ------------------------------------------------------
    # Unseen samples
    # ------------------------------------------------------

    print("\nUNSEEN MOVE SAMPLES")
    print("-" * 65)

    print(
        f"Validation unseen samples: "
        f"{unseen_validation_samples:,} "
        f"({validation_percentage:.2f}%)"
    )

    print(
        f"Test unseen samples: "
        f"{unseen_test_samples:,} "
        f"({test_percentage:.2f}%)"
    )

    # ------------------------------------------------------
    # Training class coverage
    # ------------------------------------------------------

    print("\nTRAINING CLASS COVERAGE")
    print("-" * 65)

    print(f"Validation coverage: {validation_coverage:.2f}%")

    print(f"Test coverage:       {test_coverage:.2f}%")

    # ------------------------------------------------------
    # Final interpretation
    # ------------------------------------------------------

    print("\nANALYSIS")
    print("-" * 65)

    if unseen_validation_samples == 0 and unseen_test_samples == 0:

        print(
            "All validation and test target classes "
            "were observed during training."
        )

    else:

        print(
            "Some validation or test target classes "
            "were not observed during training."
        )

        print(
            "We should consider an appropriate move "
            "prediction strategy before training."
        )

    print("\n" + "=" * 65)
    print("MOVE COVERAGE ANALYSIS COMPLETED")
    print("=" * 65)


# ==========================================================
# 6. PROGRAM ENTRY POINT
# ==========================================================

if __name__ == "__main__":

    main()
