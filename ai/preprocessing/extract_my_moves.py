
import chess
import chess.pgn
import pandas as pd

from pathlib import Path

# --------------------------------------------------
# 1. PROJECT CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_ROOT / "ai" / "dataset" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "ai" / "dataset" / "processed"

USERNAME = "AK_314285714"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

pgn_files = list(RAW_DIR.glob("lichess_AK_314285714_*.pgn"))

if len(pgn_files) != 1:
    raise FileNotFoundError(
        f"Expected exactly one PGN file, found {len(pgn_files)}"
    )

pgn_path = pgn_files[0]

# --------------------------------------------------
# 2. DATASET STORAGE
# --------------------------------------------------

training_data = []

total_games = 0
eligible_games = 0
skipped_custom_games = 0
skipped_empty_games = 0
games_with_no_user_moves = 0

# --------------------------------------------------
# 3. READ PGN GAMES
# --------------------------------------------------

with pgn_path.open("r", encoding="utf-8-sig") as pgn_file:

    while True:

        game = chess.pgn.read_game(pgn_file)

        if game is None:
            break

        total_games += 1

        # Identify the user's color
        white = game.headers.get("White", "")
        black = game.headers.get("Black", "")

        if white.lower() == USERNAME.lower():
            user_color = chess.WHITE

        elif black.lower() == USERNAME.lower():
            user_color = chess.BLACK

        else:
            continue

        # Initially skip custom starting positions
        if game.headers.get("SetUp") == "1":
            skipped_custom_games += 1
            continue

        # Skip games without moves
        if not any(game.mainline_moves()):
            skipped_empty_games += 1
            continue

        eligible_games += 1

        board = game.board()
        user_move_count = 0

        # --------------------------------------------------
        # 4. EXTRACT ONLY THE USER'S MOVES
        # --------------------------------------------------

        for move_number, move in enumerate(
            game.mainline_moves(), start=1
        ):

            # Check that the move is legal
            if move not in board.legal_moves:
                raise ValueError(
                    f"Illegal move in game {total_games}: {move.uci()}"
                )

            # Save the position BEFORE the move
            if board.turn == user_color:

                training_data.append({
                    "game_number": total_games,
                    "move_number": move_number,
                    "player_color": (
                        "White" if user_color == chess.WHITE else "Black"
                    ),
                    "fen": board.fen(),
                    "target_move_uci": move.uci(),
                    "target_move_san": board.san(move),
                    "result": game.headers.get("Result", "*"),
                    "time_control": game.headers.get(
                        "TimeControl", "Unknown"
                    )
                })

                user_move_count += 1

            # Apply every move, including opponent moves,
            # to reconstruct the next board position.
            board.push(move)

        if user_move_count == 0:
            games_with_no_user_moves += 1

# --------------------------------------------------
# 5. SAVE PROCESSED DATASET
# --------------------------------------------------

df = pd.DataFrame(training_data)

output_path = PROCESSED_DIR / "my_moves_dataset.csv"

df.to_csv(output_path, index=False)

# --------------------------------------------------
# 6. DISPLAY EXTRACTION REPORT
# --------------------------------------------------

print("=" * 60)
print("       DARE2MATE - MY MOVES EXTRACTION REPORT")
print("=" * 60)

print(f"Total PGN games: {total_games}")
print(f"Eligible games: {eligible_games}")
print(f"Skipped custom-position games: {skipped_custom_games}")
print(f"Skipped empty games: {skipped_empty_games}")
print(f"Games with no user moves: {games_with_no_user_moves}")

print("\nTRAINING DATA")
print("-" * 60)

print(f"Total extracted user moves: {len(df)}")

if not df.empty:

    print("\nMoves by color:")
    print(df["player_color"].value_counts())

    print("\nMoves by result:")
    print(df["result"].value_counts())

print("\nSaved file:")
print(output_path)

print("\nExtraction completed successfully!")
print("=" * 60)
