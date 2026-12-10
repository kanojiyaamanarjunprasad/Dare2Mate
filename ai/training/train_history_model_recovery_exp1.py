
import sys
import csv
import time
import torch
import torch.nn as nn

from pathlib import Path


# ==========================================================
# 1. PROJECT PATH CONFIGURATION
# ==========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


from ai.models.chess_history_cnn import create_history_model

from ai.training.history_dataset import (
    create_history_dataloaders
)

from ai.training.metrics import (
    TrainingMetrics,
    calculate_accuracy
)


# ==========================================================
# 2. EXPERIMENT CONFIGURATION
# ==========================================================

# Experiment 1: Fine-tune the selected History CNN.

RANDOM_SEED = 42

EPOCHS = 8

LEARNING_RATE = 0.0001

WEIGHT_DECAY = 0.0001

EARLY_STOPPING_PATIENCE = 3

UNSEEN_LABEL = -1

GRADIENT_CLIP_VALUE = 1.0

CHECKPOINT_DIR = (
    PROJECT_ROOT
    / "ai"
    / "training"
    / "checkpoints"
)

# Original selected model.
# This file is read only and will never be overwritten.

BASELINE_MODEL_PATH = (
    CHECKPOINT_DIR
    / "best_model_history.pth"
)

# Separate Experiment 1 checkpoint.

BEST_MODEL_PATH = (
    CHECKPOINT_DIR
    / "best_model_history_finetune_exp1_recovery.pth"
)

# Separate Experiment 1 training history.

HISTORY_PATH = (
    CHECKPOINT_DIR
    / "training_history_history_finetune_exp1_recovery.csv"
)


# ==========================================================
# 3. DEVICE CONFIGURATION
# ==========================================================

def get_device():

    if torch.cuda.is_available():

        device = torch.device("cuda")

    else:

        device = torch.device("cpu")

    print("\nDEVICE INFORMATION")
    print("-" * 60)

    print(f"Selected device: {device}")

    if device.type == "cuda":

        print(
            f"GPU: {torch.cuda.get_device_name(0)}"
        )

    else:

        print("Training will use CPU.")

    return device


# ==========================================================
# 4. LOAD BASELINE CHECKPOINT
# ==========================================================

def load_baseline_model(model, device):

    print("\nLOADING SELECTED HISTORY CNN")
    print("-" * 60)

    if not BASELINE_MODEL_PATH.exists():

        raise FileNotFoundError(
            "Selected History CNN checkpoint was not found:\n"
            f"{BASELINE_MODEL_PATH}"
        )

    checkpoint = torch.load(
        BASELINE_MODEL_PATH,
        map_location=device
    )

    if "model_state_dict" not in checkpoint:

        raise RuntimeError(
            "Invalid baseline checkpoint: "
            "model_state_dict is missing."
        )

    if checkpoint.get("input_channels") != 26:

        raise RuntimeError(
            "Baseline checkpoint is not a 26-channel "
            "History CNN."
        )

    if (
        checkpoint.get("number_of_move_classes")
        != model.num_move_classes
    ):

        raise RuntimeError(
            "Baseline checkpoint move-class count "
            "does not match the current dataset."
        )

    model.load_state_dict(
        checkpoint["model_state_dict"],
        strict=True
    )

    print(
        f"Baseline checkpoint: {BASELINE_MODEL_PATH}"
    )

    print(
        f"Original best epoch: {checkpoint.get('epoch')}"
    )

    print(
        "Original validation loss: "
        f"{checkpoint.get('validation_loss')}"
    )

    print(
        "Baseline weights loaded successfully."
    )

    print(
        "The original checkpoint will remain unchanged."
    )


# ==========================================================
# 5. TRAINING ONE EPOCH
# ==========================================================

def train_one_epoch(
    model,
    train_loader,
    optimizer,
    criterion,
    device,
    epoch
):

    model.train()

    metrics = TrainingMetrics()

    start_time = time.time()

    total_batches = len(train_loader)

    print(
        f"\nEpoch {epoch}: Training started"
    )

    print("-" * 60)

    for batch_index, (boards, labels) in enumerate(
        train_loader,
        start=1
    ):

        boards = boards.to(device)

        labels = labels.to(device)

        valid_count = (
            labels != UNSEEN_LABEL
        ).sum().item()

        if valid_count == 0:

            continue

        optimizer.zero_grad(
            set_to_none=True
        )

        # Forward propagation.
        logits = model(boards)

        # Only the user's actual moves are targets.
        loss = criterion(
            logits,
            labels
        )

        if not torch.isfinite(loss):

            raise RuntimeError(
                "Training loss became NaN "
                "or infinite."
            )

        # Backpropagation.
        loss.backward()

        # Gradient clipping.
        torch.nn.utils.clip_grad_norm_(
            model.parameters(),
            max_norm=GRADIENT_CLIP_VALUE
        )

        optimizer.step()

        # Accuracy.
        accuracy = calculate_accuracy(
            logits.detach(),
            labels,
            topk=(1, 5)
        )

        metrics.update(
            loss.item(),
            accuracy
        )

        if (
            batch_index % 100 == 0
            or batch_index == total_batches
        ):

            results = metrics.get_results()

            print(
                f"Batch [{batch_index}/{total_batches}] "
                f"| Loss: {results['loss']:.4f} "
                f"| Top-1: "
                f"{results['top1_accuracy']:.2f}% "
                f"| Top-5: "
                f"{results['top5_accuracy']:.2f}%"
            )

    results = metrics.get_results()

    results["time_seconds"] = (
        time.time() - start_time
    )

    print("\nTRAINING EPOCH SUMMARY")
    print("-" * 60)

    print(
        f"Training Loss: {results['loss']:.4f}"
    )

    print(
        f"Training Top-1 Accuracy: "
        f"{results['top1_accuracy']:.2f}%"
    )

    print(
        f"Training Top-5 Accuracy: "
        f"{results['top5_accuracy']:.2f}%"
    )

    print(
        f"Training Time: "
        f"{results['time_seconds']:.2f} seconds"
    )

    return results


# ==========================================================
# 6. VALIDATION ONE EPOCH
# ==========================================================

def validate_one_epoch(
    model,
    validation_loader,
    criterion,
    device,
    epoch
):

    model.eval()

    metrics = TrainingMetrics()

    print(
        f"\nEpoch {epoch}: Validation started"
    )

    print("-" * 60)

    with torch.no_grad():

        for boards, labels in validation_loader:

            boards = boards.to(device)

            labels = labels.to(device)

            logits = model(boards)

            valid_count = (
                labels != UNSEEN_LABEL
            ).sum().item()

            if valid_count > 0:

                loss = criterion(
                    logits,
                    labels
                )

                if not torch.isfinite(loss):

                    raise RuntimeError(
                        "Validation loss became NaN "
                        "or infinite."
                    )

                loss_value = loss.item()

            else:

                loss_value = 0.0

            accuracy = calculate_accuracy(
                logits,
                labels,
                topk=(1, 5)
            )

            metrics.update(
                loss_value,
                accuracy
            )

    results = metrics.get_results()

    print("\nVALIDATION SUMMARY")
    print("-" * 60)

    print(
        f"Unweighted Validation Loss: "
        f"{results['loss']:.4f}"
    )

    print(
        f"Validation Top-1 Accuracy: "
        f"{results['top1_accuracy']:.2f}%"
    )

    print(
        f"Validation Top-5 Accuracy: "
        f"{results['top5_accuracy']:.2f}%"
    )

    print(
        f"Mapped Samples: "
        f"{results['valid_samples']:,}"
    )

    print(
        f"Unseen Samples: "
        f"{results['unseen_samples']:,}"
    )

    print(
        f"Coverage: "
        f"{results['coverage_percent']:.2f}%"
    )

    return results


# ==========================================================
# 7. SAVE EXPERIMENT CHECKPOINT
# ==========================================================

def save_checkpoint(
    model,
    optimizer,
    epoch,
    validation_loss,
    best_validation_loss
):

    CHECKPOINT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    checkpoint = {

        "project": "Dare2Mate",

        "experiment": (
            "history_cnn_finetuning_experiment_1"
        ),

        "training_strategy": (
            "fine_tuning_from_selected_history_cnn"
        ),

        "initialized_from": (
            str(BASELINE_MODEL_PATH)
        ),

        "epoch": epoch,

        "model_state_dict": (
            model.state_dict()
        ),

        "optimizer_state_dict": (
            optimizer.state_dict()
        ),

        "validation_loss": validation_loss,

        "best_validation_loss": (
            best_validation_loss
        ),

        "number_of_move_classes": (
            model.num_move_classes
        ),

        "input_channels": 26,

        "board_size": 8,

        "cnn_channels": (
            model.cnn_channels
        ),

        "hidden_features": (
            model.hidden_features
        ),

        "number_of_residual_blocks": (
            model.number_of_residual_blocks
        ),

        "dropout_rate": (
            model.dropout_rate
        ),

        "history_half_moves": 4,

        "learning_rate": LEARNING_RATE,

        "weight_decay": WEIGHT_DECAY,

        "random_seed": RANDOM_SEED

    }

    torch.save(
        checkpoint,
        BEST_MODEL_PATH
    )

    print("\nEXPERIMENT CHECKPOINT SAVED")
    print("-" * 60)

    print(
        f"Checkpoint: {BEST_MODEL_PATH}"
    )


# ==========================================================
# 8. SAVE TRAINING HISTORY
# ==========================================================

def save_training_history(history):

    CHECKPOINT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    fieldnames = [

        "epoch",

        "training_loss",

        "training_top1_accuracy",

        "training_top5_accuracy",

        "validation_loss",

        "validation_top1_accuracy",

        "validation_top5_accuracy",

        "validation_coverage",

        "validation_unseen_samples",

        "training_time_seconds",

        "learning_rate"

    ]

    with open(
        HISTORY_PATH,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()

        writer.writerows(history)

    print("\nEXPERIMENT TRAINING LOG SAVED")

    print(
        f"File: {HISTORY_PATH}"
    )


# ==========================================================
# 9. MAIN TRAINING FUNCTION
# ==========================================================

def main():

    print("\n" + "=" * 65)

    print(
        "DARE2MATE HISTORY CNN - EXPERIMENT 1 RECOVERY RUN"
    )

    print("=" * 65)

    # ------------------------------------------------------
    # Protect previous experiment results
    # ------------------------------------------------------

    if BEST_MODEL_PATH.exists():

        raise FileExistsError(
            "Experiment 1 checkpoint already exists:\n"
            f"{BEST_MODEL_PATH}\n\n"
            "No existing experiment files were changed. "
            "Use a new experiment filename if you want "
            "to run another experiment."
        )

    if HISTORY_PATH.exists():

        raise FileExistsError(
            "Experiment 1 training history already exists:\n"
            f"{HISTORY_PATH}\n\n"
            "No existing experiment files were changed. "
            "Use a new experiment filename if you want "
            "to run another experiment."
        )

    # ------------------------------------------------------
    # Reproducibility
    # ------------------------------------------------------

    torch.manual_seed(RANDOM_SEED)

    if torch.cuda.is_available():

        torch.cuda.manual_seed_all(
            RANDOM_SEED
        )

    print(
        f"\nRandom seed: {RANDOM_SEED}"
    )

    # ------------------------------------------------------
    # Device
    # ------------------------------------------------------

    device = get_device()

    # ------------------------------------------------------
    # Create DataLoaders
    # ------------------------------------------------------

    (
        train_loader,
        validation_loader,
        _test_loader,
        number_of_classes
    ) = create_history_dataloaders()

    # ------------------------------------------------------
    # Create model
    # ------------------------------------------------------

    model = create_history_model(
        device=device,
        num_move_classes=number_of_classes
    )

    print("\nMODEL CONFIGURATION")
    print("-" * 60)

    print(
        f"Input channels: {model.input_channels}"
    )

    print(
        f"Move classes: {number_of_classes:,}"
    )

    print(
        f"Model parameters: "
        f"{sum(p.numel() for p in model.parameters()):,}"
    )

    # ------------------------------------------------------
    # Load selected baseline weights
    # ------------------------------------------------------

    load_baseline_model(
        model,
        device
    )

    # ------------------------------------------------------
    # Loss function
    # ------------------------------------------------------

    criterion = nn.CrossEntropyLoss(
        ignore_index=UNSEEN_LABEL
    )

    # ------------------------------------------------------
    # Optimizer
    # ------------------------------------------------------

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=LEARNING_RATE,
        weight_decay=WEIGHT_DECAY
    )

    # ------------------------------------------------------
    # Learning rate scheduler
    # ------------------------------------------------------

    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer,
        mode="min",
        factor=0.5,
        patience=1
    )

    # ------------------------------------------------------
    # Training variables
    # ------------------------------------------------------

    best_validation_loss = float("inf")

    epochs_without_improvement = 0

    history = []

    # ------------------------------------------------------
    # Training loop
    # ------------------------------------------------------

    for epoch in range(1, EPOCHS + 1):

        print("\n" + "=" * 65)

        print(
            f"FINE-TUNING EPOCH {epoch}/{EPOCHS}"
        )

        print("=" * 65)

        # Training.
        training_results = train_one_epoch(
            model,
            train_loader,
            optimizer,
            criterion,
            device,
            epoch
        )

        # Validation.
        validation_results = validate_one_epoch(
            model,
            validation_loader,
            criterion,
            device,
            epoch
        )

        if validation_results["valid_samples"] == 0:

            raise RuntimeError(
                "Validation dataset contains "
                "no mapped samples."
            )

        # Scheduler.
        scheduler.step(
            validation_results["loss"]
        )

        current_learning_rate = (
            optimizer.param_groups[0]["lr"]
        )

        # Record epoch history.
        history.append({

            "epoch": epoch,

            "training_loss": (
                training_results["loss"]
            ),

            "training_top1_accuracy": (
                training_results["top1_accuracy"]
            ),

            "training_top5_accuracy": (
                training_results["top5_accuracy"]
            ),

            "validation_loss": (
                validation_results["loss"]
            ),

            "validation_top1_accuracy": (
                validation_results["top1_accuracy"]
            ),

            "validation_top5_accuracy": (
                validation_results["top5_accuracy"]
            ),

            "validation_coverage": (
                validation_results["coverage_percent"]
            ),

            "validation_unseen_samples": (
                validation_results["unseen_samples"]
            ),

            "training_time_seconds": (
                training_results["time_seconds"]
            ),

            "learning_rate": (
                current_learning_rate
            )

        })

        # --------------------------------------------------
        # Check validation improvement
        # --------------------------------------------------

        current_validation_loss = (
            validation_results["loss"]
        )

        if current_validation_loss < best_validation_loss:

            best_validation_loss = (
                current_validation_loss
            )

            epochs_without_improvement = 0

            save_checkpoint(
                model,
                optimizer,
                epoch,
                current_validation_loss,
                best_validation_loss
            )

        else:

            epochs_without_improvement += 1

            print(
                "\nNo validation loss improvement."
            )

            print(
                f"Early stopping counter: "
                f"{epochs_without_improvement}/"
                f"{EARLY_STOPPING_PATIENCE}"
            )

        # Save history after every epoch.
        save_training_history(history)

        # Early stopping.
        if (
            epochs_without_improvement
            >= EARLY_STOPPING_PATIENCE
        ):

            print("\nEARLY STOPPING ACTIVATED")

            print(
                "Validation loss did not improve."
            )

            break

    # ------------------------------------------------------
    # Final summary
    # ------------------------------------------------------

    print("\n" + "=" * 65)

    print(
        "DARE2MATE EXPERIMENT 1 RECOVERY RUN COMPLETED"
    )

    print("=" * 65)

    print(
        f"Epochs completed: {len(history)}"
    )

    print(
        f"Best validation loss: "
        f"{best_validation_loss:.4f}"
    )

    print(
        f"Experiment checkpoint: "
        f"{BEST_MODEL_PATH}"
    )

    print(
        f"Training history: "
        f"{HISTORY_PATH}"
    )

    print(
        "\nThe original History CNN checkpoint "
        "was not modified."
    )

    print(
        "The test dataset was not used "
        "for training or model selection."
    )

    print(
        "\nNext step: compare this experiment "
        "against the original History CNN "
        "using the same legal-move validation evaluation."
    )

    print("\n" + "=" * 65)


# ==========================================================
# 10. PROGRAM ENTRY POINT
# ==========================================================

if __name__ == "__main__":

    main()

