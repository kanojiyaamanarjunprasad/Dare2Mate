
import pandas as pd
import numpy as np
from pathlib import Path

# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_PATH = (
    PROJECT_ROOT
    / "ai"
    / "dataset"
    / "processed"
    / "my_moves_dataset.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "ai"
    / "dataset"
    / "processed"
)

# --------------------------------------------------
# 2. SPLIT CONFIGURATION
# --------------------------------------------------

TRAIN_RATIO = 0.85
VALIDATION_RATIO = 0.10
TEST_RATIO = 0.05

# Fixed seed ensures the same split every time.
RANDOM_SEED = 42

REQUIRED_COLUMNS = [
    "game_number",
    "fen",
    "target_move_uci",
    "target_move_san",
    "player_color",
    "result",
    "time_control",
    "move_number",
]

# --------------------------------------------------
# 3. LOAD DATASET
# --------------------------------------------------

print("=" * 60)
print("DARE2MATE - DATASET SPLITTING")
print("=" * 60)

if not INPUT_PATH.exists():
    raise FileNotFoundError(
        f"Dataset not found: {INPUT_PATH}"
    )

df = pd.read_csv(INPUT_PATH)

print(f"\nOriginal dataset loaded.")
print(f"Total move samples: {len(df)}")

# --------------------------------------------------
# 4. CHECK DATASET STRUCTURE
# --------------------------------------------------

missing_columns = [
    column
    for column in REQUIRED_COLUMNS
    if column not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing required columns: {missing_columns}"
    )

if df.empty:
    raise ValueError("Dataset is empty.")

if df["game_number"].isnull().any():
    raise ValueError(
        "game_number contains missing values."
    )

# Check that the ratios add up to 100%.
total_ratio = (
    TRAIN_RATIO
    + VALIDATION_RATIO
    + TEST_RATIO
)

if not np.isclose(total_ratio, 1.0):
    raise ValueError(
        "Training, validation and testing ratios "
        "must add up to 1.0."
    )

# --------------------------------------------------
# 5. GET UNIQUE GAME NUMBERS
# --------------------------------------------------

unique_games = df["game_number"].unique()

total_games = len(unique_games)

if total_games < 3:
    raise ValueError(
        "At least 3 games are required for splitting."
    )

print(f"Total unique games: {total_games}")

# --------------------------------------------------
# 6. SHUFFLE GAMES
# --------------------------------------------------

rng = np.random.default_rng(RANDOM_SEED)

shuffled_games = rng.permutation(unique_games)

# --------------------------------------------------
# 7. CALCULATE SPLIT COUNTS
# --------------------------------------------------

train_count = round(
    total_games * TRAIN_RATIO
)

validation_count = round(
    total_games * VALIDATION_RATIO
)

# Assign remaining games to testing.
test_count = (
    total_games
    - train_count
    - validation_count
)

if min(train_count, validation_count, test_count) < 1:
    raise ValueError(
        "One or more datasets would contain zero games."
    )

# --------------------------------------------------
# 8. ASSIGN GAMES TO EACH DATASET
# --------------------------------------------------

train_games = shuffled_games[:train_count]

validation_games = shuffled_games[
    train_count:
    train_count + validation_count
]

test_games = shuffled_games[
    train_count + validation_count:
]

# --------------------------------------------------
# 9. CREATE DATASETS
# --------------------------------------------------

train_df = df[
    df["game_number"].isin(train_games)
].copy()

validation_df = df[
    df["game_number"].isin(validation_games)
].copy()

test_df = df[
    df["game_number"].isin(test_games)
].copy()

# --------------------------------------------------
# 10. VERIFY NO GAME OVERLAP
# --------------------------------------------------

train_game_set = set(train_games)
validation_game_set = set(validation_games)
test_game_set = set(test_games)

if train_game_set & validation_game_set:
    raise ValueError(
        "Data leakage: Training and validation games overlap."
    )

if train_game_set & test_game_set:
    raise ValueError(
        "Data leakage: Training and testing games overlap."
    )

if validation_game_set & test_game_set:
    raise ValueError(
        "Data leakage: Validation and testing games overlap."
    )

# --------------------------------------------------
# 11. VERIFY ALL SAMPLES ARE PRESERVED
# --------------------------------------------------

total_split_samples = (
    len(train_df)
    + len(validation_df)
    + len(test_df)
)

if total_split_samples != len(df):
    raise ValueError(
        "Some samples are missing or duplicated after splitting."
    )

if len(
    train_game_set
    | validation_game_set
    | test_game_set
) != total_games:
    raise ValueError(
        "Some games are missing after splitting."
    )

# --------------------------------------------------
# 12. SAVE DATASETS
# --------------------------------------------------

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

train_path = OUTPUT_DIR / "train.csv"
validation_path = OUTPUT_DIR / "validation.csv"
test_path = OUTPUT_DIR / "test.csv"

train_df.to_csv(
    train_path,
    index=False
)

validation_df.to_csv(
    validation_path,
    index=False
)

test_df.to_csv(
    test_path,
    index=False
)

# --------------------------------------------------
# 13. DISPLAY RESULTS
# --------------------------------------------------

print("\n" + "=" * 60)
print("DATASET SPLITTING RESULTS")
print("=" * 60)

print("\nGame distribution:")
print(
    f"Training games:   {len(train_game_set):,} "
    f"({len(train_game_set) / total_games * 100:.2f}%)"
)

print(
    f"Validation games: {len(validation_game_set):,} "
    f"({len(validation_game_set) / total_games * 100:.2f}%)"
)

print(
    f"Testing games:    {len(test_game_set):,} "
    f"({len(test_game_set) / total_games * 100:.2f}%)"
)

print("\nMove sample distribution:")
print(
    f"Training samples:   {len(train_df):,} "
    f"({len(train_df) / len(df) * 100:.2f}%)"
)

print(
    f"Validation samples: {len(validation_df):,} "
    f"({len(validation_df) / len(df) * 100:.2f}%)"
)

print(
    f"Testing samples:    {len(test_df):,} "
    f"({len(test_df) / len(df) * 100:.2f}%)"
)

print("\nSaved files:")
print(f"Training:   {train_path}")
print(f"Validation: {validation_path}")
print(f"Testing:    {test_path}")

# --------------------------------------------------
# 14. FINAL STATUS
# --------------------------------------------------

print("\n" + "=" * 60)
print("DATASET SPLITTING COMPLETED SUCCESSFULLY")
print("=" * 60)

print("\nVerification:")
print("No game overlap: PASSED")
print("All games preserved: PASSED")
print("All move samples preserved: PASSED")
print("Original dataset unchanged: YES")

print("\nDare2Mate datasets are ready for the next stage.")
