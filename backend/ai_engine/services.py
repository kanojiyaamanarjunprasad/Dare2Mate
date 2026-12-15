
"""
Dare2Mate - AI Engine Services

Connects the Django game backend to the selected
History CNN Fine-tuning Experiment 1 Recovery model.

The trained model and prediction logic remain in:
    ai/evaluation/predict_move.py
"""

import sys
from functools import lru_cache
from pathlib import Path

import chess


# ---------------------------------------------------------
# PROJECT PATH
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# ---------------------------------------------------------
# SELECTED MODEL
# ---------------------------------------------------------

CHECKPOINT_PATH = (
    PROJECT_ROOT
    / "ai"
    / "training"
    / "checkpoints"
    / "best_model_history_finetune_exp1_recovery.pth"
)

MAPPING_PATH = (
    PROJECT_ROOT
    / "ai"
    / "training"
    / "move_class_mapping.json"
)


# ---------------------------------------------------------
# IMPORT EXISTING PREDICTION FUNCTIONS
# ---------------------------------------------------------

from ai.evaluation.predict_move import (
    load_move_mapping,
    load_trained_model,
    predict_moves,
)


# ---------------------------------------------------------
# LOAD MODEL AND MAPPING ONCE
# ---------------------------------------------------------

@lru_cache(maxsize=1)
def _load_ai_resources():
    """
    Load the selected model and move mapping once.

    The cached resources are reused for subsequent games
    and predictions.
    """

    if not CHECKPOINT_PATH.is_file():
        raise FileNotFoundError(
            f"Selected AI checkpoint not found: {CHECKPOINT_PATH}"
        )

    if not MAPPING_PATH.is_file():
        raise FileNotFoundError(
            f"Move class mapping not found: {MAPPING_PATH}"
        )

    original_to_compact, compact_to_original = (
        load_move_mapping()
    )

    number_of_classes = len(compact_to_original)

    model = load_trained_model(number_of_classes)

    return (
        model,
        original_to_compact,
        compact_to_original,
    )


# ---------------------------------------------------------
# PARSE MOVE HISTORY
# ---------------------------------------------------------

def _parse_history(history_uci):
    """
    Convert UCI history into python-chess Move objects.

    The History CNN uses the previous four half-moves.
    """

    if history_uci is None:
        history_uci = []

    if not isinstance(history_uci, (list, tuple)):
        raise ValueError(
            "history_uci must be a list or tuple of UCI moves."
        )

    if len(history_uci) > 4:
        history_uci = history_uci[-4:]

    previous_moves = []

    for uci in history_uci:

        if not isinstance(uci, str):
            raise ValueError(
                "Every history move must be a UCI string."
            )

        try:
            move = chess.Move.from_uci(uci)
        except ValueError as error:
            raise ValueError(
                f"Invalid UCI history move: {uci}"
            ) from error

        if move == chess.Move.null():
            raise ValueError(
                "Null moves are not supported in history."
            )

        previous_moves.append(move)

    return previous_moves


# ---------------------------------------------------------
# GET MOVE PREDICTIONS
# ---------------------------------------------------------

def get_move_predictions(
    fen,
    history_uci=None,
    top_k=5,
):
    """
    Return legal move predictions from the selected
    Dare2Mate History CNN model.

    Parameters:
        fen:
            Current chess position in FEN format.

        history_uci:
            Previous half-moves in chronological UCI order.
            Only the latest four are used.

        top_k:
            Maximum number of predictions to return.

    Returns:
        {
            "predictions": [
                {
                    "uci": "e2e4",
                    "san": "e4",
                    "score": 0.25
                }
            ]
        }
    """

    if not isinstance(fen, str) or not fen.strip():
        raise ValueError(
            "A valid FEN position is required."
        )

    if not isinstance(top_k, int) or top_k < 1:
        raise ValueError(
            "top_k must be a positive integer."
        )

    # Reconstruct the current board.
    try:
        board = chess.Board(fen)
    except ValueError as error:
        raise ValueError(
            "The supplied FEN is invalid."
        ) from error

    if not board.is_valid():
        raise ValueError(
            "The supplied FEN represents an invalid chess position."
        )

    # Parse the previous four half-moves.
    previous_moves = _parse_history(history_uci)

    # Load the selected model and mapping.
    (
        model,
        original_to_compact,
        compact_to_original,
    ) = _load_ai_resources()

    # Predict only legal moves.
    predictions = predict_moves(
        board=board,
        previous_moves=previous_moves,
        model=model,
        original_to_compact=original_to_compact,
        top_k=top_k,
    )

    # Format the response expected by games/views.py.
    formatted_predictions = []

    for prediction in predictions:

        formatted_predictions.append({
            "uci": prediction["uci"],
            "san": prediction["san"],
            "score": float(prediction["score"]),
        })

    return {
        "predictions": formatted_predictions,
    }


# ---------------------------------------------------------
# MODEL STATUS
# ---------------------------------------------------------

def get_model_status():
    """
    Return information about the configured AI model.

    This checks file availability without loading the
    model weights.
    """

    checkpoint_exists = CHECKPOINT_PATH.is_file()
    mapping_exists = MAPPING_PATH.is_file()

    return {
        "model_name": (
            "History CNN Fine-tuning Experiment 1 Recovery"
        ),
        "checkpoint": CHECKPOINT_PATH.name,
        "checkpoint_exists": checkpoint_exists,
        "mapping_exists": mapping_exists,
        "loaded": _load_ai_resources.cache_info().currsize > 0,
        "ready": checkpoint_exists and mapping_exists,
        "device": (
            "CUDA or CPU selected by the prediction module"
        ),
    }
