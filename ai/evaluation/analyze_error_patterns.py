
import json
import sys
from pathlib import Path
from collections import Counter, defaultdict

import chess
import numpy as np
import pandas as pd
import torch

# =========================================================
# PATHS AND SETTINGS
# =========================================================

ROOT_DIR = Path(__file__).resolve().parents[2]

VALIDATION_CSV = ROOT_DIR / "ai/dataset/processed/validation.csv"
TRAIN_CSV = ROOT_DIR / "ai/dataset/processed/train.csv"

FEATURES_FILE = (
    ROOT_DIR / "ai/dataset/features/validation_history_features.npz"
)

MAPPING_FILE = ROOT_DIR / "ai/training/move_class_mapping.json"

CHECKPOINT_FILE = (
    ROOT_DIR / "ai/training/checkpoints/best_model_history.pth"
)

OUTPUT_FILE = (
    ROOT_DIR / "ai/evaluation/history_cnn_error_patterns.json"
)

BATCH_SIZE = 64


# =========================================================
# MODEL IMPORT
# =========================================================

sys.path.insert(0, str(ROOT_DIR))

from ai.models.chess_history_cnn import create_history_model


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def original_move_id(move):
    promotion_map = {
        None: 0,
        chess.QUEEN: 1,
        chess.ROOK: 2,
        chess.BISHOP: 3,
        chess.KNIGHT: 4,
    }

    promotion_index = promotion_map.get(move.promotion)

    if promotion_index is None:
        raise ValueError("Unsupported promotion type")

    return (
        (move.from_square * 64 + move.to_square) * 5
        + promotion_index
    )


def get_frequency_category(count):
    if count <= 5:
        return "rare"
    elif count <= 10:
        return "uncommon"
    elif count <= 50:
        return "regular"
    elif count <= 100:
        return "frequent"
    else:
        return "very_frequent"


def get_game_phase(board):
    values = {
        chess.PAWN: 1,
        chess.KNIGHT: 3,
        chess.BISHOP: 3,
        chess.ROOK: 5,
        chess.QUEEN: 9,
    }

    material = 0

    for piece_type, value in values.items():
        material += (
            len(board.pieces(piece_type, chess.WHITE))
            + len(board.pieces(piece_type, chess.BLACK))
        ) * value

    if material > 45:
        return "opening"
    elif material > 20:
        return "middlegame"
    else:
        return "endgame"


def load_checkpoint(path, device):
    try:
        return torch.load(
            path,
            map_location=device,
            weights_only=False
        )
    except TypeError:
        return torch.load(path, map_location=device)


def get_state_dict(checkpoint):
    if isinstance(checkpoint, dict):
        for key in (
            "model_state_dict",
            "state_dict",
            "model_state",
        ):
            if key in checkpoint:
                return checkpoint[key]

    return checkpoint


def create_stats():
    return {
        "positions": 0,
        "top1_correct": 0,
        "top3_correct": 0,
        "top5_correct": 0,
        "unseen_targets": 0,
    }


def update_stats(stats, top1, top3, top5, unseen=False):
    stats["positions"] += 1

    if unseen:
        stats["unseen_targets"] += 1
        return

    if top1:
        stats["top1_correct"] += 1

    if top3:
        stats["top3_correct"] += 1

    if top5:
        stats["top5_correct"] += 1


def format_stats(stats):
    total = stats["positions"]

    return {
        "positions": total,
        "top1_correct": stats["top1_correct"],
        "top3_correct": stats["top3_correct"],
        "top5_correct": stats["top5_correct"],
        "unseen_targets": stats["unseen_targets"],
        "top1_accuracy_percent": round(
            stats["top1_correct"] / total * 100, 2
        ) if total else 0,
        "top3_accuracy_percent": round(
            stats["top3_correct"] / total * 100, 2
        ) if total else 0,
        "top5_accuracy_percent": round(
            stats["top5_correct"] / total * 100, 2
        ) if total else 0,
    }


def format_nested_stats(stats):
    result = {}

    for outer_key, inner_groups in stats.items():
        result[outer_key] = {}

        for inner_key, values in inner_groups.items():
            result[outer_key][inner_key] = format_stats(values)

    return result


def format_group_stats(stats):
    return {
        key: format_stats(value)
        for key, value in stats.items()
    }


# =========================================================
# MAIN
# =========================================================

def main():

    print("\n" + "=" * 75)
    print("DARE2MATE - DETAILED HISTORY CNN ERROR PATTERNS")
    print("=" * 75)

    # -----------------------------------------------------
    # CHECK REQUIRED FILES
    # -----------------------------------------------------

    required_files = [
        VALIDATION_CSV,
        TRAIN_CSV,
        FEATURES_FILE,
        MAPPING_FILE,
        CHECKPOINT_FILE,
    ]

    for path in required_files:
        if not path.exists():
            raise FileNotFoundError(
                f"Required file not found: {path}"
            )

    # -----------------------------------------------------
    # DEVICE
    # -----------------------------------------------------

    device = torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )

    print("\nSelected device:", device)

    # -----------------------------------------------------
    # LOAD MAPPING
    # -----------------------------------------------------

    print("\nLoading move mapping...")

    with open(MAPPING_FILE, "r", encoding="utf-8") as file:
        mapping = json.load(file)

    original_to_compact = {
        int(key): int(value)
        for key, value in mapping["original_to_compact"].items()
    }

    compact_to_original = [
        int(value)
        for value in mapping["compact_to_original"]
    ]

    num_classes = len(compact_to_original)

    print("Move classes:", num_classes)

    # -----------------------------------------------------
    # LOAD DATA
    # -----------------------------------------------------

    print("\nLoading validation data...")

    validation_df = pd.read_csv(VALIDATION_CSV)
    train_df = pd.read_csv(TRAIN_CSV)

    print("Validation positions:", len(validation_df))

    # Count training occurrences of each target move.
    move_counts = Counter(
        train_df["target_move_uci"].astype(str)
    )

    # -----------------------------------------------------
    # LOAD FEATURES
    # -----------------------------------------------------

    print("\nLoading history features...")

    feature_data = np.load(FEATURES_FILE)

    X = feature_data["X"]
    y = feature_data["y"]
    game_numbers = feature_data["game_number"]

    if len(X) != len(validation_df):
        raise ValueError("Feature count does not match CSV")

    if len(y) != len(validation_df):
        raise ValueError("Label count does not match CSV")

    if not np.array_equal(
        game_numbers,
        validation_df["game_number"].to_numpy()
    ):
        raise ValueError("Game ordering mismatch")

    print("Feature shape:", X.shape)

    # -----------------------------------------------------
    # VERIFY LABELS
    # -----------------------------------------------------

    print("\nVerifying target labels...")

    for index, row in enumerate(
        validation_df.itertuples(index=False)
    ):

        actual_move = chess.Move.from_uci(
            row.target_move_uci
        )

        expected_id = original_move_id(actual_move)

        if expected_id != int(y[index]):
            raise ValueError(
                f"Target label mismatch at row {index}"
            )

    print("Target verification: PASSED")

    # -----------------------------------------------------
    # LOAD MODEL
    # -----------------------------------------------------

    print("\nLoading History CNN...")

    model = create_history_model(
        device=device,
        num_move_classes=num_classes
    )

    checkpoint = load_checkpoint(
        CHECKPOINT_FILE,
        device
    )

    model.load_state_dict(
        get_state_dict(checkpoint)
    )

    model.to(device)
    model.eval()

    print("History CNN loaded successfully.")

    # -----------------------------------------------------
    # GENERATE PREDICTIONS
    # -----------------------------------------------------

    print("\nGenerating predictions...")

    logits_batches = []

    with torch.no_grad():

        for start in range(0, len(X), BATCH_SIZE):

            end = min(start + BATCH_SIZE, len(X))

            batch = torch.from_numpy(
                X[start:end].astype(np.float32)
            ).to(device)

            logits = model(batch)

            logits_batches.append(
                logits.cpu().numpy()
            )

            print(
                f"\rProcessed: {end}/{len(X)}",
                end=""
            )

    print()

    all_logits = np.concatenate(
        logits_batches,
        axis=0
    )

    if all_logits.shape != (len(X), num_classes):
        raise ValueError("Unexpected model output shape")

    # -----------------------------------------------------
    # CREATE STATISTICS GROUPS
    # -----------------------------------------------------

    color_stats = defaultdict(create_stats)
    piece_stats = defaultdict(create_stats)
    phase_stats = defaultdict(create_stats)
    frequency_stats = defaultdict(create_stats)

    piece_frequency_stats = defaultdict(
        lambda: defaultdict(create_stats)
    )

    phase_frequency_stats = defaultdict(
        lambda: defaultdict(create_stats)
    )

    phase_piece_stats = defaultdict(
        lambda: defaultdict(create_stats)
    )

    overall = create_stats()

    # -----------------------------------------------------
    # ANALYZE EVERY POSITION
    # -----------------------------------------------------

    print("\nAnalyzing all validation positions...")

    for index, row in enumerate(
        validation_df.itertuples(index=False)
    ):

        board = chess.Board(row.fen)

        if not board.is_valid():
            raise ValueError(
                f"Invalid board at validation row {index}"
            )

        target_move = chess.Move.from_uci(
            row.target_move_uci
        )

        if not board.is_legal(target_move):
            raise ValueError(
                f"Illegal target move at row {index}"
            )

        legal_moves = list(board.legal_moves)

        if not legal_moves:
            raise ValueError(
                f"No legal moves at validation row {index}"
            )

        # -------------------------------------------------
        # GROUP INFORMATION
        # -------------------------------------------------

        color = (
            "white"
            if board.turn == chess.WHITE
            else "black"
        )

        piece = board.piece_at(
            target_move.from_square
        )

        piece_name = (
            chess.piece_name(piece.piece_type)
            if piece is not None
            else "unknown"
        )

        phase = get_game_phase(board)

        frequency = move_counts.get(
            row.target_move_uci,
            0
        )

        frequency_group = get_frequency_category(
            frequency
        )

        # -------------------------------------------------
        # TARGET CLASS
        # -------------------------------------------------

        target_original_id = int(y[index])

        target_compact = original_to_compact.get(
            target_original_id
        )

        if target_compact is None:

            update_stats(
                overall, False, False, False, unseen=True
            )

            update_stats(
                color_stats[color],
                False, False, False, unseen=True
            )

            update_stats(
                piece_stats[piece_name],
                False, False, False, unseen=True
            )

            update_stats(
                phase_stats[phase],
                False, False, False, unseen=True
            )

            update_stats(
                frequency_stats[frequency_group],
                False, False, False, unseen=True
            )

            update_stats(
                piece_frequency_stats[piece_name][frequency_group],
                False, False, False, unseen=True
            )

            update_stats(
                phase_frequency_stats[phase][frequency_group],
                False, False, False, unseen=True
            )

            update_stats(
                phase_piece_stats[phase][piece_name],
                False, False, False, unseen=True
            )

            continue

        # -------------------------------------------------
        # LEGAL MOVE FILTERING
        # -------------------------------------------------

        legal_classes = []

        for move in legal_moves:

            move_id = original_move_id(move)

            compact_id = original_to_compact.get(
                move_id
            )

            if compact_id is not None:
                legal_classes.append(compact_id)

        if target_compact not in legal_classes:
            raise ValueError(
                f"Target class is not among legal classes "
                f"at row {index}"
            )

        # -------------------------------------------------
        # RANK LEGAL MOVES
        # -------------------------------------------------

        scores = all_logits[index, legal_classes]

        ranked_indices = np.argsort(scores)[::-1]

        ranked_classes = [
            legal_classes[position]
            for position in ranked_indices
        ]

        top1 = ranked_classes[0] == target_compact

        top3 = target_compact in ranked_classes[:3]

        top5 = target_compact in ranked_classes[:5]

        # -------------------------------------------------
        # UPDATE STATISTICS
        # -------------------------------------------------

        update_stats(overall, top1, top3, top5)

        update_stats(
            color_stats[color],
            top1, top3, top5
        )

        update_stats(
            piece_stats[piece_name],
            top1, top3, top5
        )

        update_stats(
            phase_stats[phase],
            top1, top3, top5
        )

        update_stats(
            frequency_stats[frequency_group],
            top1, top3, top5
        )

        update_stats(
            piece_frequency_stats[piece_name][frequency_group],
            top1, top3, top5
        )

        update_stats(
            phase_frequency_stats[phase][frequency_group],
            top1, top3, top5
        )

        update_stats(
            phase_piece_stats[phase][piece_name],
            top1, top3, top5
        )

        if (index + 1) % 1000 == 0:
            print(
                f"Analyzed: {index + 1}/{len(validation_df)}"
            )

    # -----------------------------------------------------
    # BUILD REPORT
    # -----------------------------------------------------

    report = {
        "project": "Dare2Mate",
        "analysis": "Detailed History CNN error patterns",

        "checkpoint": str(
            CHECKPOINT_FILE.relative_to(ROOT_DIR)
        ),

        "dataset": {
            "validation_positions": len(validation_df),
            "unique_games": int(
                validation_df["game_number"].nunique()
            ),
            "training_move_classes": num_classes,
        },

        "overall": format_stats(overall),

        "accuracy_by_color": format_group_stats(
            color_stats
        ),

        "accuracy_by_piece": format_group_stats(
            piece_stats
        ),

        "accuracy_by_game_phase": format_group_stats(
            phase_stats
        ),

        "accuracy_by_move_frequency": format_group_stats(
            frequency_stats
        ),

        "piece_type_by_move_frequency": format_nested_stats(
            piece_frequency_stats
        ),

        "game_phase_by_move_frequency": format_nested_stats(
            phase_frequency_stats
        ),

        "game_phase_by_piece_type": format_nested_stats(
            phase_piece_stats
        ),

        "notes": [
            "Only the validation dataset was used.",
            "Training move counts were used to classify move frequency.",
            "Only legal moves were considered for prediction ranking.",
            "Unseen target moves count as incorrect.",
            "No Stockfish predictions or labels were used.",
            "Game phases use approximate material-based grouping.",
            "No model training or checkpoint modification was performed."
        ]
    }

    # -----------------------------------------------------
    # SAVE REPORT
    # -----------------------------------------------------

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4
        )

    # -----------------------------------------------------
    # DISPLAY RESULTS
    # -----------------------------------------------------

    print("\n" + "=" * 75)
    print("DETAILED ERROR PATTERN RESULTS")
    print("=" * 75)

    print("\nOVERALL")

    print(
        json.dumps(
            report["overall"],
            indent=4
        )
    )

    print("\nPIECE TYPE VS MOVE FREQUENCY")

    for piece_name, groups in report[
        "piece_type_by_move_frequency"
    ].items():

        print(f"\n{piece_name.upper()}")

        for frequency_name, result in groups.items():

            print(
                f"  {frequency_name:15} "
                f"Top-1: {result['top1_accuracy_percent']:6.2f}% "
                f"Top-5: {result['top5_accuracy_percent']:6.2f}% "
                f"Samples: {result['positions']}"
            )

    print("\nGAME PHASE VS MOVE FREQUENCY")

    for phase_name, groups in report[
        "game_phase_by_move_frequency"
    ].items():

        print(f"\n{phase_name.upper()}")

        for frequency_name, result in groups.items():

            print(
                f"  {frequency_name:15} "
                f"Top-1: {result['top1_accuracy_percent']:6.2f}% "
                f"Top-5: {result['top5_accuracy_percent']:6.2f}% "
                f"Samples: {result['positions']}"
            )

    print("\nGAME PHASE VS PIECE TYPE")

    for phase_name, groups in report[
        "game_phase_by_piece_type"
    ].items():

        print(f"\n{phase_name.upper()}")

        for piece_name, result in groups.items():

            print(
                f"  {piece_name:12} "
                f"Top-1: {result['top1_accuracy_percent']:6.2f}% "
                f"Top-5: {result['top5_accuracy_percent']:6.2f}% "
                f"Samples: {result['positions']}"
            )

    print("\nReport saved to:")
    print(OUTPUT_FILE)

    print("\n" + "=" * 75)
    print("DETAILED ERROR PATTERN ANALYSIS COMPLETED")
    print("=" * 75)


if __name__ == "__main__":
    main()
