
import json
import numpy as np

from pathlib import Path


# ==========================================================
# 1. PROJECT CONFIGURATION
# ==========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

FEATURES_DIR = (
    PROJECT_ROOT
    / "ai"
    / "dataset"
    / "features"
)

TRAINING_DIR = (
    PROJECT_ROOT
    / "ai"
    / "training"
)

MAPPING_FILE = (
    TRAINING_DIR
    / "move_class_mapping.json"
)


# ==========================================================
# 2. LOAD MOVE LABELS
# ==========================================================

def load_labels(file_path):
    """
    Load original move labels from an NPZ feature file.
    """

    if not file_path.exists():

        raise FileNotFoundError(
            f"Dataset file not found: {file_path}"
        )

    with np.load(
        file_path,
        allow_pickle=False
    ) as data:

        if "y" not in data.files:

            raise ValueError(
                f"Move labels 'y' not found in {file_path.name}"
            )

        labels = data["y"].copy()

    if labels.ndim != 1:

        raise ValueError(
            f"Expected one-dimensional labels, "
            f"received {labels.shape}"
        )

    if len(labels) == 0:

        raise ValueError(
            f"No labels found in {file_path.name}"
        )

    return labels.astype(np.int64, copy=False)


# ==========================================================
# 3. CREATE COMPACT MOVE MAPPING
# ==========================================================

def create_move_mapping(train_labels):
    """
    Create a deterministic mapping:

    Original move ID -> Compact move ID

    Sorting ensures that the same training dataset
    always produces the same mapping.
    """

    unique_original_ids = np.unique(train_labels)

    original_to_compact = {
        int(original_id): compact_id
        for compact_id, original_id
        in enumerate(unique_original_ids)
    }

    compact_to_original = [
        int(original_id)
        for original_id in unique_original_ids
    ]

    return (
        original_to_compact,
        compact_to_original
    )


# ==========================================================
# 4. VERIFY MAPPING
# ==========================================================

def verify_mapping(
    original_to_compact,
    compact_to_original,
    train_labels
):

    print("\nMAPPING VERIFICATION")
    print("-" * 60)

    number_of_classes = len(compact_to_original)

    expected_compact_ids = set(
        range(number_of_classes)
    )

    actual_compact_ids = set(
        original_to_compact.values()
    )

    assert (
        actual_compact_ids == expected_compact_ids
    ), "Compact IDs are missing or duplicated."

    # Verify reverse mapping.
    for original_id, compact_id in (
        original_to_compact.items()
    ):

        assert (
            compact_to_original[compact_id]
            == original_id
        ), "Forward and reverse mappings do not match."

    # Verify every training label has a mapping.
    mapped_train_labels = np.array([
        original_to_compact[int(label)]
        for label in train_labels
    ])

    assert len(mapped_train_labels) == len(train_labels)

    assert mapped_train_labels.min() == 0

    assert mapped_train_labels.max() == (
        number_of_classes - 1
    )

    print("Compact IDs: PASSED")

    print("Reverse mapping: PASSED")

    print("Training labels: PASSED")

    print(
        f"Verified classes: {number_of_classes:,}"
    )


# ==========================================================
# 5. CHECK VALIDATION AND TEST COVERAGE
# ==========================================================

def check_unseen_classes(
    dataset_name,
    labels,
    original_to_compact
):
    """
    Check how many validation/test labels were
    not observed in the training dataset.
    """

    unique_labels = set(
        int(label)
        for label in np.unique(labels)
    )

    training_classes = set(
        original_to_compact.keys()
    )

    unseen_classes = (
        unique_labels - training_classes
    )

    unseen_samples = sum(
        1
        for label in labels
        if int(label) not in training_classes
    )

    total_samples = len(labels)

    coverage = (
        (total_samples - unseen_samples)
        / total_samples
    ) * 100.0

    print(f"\n{dataset_name.upper()} COVERAGE")

    print("-" * 60)

    print(f"Total samples: {total_samples:,}")

    print(f"Unique move classes: {len(unique_labels):,}")

    print(f"Unseen move classes: {len(unseen_classes):,}")

    print(f"Unseen samples: {unseen_samples:,}")

    print(f"Move coverage: {coverage:.2f}%")

    return {
        "unseen_classes": sorted(unseen_classes),
        "unseen_samples": unseen_samples,
        "coverage_percent": coverage
    }


# ==========================================================
# 6. SAVE MAPPING
# ==========================================================

def save_mapping(
    original_to_compact,
    compact_to_original
):

    mapping_data = {

        "project": "Dare2Mate",

        "mapping_version": 1,

        "description": (
            "Maps original chess move IDs "
            "to compact CNN output class IDs."
        ),

        "number_of_classes": len(compact_to_original),

        "original_to_compact": {
            str(original_id): compact_id
            for original_id, compact_id
            in original_to_compact.items()
        },

        "compact_to_original": compact_to_original
    }

    with open(
        MAPPING_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            mapping_data,
            file,
            indent=4
        )

    print("\nMAPPING SAVED")

    print("-" * 60)

    print(f"File: {MAPPING_FILE}")

    print(
        f"Classes saved: {len(compact_to_original):,}"
    )


# ==========================================================
# 7. MAIN PROGRAM
# ==========================================================

def main():

    print("\n" + "=" * 65)

    print("DARE2MATE MOVE-CLASS MAPPING")

    print("=" * 65)

    # Load original labels.
    train_labels = load_labels(
        FEATURES_DIR / "train_features.npz"
    )

    validation_labels = load_labels(
        FEATURES_DIR / "validation_features.npz"
    )

    test_labels = load_labels(
        FEATURES_DIR / "test_features.npz"
    )

    print("\nDATASET INFORMATION")

    print("-" * 60)

    print(f"Training samples: {len(train_labels):,}")

    print(f"Validation samples: {len(validation_labels):,}")

    print(f"Test samples: {len(test_labels):,}")

    # Build mapping using training data only.
    original_to_compact, compact_to_original = (
        create_move_mapping(train_labels)
    )

    print("\nMOVE-CLASS MAPPING")

    print("-" * 60)

    print(
        f"Original move classes: "
        f"{len(original_to_compact):,}"
    )

    print(
        f"Compact class range: "
        f"0 to {len(compact_to_original) - 1:,}"
    )

    # Verify mapping.
    verify_mapping(
        original_to_compact,
        compact_to_original,
        train_labels
    )

    # Check unseen validation/test labels.
    validation_report = check_unseen_classes(
        "Validation",
        validation_labels,
        original_to_compact
    )

    test_report = check_unseen_classes(
        "Test",
        test_labels,
        original_to_compact
    )

    # Save mapping.
    save_mapping(
        original_to_compact,
        compact_to_original
    )

    print("\nFINAL SUMMARY")

    print("-" * 60)

    print(
        f"Training classes: "
        f"{len(original_to_compact):,}"
    )

    print(
        f"Validation unseen samples: "
        f"{validation_report['unseen_samples']:,}"
    )

    print(
        f"Test unseen samples: "
        f"{test_report['unseen_samples']:,}"
    )

    print("\nMOVE MAPPING CREATED SUCCESSFULLY")

    print("=" * 65)


# ==========================================================
# 8. PROGRAM ENTRY POINT
# ==========================================================

if __name__ == "__main__":

    main()

