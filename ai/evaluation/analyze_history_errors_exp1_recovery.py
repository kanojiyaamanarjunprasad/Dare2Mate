
import json
import sys
from pathlib import Path
from collections import Counter, defaultdict

import chess
import numpy as np
import pandas as pd
import torch

# ---------------------------------------------------------
# PROJECT PATHS
# ---------------------------------------------------------

ROOT_DIR = Path(__file__).resolve().parents[2]

VALIDATION_CSV = ROOT_DIR / "ai/dataset/processed/validation.csv"
TRAIN_CSV = ROOT_DIR / "ai/dataset/processed/train.csv"

HISTORY_FEATURES = (
    ROOT_DIR / "ai/dataset/features/validation_history_features.npz"
)

MOVE_MAPPING = ROOT_DIR / "ai/training/move_class_mapping.json"

CHECKPOINT = (
    ROOT_DIR / "ai/training/checkpoints/best_model_history_finetune_exp1_recovery.pth"
)

OUTPUT_REPORT = (
    ROOT_DIR / "ai/evaluation/history_cnn_error_analysis_exp1_recovery.json"
)

BATCH_SIZE = 64
MAX_ERROR_EXAMPLES = 100

# ---------------------------------------------------------
# IMPORT PROJECT MODEL
# ---------------------------------------------------------

sys.path.insert(0, str(ROOT_DIR))

from ai.models.chess_history_cnn import create_history_model


# ---------------------------------------------------------
# HELPER FUNCTIONS
# ---------------------------------------------------------

def original_move_id(move):
    """Convert a chess move into its original move ID."""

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


def frequency_category(count):
    if count <= 5:
        return "rare"

    if count <= 10:
        return "uncommon"

    if count <= 50:
        return "regular"

    if count <= 100:
        return "frequent"

    return "very_frequent"


def get_piece_name(piece):
    if piece is None:
        return "unknown"

    return chess.piece_name(piece.piece_type)


def get_game_phase(board):
    """
    Approximate game phase using remaining material.

    This is a simple analytical grouping, not an official
    chess game-phase classification.
    """

    material_values = {
        chess.PAWN: 1,
        chess.KNIGHT: 3,
        chess.BISHOP: 3,
        chess.ROOK: 5,
        chess.QUEEN: 9,
    }

    material = 0

    for piece_type, value in material_values.items():
        material += (
            len(board.pieces(piece_type, chess.WHITE))
            + len(board.pieces(piece_type, chess.BLACK))
        ) * value

    if material > 45:
        return "opening"

    if material > 20:
        return "middlegame"

    return "endgame"


def load_checkpoint_file(path, device):
    try:
        return torch.load(
            path,
            map_location=device,
            weights_only=False
        )
    except TypeError:
        return torch.load(path, map_location=device)


def extract_state_dict(checkpoint):
    if isinstance(checkpoint, dict):
        for key in (
            "model_state_dict",
            "state_dict",
            "model_state",
        ):
            if key in checkpoint:
                return checkpoint[key]

    return checkpoint


def update_group(stats, group, correct):
    stats[group]["total"] += 1

    if correct:
        stats[group]["correct"] += 1


def calculate_group_results(stats):
    results = {}

    for group, values in stats.items():
        total = values["total"]
        correct = values["correct"]

        results[group] = {
            "total": total,
            "correct": correct,
            "accuracy_percent": (
                round(correct / total * 100, 2)
                if total else 0
            )
        }

    return results


def get_color(value, board):
    value = str(value).strip().lower()

    if value in ("white", "w", "1"):
        return "white"

    if value in ("black", "b", "0"):
        return "black"

    return "white" if board.turn == chess.WHITE else "black"


# ---------------------------------------------------------
# MAIN ANALYSIS
# ---------------------------------------------------------

def main():

    print("\n" + "=" * 75)
    print("DARE2MATE - HISTORY CNN ERROR ANALYSIS")
    print("=" * 75)

    device = torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )

    print("Selected device:", device)

    # -----------------------------------------------------
    # CHECK FILES
    # -----------------------------------------------------

    required_files = [
        VALIDATION_CSV,
        TRAIN_CSV,
        HISTORY_FEATURES,
        MOVE_MAPPING,
        CHECKPOINT,
    ]

    for file_path in required_files:
        if not file_path.exists():
            raise FileNotFoundError(
                f"Required file not found: {file_path}"
            )

    # -----------------------------------------------------
    # LOAD MAPPING
    # -----------------------------------------------------

    print("\nLoading move class mapping...")

    with open(MOVE_MAPPING, "r", encoding="utf-8") as file:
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

    print("\nLoading validation CSV...")

    validation_df = pd.read_csv(VALIDATION_CSV)

    print("Validation samples:", len(validation_df))

    print("\nLoading training CSV for move frequencies...")

    train_df = pd.read_csv(TRAIN_CSV)

    train_move_counts = Counter(
        train_df["target_move_uci"].astype(str)
    )

    # -----------------------------------------------------
    # LOAD FEATURES
    # -----------------------------------------------------

    print("\nLoading history features...")

    feature_data = np.load(HISTORY_FEATURES)

    X = feature_data["X"]
    y = feature_data["y"]

    feature_games = feature_data["game_number"]

    if len(X) != len(validation_df):
        raise ValueError("Validation feature count mismatch")

    if len(y) != len(validation_df):
        raise ValueError("Validation label count mismatch")

    if not np.array_equal(
        feature_games,
        validation_df["game_number"].to_numpy()
    ):
        raise ValueError("Game ordering mismatch")

    print("Feature shape:", X.shape)
    print("Label shape:", y.shape)

    # -----------------------------------------------------
    # VERIFY TARGET LABELS
    # -----------------------------------------------------

    print("\nVerifying target labels...")

    represented_targets = 0
    unseen_targets = 0

    for index, row in enumerate(
        validation_df.itertuples(index=False)
    ):

        move = chess.Move.from_uci(row.target_move_uci)

        original_id = original_move_id(move)

        if original_id != int(y[index]):
            raise ValueError(
                f"Target mismatch at validation row {index}"
            )

        if original_id in original_to_compact:
            represented_targets += 1
        else:
            unseen_targets += 1

    print("Target verification: PASSED")
    print("Represented targets:", represented_targets)
    print("Unseen targets:", unseen_targets)

    # -----------------------------------------------------
    # LOAD HISTORY CNN
    # -----------------------------------------------------

    print("\nLoading History CNN...")

    model = create_history_model(
        device=device,
        num_move_classes=num_classes
    )

    checkpoint = load_checkpoint_file(CHECKPOINT, device)

    state_dict = extract_state_dict(checkpoint)

    model.load_state_dict(state_dict)

    model.to(device)
    model.eval()

    best_epoch = None
    best_val_loss = None

    if isinstance(checkpoint, dict):
        best_epoch = checkpoint.get("epoch")
        best_val_loss = checkpoint.get("best_val_loss")

    print("Checkpoint loaded successfully.")

    if best_epoch is not None:
        print("Checkpoint epoch:", best_epoch)

    if best_val_loss is not None:
        print("Best validation loss:", best_val_loss)

    # -----------------------------------------------------
    # GENERATE PREDICTIONS
    # -----------------------------------------------------

    print("\nGenerating History CNN predictions...")

    all_logits = []

    with torch.no_grad():

        for start in range(0, len(X), BATCH_SIZE):

            end = min(start + BATCH_SIZE, len(X))

            batch = torch.from_numpy(
                X[start:end].astype(np.float32)
            ).to(device)

            logits = model(batch)

            all_logits.append(
                logits.cpu().numpy()
            )

            print(
                f"\rProcessed: {end}/{len(X)}",
                end=""
            )

    print()

    all_logits = np.concatenate(all_logits, axis=0)

    if all_logits.shape != (len(X), num_classes):
        raise ValueError(
            "Model output shape does not match expected classes"
        )

    # -----------------------------------------------------
    # ANALYSIS COUNTERS
    # -----------------------------------------------------

    total_positions = len(validation_df)

    correct_top1 = 0
    correct_top3 = 0
    correct_top5 = 0

    represented_count = 0
    legal_position_count = 0

    color_stats = defaultdict(
        lambda: {"total": 0, "correct": 0}
    )

    frequency_stats = defaultdict(
        lambda: {"total": 0, "correct": 0}
    )

    piece_stats = defaultdict(
        lambda: {"total": 0, "correct": 0}
    )

    phase_stats = defaultdict(
        lambda: {"total": 0, "correct": 0}
    )

    errors = []

    # -----------------------------------------------------
    # LEGAL-MOVE EVALUATION AND ERROR ANALYSIS
    # -----------------------------------------------------

    print("\nAnalyzing predictions...")

    for index, row in enumerate(
        validation_df.itertuples(index=False)
    ):

        board = chess.Board(row.fen)

        target_move = chess.Move.from_uci(
            row.target_move_uci
        )

        if not board.is_valid():
            continue

        legal_moves = list(board.legal_moves)

        if not legal_moves:
            continue

        legal_position_count += 1

        target_original_id = int(y[index])

        target_compact = original_to_compact.get(
            target_original_id
        )

        # Map legal moves to compact model classes.
        legal_classes = []

        for move in legal_moves:

            move_id = original_move_id(move)

            compact_id = original_to_compact.get(move_id)

            if compact_id is not None:
                legal_classes.append(compact_id)

        # -------------------------------------------------
        # DETERMINE GROUPS
        # -------------------------------------------------

        color = get_color(row.player_color, board)

        piece = board.piece_at(target_move.from_square)

        piece_name = get_piece_name(piece)

        phase = get_game_phase(board)

        frequency = train_move_counts.get(
            row.target_move_uci, 0
        )

        frequency_group = frequency_category(frequency)

        # -------------------------------------------------
        # UNSEEN TARGET
        # -------------------------------------------------

        if target_compact is None:

            update_group(color_stats, color, False)
            update_group(frequency_stats, frequency_group, False)
            update_group(piece_stats, piece_name, False)
            update_group(phase_stats, phase, False)

            if len(errors) < MAX_ERROR_EXAMPLES:
                errors.append({
                    "row": index,
                    "game_number": int(row.game_number),
                    "move_number": int(row.move_number),
                    "color": color,
                    "actual_move": row.target_move_uci,
                    "predicted_move": None,
                    "reason": "Target move not represented in model classes"
                })

            continue

        represented_count += 1

        if target_compact not in legal_classes:
            raise ValueError(
                f"Target move is not represented among legal moves "
                f"at row {index}"
            )

        # -------------------------------------------------
        # RANK LEGAL PREDICTIONS
        # -------------------------------------------------

        logits = all_logits[index]

        legal_scores = np.array(
            [logits[class_id] for class_id in legal_classes]
        )

        order = np.argsort(legal_scores)[::-1]

        ranked_classes = [
            legal_classes[position]
            for position in order
        ]

        top_classes = ranked_classes[:5]

        # Decode top prediction.
        predicted_original_id = compact_to_original[
            top_classes[0]
        ]

        from_square = (predicted_original_id // 5) // 64
        remainder = (predicted_original_id // 5) % 64
        to_square = remainder
        promotion_index = predicted_original_id % 5

        promotion_map = {
            0: None,
            1: chess.QUEEN,
            2: chess.ROOK,
            3: chess.BISHOP,
            4: chess.KNIGHT,
        }

        predicted_move = chess.Move(
            from_square,
            to_square,
            promotion=promotion_map[promotion_index]
        )

        predicted_uci = predicted_move.uci()

        # -------------------------------------------------
        # CALCULATE ACCURACY
        # -------------------------------------------------

        is_top1 = (
            len(top_classes) >= 1
            and top_classes[0] == target_compact
        )

        is_top3 = target_compact in top_classes[:3]

        is_top5 = target_compact in top_classes[:5]

        if is_top1:
            correct_top1 += 1

        if is_top3:
            correct_top3 += 1

        if is_top5:
            correct_top5 += 1

        update_group(color_stats, color, is_top1)
        update_group(
            frequency_stats,
            frequency_group,
            is_top1
        )
        update_group(piece_stats, piece_name, is_top1)
        update_group(phase_stats, phase, is_top1)

        # -------------------------------------------------
        # SAVE WRONG PREDICTIONS
        # -------------------------------------------------

        if not is_top1 and len(errors) < MAX_ERROR_EXAMPLES:

            top_five = []

            for class_id in top_classes:

                original_id = compact_to_original[class_id]

                from_sq = (original_id // 5) // 64
                to_sq = (original_id // 5) % 64
                promotion = original_id % 5

                move = chess.Move(
                    from_sq,
                    to_sq,
                    promotion=promotion_map[promotion]
                )

                top_five.append(move.uci())

            errors.append({
                "row": index,
                "game_number": int(row.game_number),
                "move_number": int(row.move_number),
                "color": color,
                "phase": phase,
                "piece_type": piece_name,
                "frequency_category": frequency_group,
                "actual_move": row.target_move_uci,
                "predicted_move": predicted_uci,
                "top_5_predictions": top_five,
                "top_1_correct": False,
                "top_3_correct": is_top3,
                "top_5_correct": is_top5
            })

        if (index + 1) % 1000 == 0:
            print(
                f"Analyzed: {index + 1}/{total_positions}"
            )

    # -----------------------------------------------------
    # BUILD FINAL REPORT
    # -----------------------------------------------------

    top1_accuracy = correct_top1 / total_positions * 100
    top3_accuracy = correct_top3 / total_positions * 100
    top5_accuracy = correct_top5 / total_positions * 100

    represented_top1 = (
        correct_top1 / represented_count * 100
        if represented_count else 0
    )

    report = {
        "project": "Dare2Mate",
        "analysis": "History CNN validation error analysis",

        "checkpoint": str(
            CHECKPOINT.relative_to(ROOT_DIR)
        ),

        "device": str(device),

        "dataset": {
            "total_positions": total_positions,
            "represented_targets": represented_count,
            "unseen_targets": unseen_targets,
            "legal_positions": legal_position_count,
            "target_coverage_percent": round(
                represented_count / total_positions * 100, 2
            ),
        },

        "overall_accuracy": {
            "top_1_percent": round(top1_accuracy, 2),
            "top_1_represented_percent": round(
                represented_top1, 2
            ),
            "top_3_percent": round(top3_accuracy, 2),
            "top_5_percent": round(top5_accuracy, 2),
        },

        "accuracy_by_color": calculate_group_results(
            color_stats
        ),

        "accuracy_by_move_frequency": calculate_group_results(
            frequency_stats
        ),

        "accuracy_by_piece_type": calculate_group_results(
            piece_stats
        ),

        "accuracy_by_game_phase": calculate_group_results(
            phase_stats
        ),

        "wrong_prediction_examples": errors,

        "error_examples_saved": len(errors),

        "notes": [
            "Only validation data was analyzed.",
            "Opponent moves were not used as target labels.",
            "Legal move filtering was applied.",
            "No Stockfish predictions or labels were used.",
            "Game phase is an approximate material-based grouping.",
            "Unseen target moves count as incorrect in overall accuracy.",
            "Only the first 100 wrong prediction examples are saved."
        ]
    }

    # -----------------------------------------------------
    # SAVE REPORT
    # -----------------------------------------------------

    OUTPUT_REPORT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        OUTPUT_REPORT,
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
    print("HISTORY CNN ERROR ANALYSIS RESULTS")
    print("=" * 75)

    print("\nOVERALL ACCURACY")

    print(f"Top-1: {top1_accuracy:.2f}%")
    print(f"Top-3: {top3_accuracy:.2f}%")
    print(f"Top-5: {top5_accuracy:.2f}%")

    print("\nACCURACY BY COLOR")

    for group, result in calculate_group_results(
        color_stats
    ).items():

        print(
            f"{group:12} "
            f"{result['accuracy_percent']:7.2f}% "
            f"({result['correct']}/{result['total']})"
        )

    print("\nACCURACY BY MOVE FREQUENCY")

    for group, result in calculate_group_results(
        frequency_stats
    ).items():

        print(
            f"{group:15} "
            f"{result['accuracy_percent']:7.2f}% "
            f"({result['correct']}/{result['total']})"
        )

    print("\nACCURACY BY PIECE TYPE")

    for group, result in calculate_group_results(
        piece_stats
    ).items():

        print(
            f"{group:12} "
            f"{result['accuracy_percent']:7.2f}% "
            f"({result['correct']}/{result['total']})"
        )

    print("\nACCURACY BY GAME PHASE")

    for group, result in calculate_group_results(
        phase_stats
    ).items():

        print(
            f"{group:12} "
            f"{result['accuracy_percent']:7.2f}% "
            f"({result['correct']}/{result['total']})"
        )

    print("\nWrong prediction examples saved:", len(errors))

    print("\nReport saved to:")
    print(OUTPUT_REPORT)

    print("\n" + "=" * 75)
    print("ERROR ANALYSIS COMPLETED")
    print("=" * 75)


if __name__ == "__main__":
    main()

