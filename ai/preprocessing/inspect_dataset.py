
import chess.pgn
from pathlib import Path
from collections import Counter

# Project configuration
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASET_DIR = PROJECT_ROOT / "ai" / "dataset" / "raw"
LICHESS_USERNAME = "AK_314285714"

# Find the PGN file
pgn_files = list(DATASET_DIR.glob("lichess_AK_314285714_*.pgn"))

if len(pgn_files) != 1:
    raise FileNotFoundError(
        f"Expected exactly one matching PGN file, found {len(pgn_files)}"
    )

pgn_path = pgn_files[0]

# Dataset statistics
total_games = 0
white_games = 0
black_games = 0
user_results = Counter()
game_results = Counter()
variants = Counter()
time_controls = Counter()
move_counts = []
from_position_games = 0
games_with_errors = 0
incomplete_games = 0

print("=" * 60)
print("          DARE2MATE - LICHESS DATASET INSPECTION")
print("=" * 60)
print(f"\nPGN file: {pgn_path.name}")

# Read games one by one
with pgn_path.open("r", encoding="utf-8-sig") as file:
    while True:
        game = chess.pgn.read_game(file)

        if game is None:
            break

        total_games += 1

        white_player = game.headers.get("White", "")
        black_player = game.headers.get("Black", "")
        result = game.headers.get("Result", "*")
        variant = game.headers.get("Variant", "Standard")
        time_control = game.headers.get("TimeControl", "Unknown")

        # Identify the user's playing color
        if white_player.lower() == LICHESS_USERNAME.lower():
            white_games += 1

            if result == "1-0":
                user_results["Wins"] += 1
            elif result == "0-1":
                user_results["Losses"] += 1
            elif result == "1/2-1/2":
                user_results["Draws"] += 1
            else:
                incomplete_games += 1

        elif black_player.lower() == LICHESS_USERNAME.lower():
            black_games += 1

            if result == "0-1":
                user_results["Wins"] += 1
            elif result == "1-0":
                user_results["Losses"] += 1
            elif result == "1/2-1/2":
                user_results["Draws"] += 1
            else:
                incomplete_games += 1

        else:
            print(
                f"Warning: Game {total_games} does not contain "
                "the expected username."
            )

        # General game statistics
        game_results[result] += 1
        variants[variant] += 1
        time_controls[time_control] += 1

        if game.headers.get("SetUp") == "1":
            from_position_games += 1

        moves = list(game.mainline_moves())
        move_counts.append(len(moves))

        if game.errors:
            games_with_errors += 1

# Display report
print("\n" + "-" * 60)
print("1. GAME STATISTICS")
print("-" * 60)

print(f"Total games: {total_games}")
print(f"Games as White: {white_games}")
print(f"Games as Black: {black_games}")
print(f"Games starting from a custom position: {from_position_games}")

print("\n2. RESULTS FROM YOUR PERSPECTIVE")
print("-" * 60)

print(f"Wins:   {user_results['Wins']}")
print(f"Losses: {user_results['Losses']}")
print(f"Draws:  {user_results['Draws']}")
print(f"Incomplete/unknown results: {incomplete_games}")

print("\n3. PGN RESULT TAGS")
print("-" * 60)

for result, count in game_results.items():
    print(f"{result}: {count}")

print("\n4. CHESS VARIANTS")
print("-" * 60)

for variant, count in variants.most_common():
    print(f"{variant}: {count}")

print("\n5. TIME CONTROLS")
print("-" * 60)

for control, count in time_controls.most_common():
    print(f"{control}: {count}")

print("\n6. MOVE STATISTICS")
print("-" * 60)

if move_counts:
    print(f"Total plies (individual moves): {sum(move_counts)}")
    print(f"Average plies per game: {sum(move_counts) / len(move_counts):.2f}")
    print(f"Longest game in plies: {max(move_counts)}")
    print(f"Shortest game in plies: {min(move_counts)}")

print("\n7. DATA QUALITY")
print("-" * 60)

print(f"Games containing PGN parsing errors: {games_with_errors}")
print(f"Games with incomplete/unknown results: {incomplete_games}")

print("\n" + "=" * 60)
print("              INSPECTION COMPLETED")
print("=" * 60)
