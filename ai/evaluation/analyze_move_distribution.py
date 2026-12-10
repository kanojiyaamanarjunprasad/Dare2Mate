
import pandas as pd
from pathlib import Path


# ==========================================================
# 1. PROJECT PATHS
# ==========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

TRAIN_FILE = (
    PROJECT_ROOT
    / "ai"
    / "dataset"
    / "processed"
    / "train.csv"
)


# ==========================================================
# 2. CONFIGURATION
# ==========================================================

MOVE_COLUMN = "target_move_uci"
SAN_COLUMN = "target_move_san"

TOP_MOVES = 20


# ==========================================================
# 3. LOAD TRAINING DATA
# ==========================================================

def load_training_data():

    if not TRAIN_FILE.exists():

        raise FileNotFoundError(
            f"Training dataset not found: {TRAIN_FILE}"
        )

    df = pd.read_csv(TRAIN_FILE)

    required_columns = [
        MOVE_COLUMN,
        SAN_COLUMN
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:

        raise ValueError(
            f"Missing columns: {missing_columns}"
        )

    return df


# ==========================================================
# 4. ANALYZE MOVE FREQUENCY
# ==========================================================

def main():

    print("\n" + "=" * 65)
    print("DARE2MATE MOVE FREQUENCY ANALYSIS")
    print("=" * 65)

    df = load_training_data()

    total_samples = len(df)

    # Count occurrences of every unique UCI move.
    move_counts = (
        df.groupby(MOVE_COLUMN)
        .agg(
            frequency=(MOVE_COLUMN, "size"),
            san_example=(SAN_COLUMN, "first")
        )
        .reset_index()
        .sort_values(
            by="frequency",
            ascending=False
        )
    )

    total_unique_moves = len(move_counts)

    # ------------------------------------------------------
    # Basic statistics
    # ------------------------------------------------------

    print("\nDATASET STATISTICS")
    print("-" * 65)

    print(f"Total training samples: {total_samples:,}")

    print(f"Unique move classes: {total_unique_moves:,}")

    print(
        f"Average occurrences per class: "
        f"{total_samples / total_unique_moves:.2f}"
    )

    print(
        f"Most frequent move count: "
        f"{move_counts['frequency'].max():,}"
    )

    print(
        f"Least frequent move count: "
        f"{move_counts['frequency'].min():,}"
    )

    # ------------------------------------------------------
    # Frequency distribution
    # ------------------------------------------------------

    frequency_ranges = [
        ("1 occurrence", 1, 1),
        ("2-5 occurrences", 2, 5),
        ("6-10 occurrences", 6, 10),
        ("11-50 occurrences", 11, 50),
        ("51-100 occurrences", 51, 100),
        ("101-500 occurrences", 101, 500),
        ("501+ occurrences", 501, float("inf"))
    ]

    print("\nMOVE CLASS FREQUENCY DISTRIBUTION")
    print("-" * 65)

    print(
        f"{'Frequency range':<25}"
        f"{'Unique classes':>18}"
        f"{'Percentage':>15}"
    )

    print("-" * 65)

    for label, lower, upper in frequency_ranges:

        count = (
            (move_counts["frequency"] >= lower)
            & (move_counts["frequency"] <= upper)
        ).sum()

        percentage = (
            count / total_unique_moves
        ) * 100

        print(
            f"{label:<25}"
            f"{count:>18,}"
            f"{percentage:>14.2f}%"
        )

    # ------------------------------------------------------
    # Most frequent moves
    # ------------------------------------------------------

    print(f"\nTOP {TOP_MOVES} MOST FREQUENT MOVES")
    print("-" * 65)

    top_moves = move_counts.head(TOP_MOVES)

    print(
        f"{'UCI Move':<15}"
        f"{'SAN':<15}"
        f"{'Occurrences':>15}"
    )

    print("-" * 65)

    for _, row in top_moves.iterrows():

        print(
            f"{row[MOVE_COLUMN]:<15}"
            f"{row['san_example']:<15}"
            f"{row['frequency']:>15,}"
        )

    # ------------------------------------------------------
    # Rare moves
    # ------------------------------------------------------

    rare_moves = move_counts[
        move_counts["frequency"] <= 5
    ]

    print("\nRARE MOVE STATISTICS")
    print("-" * 65)

    print(
        f"Classes occurring 5 times or fewer: "
        f"{len(rare_moves):,}"
    )

    print(
        f"Percentage of all classes: "
        f"{(len(rare_moves) / total_unique_moves) * 100:.2f}%"
    )

    # ------------------------------------------------------
    # Final interpretation
    # ------------------------------------------------------

    print("\nANALYSIS")
    print("-" * 65)

    if len(rare_moves) > total_unique_moves * 0.25:

        print(
            "Many move classes are rare. "
            "We should consider class imbalance "
            "during model training."
        )

    else:

        print(
            "Most move classes have reasonable representation, "
            "but frequency differences should still be checked."
        )

    print("\n" + "=" * 65)
    print("MOVE FREQUENCY ANALYSIS COMPLETED")
    print("=" * 65)


# ==========================================================
# 5. PROGRAM ENTRY POINT
# ==========================================================

if __name__ == "__main__":

    main()
