
import sys
import csv
import json
from pathlib import Path

import chess
import numpy as np
import pandas as pd
import torch

# ---------------------------------------------------------
# PROJECT PATHS
# ---------------------------------------------------------

ROOT_DIR = Path(__file__).resolve().parents[2]

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ai.evaluation import predict_move


TEST_CSV = ROOT_DIR / "ai/dataset/processed/test.csv"

TEST_FEATURES = (
    ROOT_DIR / "ai/dataset/features/test_history_features.npz"
)

MOVE_MAPPING = ROOT_DIR / "ai/training/move_class_mapping.json"

CHECKPOINT = (
    ROOT_DIR
    / "ai/training/checkpoints"
    / "best_model_history_finetune_exp1_recovery.pth"
)

OUTPUT_DIR = ROOT_DIR / "ai/evaluation"

OUTPUT_CSV = (
    OUTPUT_DIR / "heldout_tactical_prediction_comparison.csv"
)

OUTPUT_JSON = (
    OUTPUT_DIR / "heldout_tactical_prediction_summary.json"
)

BATCH_SIZE = 64
HIGH_RISK_THRESHOLD = 3.0


# ---------------------------------------------------------
# LOAD AND VERIFY DATA
# ---------------------------------------------------------

def load_test_data():

    required_files = [
        TEST_CSV,
        TEST_FEATURES,
        MOVE_MAPPING,
        CHECKPOINT
    ]

    for path in required_files:
        if not path.exists():
            raise FileNotFoundError(
                f"Required file not found: {path}"
            )

    print("\nLoading held-out test CSV...")

    df = pd.read_csv(TEST_CSV)

    print("Test rows:", len(df))

    print("\nLoading precomputed history features...")

    feature_data = np.load(TEST_FEATURES)

    X = feature_data["X"]
    y = feature_data["y"]
    feature_games = feature_data["game_number"]

    print("Feature shape:", X.shape)
    print("Label shape:", y.shape)

    if X.ndim != 4 or X.shape[1:] != (26, 8, 8):
        raise ValueError(
            f"Unexpected feature shape: {X.shape}"
        )

    if len(X) != len(df):
        raise ValueError(
            "Feature count does not match test CSV."
        )

    if len(y) != len(df):
        raise ValueError(
            "Label count does not match test CSV."
        )

    if not np.array_equal(
        feature_games,
        df["game_number"].to_numpy()
    ):
        raise ValueError(
            "Game ordering mismatch between features and test CSV."
        )

    print("Feature and CSV ordering: VERIFIED")

    return df, X, y


# ---------------------------------------------------------
# LOAD MODEL AND MOVE MAPPING
# ---------------------------------------------------------

def load_model_and_mapping():

    print("\nLoading move mapping...")

    original_to_compact, compact_to_original = (
        predict_move.load_move_mapping()
    )

    print("Move classes:", len(compact_to_original))

    print("\nLoading selected History CNN checkpoint...")

    if predict_move.CHECKPOINT_PATH.resolve() != CHECKPOINT.resolve():
        raise ValueError(
            "The active prediction checkpoint does not match "
            "the expected Experiment 1 Recovery checkpoint."
        )

    model = predict_move.load_trained_model(
        len(compact_to_original)
    )

    print("\nCheckpoint verification: PASSED")
    print("Checkpoint:", CHECKPOINT.name)

    return model, original_to_compact, compact_to_original


# ---------------------------------------------------------
# GENERATE MODEL LOGITS
# ---------------------------------------------------------

def generate_logits(model, X, device):

    print("\nGenerating model predictions...")

    all_logits = []

    model.eval()

    with torch.no_grad():

        for start in range(0, len(X), BATCH_SIZE):

            end = min(start + BATCH_SIZE, len(X))

            batch = torch.from_numpy(
                X[start:end].astype(np.float32)
            ).to(device)

            logits = model(batch)

            all_logits.append(
                logits.detach().cpu().numpy()
            )

            print(
                f"\rProcessed features: {end}/{len(X)}",
                end=""
            )

    print()

    all_logits = np.concatenate(
        all_logits,
        axis=0
    )

    if all_logits.shape[0] != len(X):
        raise ValueError(
            "Model prediction count does not match test data."
        )

    return all_logits


# ---------------------------------------------------------
# VERIFY LABELS
# ---------------------------------------------------------

def verify_target_labels(df, y):

    print("\nVerifying historical target labels...")

    for index, row in enumerate(
        df.itertuples(index=False)
    ):

        actual_move = chess.Move.from_uci(
            row.target_move_uci
        )

        encoded_target = predict_move.encode_move(
            actual_move
        )

        if encoded_target != int(y[index]):
            raise ValueError(
                f"Target label mismatch at row {index}: "
                f"{row.target_move_uci}"
            )

    print("All target labels verified.")


# ---------------------------------------------------------
# RANK LEGAL MOVES
# ---------------------------------------------------------

def rank_position(
    board,
    logits,
    original_to_compact
):

    log_probabilities = torch.log_softmax(
        torch.from_numpy(logits),
        dim=0
    ).numpy()

    original_ranked = []
    adjusted_ranked = []

    legal_moves = list(board.legal_moves)

    for move in legal_moves:

        original_id = predict_move.encode_move(move)

        compact_id = original_to_compact.get(
            original_id
        )

        if compact_id is None:
            continue

        if compact_id >= len(log_probabilities):
            continue

        # Original CNN log probability.
        style_log_probability = float(
            log_probabilities[compact_id]
        )

        # Same incremental risk function and penalty
        # used by the active prediction system.
        tactical_penalty, tactical_risk = (
            predict_move.calculate_tactical_penalty(
                board,
                move
            )
        )

        adjusted_log_score = (
            style_log_probability - tactical_penalty
        )

        original_ranked.append({
            "uci": move.uci(),
            "style_log_score": style_log_probability,
            "tactical_risk": float(tactical_risk)
        })

        adjusted_ranked.append({
            "uci": move.uci(),
            "adjusted_log_score": float(adjusted_log_score),
            "tactical_risk": float(tactical_risk)
        })

    original_ranked.sort(
        key=lambda item: item["style_log_score"],
        reverse=True
    )

    adjusted_ranked.sort(
        key=lambda item: item["adjusted_log_score"],
        reverse=True
    )

    return original_ranked, adjusted_ranked


# ---------------------------------------------------------
# TOP-K ACCURACY
# ---------------------------------------------------------

def is_in_top_k(ranked, actual_move, k):

    return any(
        item["uci"] == actual_move
        for item in ranked[:k]
    )


# ---------------------------------------------------------
# EVALUATE COMPLETE TEST SET
# ---------------------------------------------------------

def evaluate_test_set(
    df,
    X,
    y,
    all_logits,
    original_to_compact
):

    results = []

    total = len(df)
    skipped = 0

    print("\nEvaluating all held-out positions...")
    print("Tactical calculations may take some time.")

    for index, row in enumerate(
        df.itertuples(index=False)
    ):

        board = chess.Board(row.fen)

        actual_move = row.target_move_uci

        if not board.is_valid():
            skipped += 1
            continue

        actual_chess_move = chess.Move.from_uci(
            actual_move
        )

        if actual_chess_move not in board.legal_moves:
            skipped += 1
            continue

        original_ranked, adjusted_ranked = rank_position(
            board,
            all_logits[index],
            original_to_compact
        )

        if not original_ranked or not adjusted_ranked:
            skipped += 1
            continue

        target_original_id = int(y[index])

        target_compact = original_to_compact.get(
            target_original_id
        )

        target_represented = (
            target_compact is not None
            and actual_move in {
                item["uci"] for item in original_ranked
            }
        )

        original_best = original_ranked[0]
        adjusted_best = adjusted_ranked[0]

        original_top1 = is_in_top_k(
            original_ranked, actual_move, 1
        )

        original_top3 = is_in_top_k(
            original_ranked, actual_move, 3
        )

        original_top5 = is_in_top_k(
            original_ranked, actual_move, 5
        )

        adjusted_top1 = is_in_top_k(
            adjusted_ranked, actual_move, 1
        )

        adjusted_top3 = is_in_top_k(
            adjusted_ranked, actual_move, 3
        )

        adjusted_top5 = is_in_top_k(
            adjusted_ranked, actual_move, 5
        )

        results.append({

            "row": index,
            "game_number": int(row.game_number),
            "move_number": int(row.move_number),
            "player_color": row.player_color,
            "fen": row.fen,

            "actual_move": actual_move,
            "target_represented": target_represented,

            "original_top_move": original_best["uci"],
            "original_top1_correct": original_top1,
            "original_top3_correct": original_top3,
            "original_top5_correct": original_top5,

            "original_top5_moves": " ".join(
                item["uci"]
                for item in original_ranked[:5]
            ),

            "original_top_risk": (
                original_best["tactical_risk"]
            ),

            "adjusted_top_move": adjusted_best["uci"],
            "adjusted_top1_correct": adjusted_top1,
            "adjusted_top3_correct": adjusted_top3,
            "adjusted_top5_correct": adjusted_top5,

            "adjusted_top5_moves": " ".join(
                item["uci"]
                for item in adjusted_ranked[:5]
            ),

            "adjusted_top_risk": (
                adjusted_best["tactical_risk"]
            ),

            "move_changed": (
                original_best["uci"]
                != adjusted_best["uci"]
            ),

            "risk_reduced": (
                adjusted_best["tactical_risk"]
                < original_best["tactical_risk"]
            )
        })

        if (index + 1) % 100 == 0 or index + 1 == total:

            print(
                f"\rEvaluated: {index + 1}/{total} | "
                f"Successful: {len(results)}",
                end=""
            )

    print()

    return results, skipped


# ---------------------------------------------------------
# CALCULATE METRICS
# ---------------------------------------------------------

def calculate_accuracy(results, prefix):

    total = len(results)

    if total == 0:
        return {}

    metrics = {}

    for k in (1, 3, 5):

        correct = sum(
            bool(row[f"{prefix}_top{k}_correct"])
            for row in results
        )

        metrics[f"top_{k}_correct"] = correct

        metrics[f"top_{k}_percent"] = round(
            correct / total * 100,
            2
        )

    return metrics


def calculate_summary(results, total_positions, skipped):

    total = len(results)

    if total == 0:
        raise ValueError(
            "No positions were successfully evaluated."
        )

    represented = sum(
        bool(row["target_represented"])
        for row in results
    )

    original_accuracy = calculate_accuracy(
        results, "original"
    )

    adjusted_accuracy = calculate_accuracy(
        results, "adjusted"
    )

    original_risks = [
        row["original_top_risk"]
        for row in results
    ]

    adjusted_risks = [
        row["adjusted_top_risk"]
        for row in results
    ]

    original_mean = float(np.mean(original_risks))
    adjusted_mean = float(np.mean(adjusted_risks))

    original_high_risk = sum(
        risk >= HIGH_RISK_THRESHOLD
        for risk in original_risks
    )

    adjusted_high_risk = sum(
        risk >= HIGH_RISK_THRESHOLD
        for risk in adjusted_risks
    )

    changed = sum(
        bool(row["move_changed"])
        for row in results
    )

    risk_reduced = sum(
        bool(row["risk_reduced"])
        for row in results
    )

    accuracy_difference = {}

    for k in (1, 3, 5):

        key = f"top_{k}_percent"

        accuracy_difference[f"top_{k}"] = round(
            adjusted_accuracy[key]
            - original_accuracy[key],
            2
        )

    return {

        "project": "Dare2Mate",

        "experiment": (
            "Full held-out test set: original History CNN "
            "versus incremental tactical-risk adjustment"
        ),

        "checkpoint": str(
            CHECKPOINT.relative_to(ROOT_DIR)
        ),

        "dataset": {
            "test_csv": str(
                TEST_CSV.relative_to(ROOT_DIR)
            ),
            "history_features": str(
                TEST_FEATURES.relative_to(ROOT_DIR)
            ),
            "total_positions": total_positions,
            "evaluated_positions": total,
            "skipped_positions": skipped
        },

        "target_coverage": {
            "represented_targets": represented,
            "unrepresented_targets": total - represented,
            "coverage_percent": round(
                represented / total * 100,
                2
            )
        },

        "original_cnn_accuracy": original_accuracy,

        "adjusted_cnn_accuracy": adjusted_accuracy,

        "accuracy_difference_percentage_points": (
            accuracy_difference
        ),

        "incremental_tactical_risk": {

            "original_average": round(
                original_mean, 4
            ),

            "adjusted_average": round(
                adjusted_mean, 4
            ),

            "average_risk_reduction": round(
                original_mean - adjusted_mean,
                4
            ),

            "original_high_risk_positions": (
                original_high_risk
            ),

            "adjusted_high_risk_positions": (
                adjusted_high_risk
            ),

            "high_risk_threshold": HIGH_RISK_THRESHOLD
        },

        "ranking_changes": {
            "positions_where_top_move_changed": changed,
            "positions_where_risk_decreased": risk_reduced,
            "risk_weight": predict_move.TACTICAL_RISK_WEIGHT
        },

        "notes": [
            "All positions come from the held-out test CSV.",
            "Precomputed 26-channel history features were used.",
            "No history was reconstructed or zero-padded.",
            "Both rankings use the same Experiment 1 Recovery checkpoint.",
            "Original ranking uses CNN log probability.",
            "Adjusted ranking uses CNN log probability minus the existing tactical penalty.",
            "Only legal moves represented by model classes were ranked.",
            "Unrepresented target moves count as incorrect.",
            "Only the user's historical moves are target labels.",
            "Opponent moves are context only.",
            "Tactical risk is a limited one-reply material-risk estimate.",
            "This experiment does not measure objective chess strength."
        ]
    }


# ---------------------------------------------------------
# SAVE RESULTS
# ---------------------------------------------------------

def save_results(results, summary):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    if results:

        with open(
            OUTPUT_CSV,
            "w",
            newline="",
            encoding="utf-8"
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=list(results[0].keys())
            )

            writer.writeheader()
            writer.writerows(results)

    with open(
        OUTPUT_JSON,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            summary,
            file,
            indent=4
        )

    print("\nResults saved:")
    print(OUTPUT_CSV)
    print(OUTPUT_JSON)


# ---------------------------------------------------------
# DISPLAY SUMMARY
# ---------------------------------------------------------

def print_summary(summary):

    original = summary["original_cnn_accuracy"]
    adjusted = summary["adjusted_cnn_accuracy"]
    difference = (
        summary["accuracy_difference_percentage_points"]
    )

    print("\n" + "=" * 75)
    print("DARE2MATE - FULL HELD-OUT EVALUATION RESULTS")
    print("=" * 75)

    dataset = summary["dataset"]

    print("\nDATASET")

    print(
        "Total positions:",
        dataset["total_positions"]
    )

    print(
        "Evaluated positions:",
        dataset["evaluated_positions"]
    )

    print(
        "Skipped positions:",
        dataset["skipped_positions"]
    )

    print("\nTARGET COVERAGE")

    coverage = summary["target_coverage"]

    print(
        "Represented:",
        coverage["represented_targets"]
    )

    print(
        "Coverage:",
        coverage["coverage_percent"],
        "%"
    )

    print("\nTOP-K ACCURACY")

    print(
        f"{'Metric':<15}"
        f"{'Original CNN':<18}"
        f"{'Adjusted CNN':<18}"
        f"{'Difference':<15}"
    )

    print("-" * 66)

    for k in (1, 3, 5):

        key = f"top_{k}_percent"

        print(
            f"{f'TOP-{k}':<15}"
            f"{original[key]:<18.2f}"
            f"{adjusted[key]:<18.2f}"
            f"{difference[f'top_{k}']:+.2f} pp"
        )

    risk = summary["incremental_tactical_risk"]

    print("\nINCREMENTAL TACTICAL RISK")

    print(
        "Original average:",
        risk["original_average"]
    )

    print(
        "Adjusted average:",
        risk["adjusted_average"]
    )

    print(
        "Average risk reduction:",
        risk["average_risk_reduction"]
    )

    print(
        "Original high-risk positions:",
        risk["original_high_risk_positions"]
    )

    print(
        "Adjusted high-risk positions:",
        risk["adjusted_high_risk_positions"]
    )

    changes = summary["ranking_changes"]

    print("\nRANKING CHANGES")

    print(
        "Top moves changed:",
        changes["positions_where_top_move_changed"]
    )

    print(
        "Positions with reduced risk:",
        changes["positions_where_risk_decreased"]
    )

    print("\nCHECKPOINT:")
    print(summary["checkpoint"])

    print("=" * 75)


# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------

def main():

    print("=" * 75)
    print("DARE2MATE - FULL HELD-OUT TACTICAL EVALUATION")
    print("=" * 75)

    df, X, y = load_test_data()

    verify_target_labels(df, y)

    model, original_to_compact, compact_to_original = (
        load_model_and_mapping()
    )

    device = predict_move.DEVICE

    all_logits = generate_logits(
        model,
        X,
        device
    )

    if all_logits.shape[1] != len(compact_to_original):
        raise ValueError(
            "Model output classes do not match move mapping."
        )

    results, skipped = evaluate_test_set(
        df,
        X,
        y,
        all_logits,
        original_to_compact
    )

    if not results:
        raise RuntimeError(
            "No test positions were successfully evaluated."
        )

    summary = calculate_summary(
        results,
        len(df),
        skipped
    )

    save_results(
        results,
        summary
    )

    print_summary(summary)

    print("\nHeld-out evaluation completed successfully.")


if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        print("\nEvaluation cancelled by user.")

    except Exception as error:
        print(f"\nERROR: {error}")
        raise
