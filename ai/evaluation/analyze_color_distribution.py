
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

COLOR_COLUMN = "player_color"
MOVE_COLUMN = "target_move_uci"
SAN_COLUMN = "target_move_san"


# ==========================================================
# 3. LOAD DATASET
# ==========================================================

def load_dataset():

    if not TRAIN_FILE.exists():

        raise FileNotFoundError(
            f"Training dataset not found: {TRAIN_FILE}"
        )

    df = pd.read_csv(TRAIN_FILE)

    required_columns = [
        COLOR_COLUMN,
        MOVE_COLUMN,
        SAN_COLUMN
    ]

    missing = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing:

        raise ValueError(
            f"Missing columns: {missing}"
        )

    return df


# ==========================================================
# 4. COLOR DISTRIBUTION
# ==========================================================

def main():

    print("\n" + "=" * 65)
    print("DARE2MATE COLOR-WISE MOVE ANALYSIS")
    print("=" * 65)

    df = load_dataset()

    print("\nTOTAL MOVE SAMPLES")
    print("-" * 65)

    color_counts = df[COLOR_COLUMN].value_counts()

    for color, count in color_counts.items():

        percentage = count / len(df) * 100

        print(
            f"{color:<12} {count:>10,} "
            f"({percentage:.2f}%)"
        )

    # ------------------------------------------------------
    # Unique move classes per color
    # ------------------------------------------------------

    print("\nUNIQUE MOVE CLASSES PER COLOR")
    print("-" * 65)

    for color in ["White", "Black"]:

        color_df = df[df[COLOR_COLUMN] == color]

        unique_moves = color_df[MOVE_COLUMN].nunique()

        print(
            f"{color:<12} "
            f"{unique_moves:>10,}"
        )

    # ------------------------------------------------------
    # Most frequent moves per color
    # ------------------------------------------------------

    for color in ["White", "Black"]:

        color_df = df[df[COLOR_COLUMN] == color]

        top_moves = (
            color_df.groupby(MOVE_COLUMN)
            .agg(
                frequency=(MOVE_COLUMN, "size"),
                san=(SAN_COLUMN, "first")
            )
            .reset_index()
            .sort_values(
                by="frequency",
                ascending=False
            )
            .head(10)
        )

        print(f"\nTOP 10 {color.upper()} MOVES")
        print("-" * 65)

        print(
            f"{'UCI Move':<15}"
            f"{'SAN':<15}"
            f"{'Frequency':>12}"
        )

        print("-" * 65)

        for _, row in top_moves.iterrows():

            print(
                f"{row[MOVE_COLUMN]:<15}"
                f"{row['san']:<15}"
                f"{row['frequency']:>12,}"
            )

    # ------------------------------------------------------
    # Result distribution per color
    # ------------------------------------------------------

    print("\nMOVE SAMPLES BY COLOR AND GAME RESULT")
    print("-" * 65)

    result_table = pd.crosstab(
        df[COLOR_COLUMN],
        df["result"]
    )

    print(result_table.to_string())

    print("\n" + "=" * 65)
    print("COLOR-WISE ANALYSIS COMPLETED")
    print("=" * 65)


# ==========================================================
# 5. PROGRAM ENTRY POINT
# ==========================================================

if __name__ == "__main__":

    main()
