
import pandas as pd
import chess
from pathlib import Path

# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATASET_PATH = (
    PROJECT_ROOT
    / "ai"
    / "dataset"
    / "processed"
    / "my_moves_dataset.csv"
)

# --------------------------------------------------
# 2. REQUIRED COLUMNS
# --------------------------------------------------

REQUIRED_COLUMNS = [
    "fen",
    "target_move_uci",
    "target_move_san",
    "player_color",
    "result",
    "time_control",
    "game_number",
    "move_number",
]

# --------------------------------------------------
# 3. LOAD DATASET
# --------------------------------------------------

print("=" * 60)
print("DARE2MATE - DATASET VALIDATION")
print("=" * 60)

if not DATASET_PATH.exists():
    raise FileNotFoundError(
        f"Dataset not found: {DATASET_PATH}"
    )

df = pd.read_csv(DATASET_PATH)

print(f"\nDataset loaded successfully.")
print(f"Dataset path: {DATASET_PATH}")
print(f"Total samples: {len(df)}")

# --------------------------------------------------
# 4. CHECK REQUIRED COLUMNS
# --------------------------------------------------

missing_columns = [
    column
    for column in REQUIRED_COLUMNS
    if column not in df.columns
]

if missing_columns:
    print("\nMissing columns:", missing_columns)
    raise ValueError("Dataset is missing required columns.")

print("\nAll required columns are present.")

# --------------------------------------------------
# 5. CHECK MISSING VALUES
# --------------------------------------------------

missing_values = df[REQUIRED_COLUMNS].isnull().sum()

print("\nMissing values:")
print(missing_values)

total_missing = int(missing_values.sum())

# --------------------------------------------------
# 6. VALIDATE CHESS POSITIONS AND MOVES
# --------------------------------------------------

invalid_fen = 0
invalid_positions = 0
illegal_moves = 0
wrong_turn = 0
incorrect_san = 0
invalid_colors = 0
invalid_uci = 0

print("\nChecking FEN positions and target moves...")

for _, row in df.iterrows():

    try:
        # Read the board position.
        board = chess.Board(row["fen"])

        # Check whether the position is valid.
        if not board.is_valid():
            invalid_positions += 1
            continue

    except (ValueError, TypeError):
        invalid_fen += 1
        continue

    # Check player color.
    player_color = str(row["player_color"]).strip().lower()

    if player_color not in ["white", "black"]:
        invalid_colors += 1
        continue

    expected_turn = (
        chess.WHITE
        if player_color == "white"
        else chess.BLACK
    )

    # Check whether the board turn matches the player's color.
    if board.turn != expected_turn:
        wrong_turn += 1

    # Convert UCI notation into a chess move.
    try:
        move = chess.Move.from_uci(
            str(row["target_move_uci"]).strip()
        )

    except (ValueError, TypeError):
        invalid_uci += 1
        continue

    # Check whether the target move is legal.
    if move not in board.legal_moves:
        illegal_moves += 1
        continue

    # Check whether SAN notation matches the actual move.
    try:
        actual_san = board.san(move)
        expected_san = str(row["target_move_san"]).strip()

        if actual_san != expected_san:
            incorrect_san += 1

    except (ValueError, TypeError):
        incorrect_san += 1

# --------------------------------------------------
# 7. DUPLICATE POSITION-MOVE ANALYSIS
# --------------------------------------------------

duplicate_rows = df[
    df.duplicated(
        subset=["fen", "target_move_uci"],
        keep=False
    )
]

duplicate_groups = duplicate_rows.groupby(
    ["fen", "target_move_uci"]
)

duplicate_game_groups = duplicate_groups[
    "game_number"
].nunique()

duplicate_groups_across_games = int(
    (duplicate_game_groups > 1).sum()
)

duplicate_groups_in_one_game = int(
    (duplicate_game_groups == 1).sum()
)

duplicate_row_count = len(duplicate_rows)

# --------------------------------------------------
# 8. PLAYER COLOR DISTRIBUTION
# --------------------------------------------------

color_distribution = (
    df["player_color"]
    .astype(str)
    .str.strip()
    .str.capitalize()
    .value_counts()
)

# --------------------------------------------------
# 9. RESULT DISTRIBUTION
# --------------------------------------------------

result_distribution = df["result"].value_counts()

# --------------------------------------------------
# 10. DISPLAY VALIDATION RESULTS
# --------------------------------------------------

print("\n" + "=" * 60)
print("VALIDATION RESULTS")
print("=" * 60)

print(f"\nTotal samples: {len(df)}")

print("\nChess position checks:")
print(f"Invalid FEN: {invalid_fen}")
print(f"Invalid chess positions: {invalid_positions}")
print(f"Invalid UCI moves: {invalid_uci}")
print(f"Illegal target moves: {illegal_moves}")
print(f"Wrong player turns: {wrong_turn}")
print(f"Incorrect SAN notation: {incorrect_san}")
print(f"Invalid player colors: {invalid_colors}")

print("\nDuplicate analysis:")
print(f"Rows involved in duplicate groups: {duplicate_row_count}")
print(
    "Duplicate groups appearing across multiple games:",
    duplicate_groups_across_games
)
print(
    "Duplicate groups appearing in only one game:",
    duplicate_groups_in_one_game
)

print("\nPlayer color distribution:")
print(color_distribution)

print("\nGame result distribution:")
print(result_distribution)

print(f"\nTotal missing values: {total_missing}")

# --------------------------------------------------
# 11. FINAL VALIDATION STATUS
# --------------------------------------------------

if (
    total_missing == 0
    and invalid_fen == 0
    and invalid_positions == 0
    and invalid_uci == 0
    and illegal_moves == 0
    and wrong_turn == 0
    and incorrect_san == 0
    and invalid_colors == 0
):

    print("\n" + "=" * 60)
    print("DATASET VALIDATION PASSED")
    print("=" * 60)

    print(
        "\nYour Dare2Mate dataset passed all validation checks."
    )

    print(
        "Duplicate position-move pairs are reported separately. "
        "They are not automatically treated as errors."
    )

else:

    print("\n" + "=" * 60)
    print("DATASET VALIDATION FAILED")
    print("=" * 60)

    print(
        "\nPlease investigate the validation errors "
        "before proceeding to model training."
    )
