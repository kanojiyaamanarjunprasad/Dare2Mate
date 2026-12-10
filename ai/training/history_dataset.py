import json
import numpy as np
import torch

from pathlib import Path
from torch.utils.data import Dataset, DataLoader


# ==========================================================
# 1. PROJECT CONFIGURATION
# ==========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

FEATURE_DIR = (
    PROJECT_ROOT
    / "ai"
    / "dataset"
    / "features"
)

MAPPING_PATH = (
    PROJECT_ROOT
    / "ai"
    / "training"
    / "move_class_mapping.json"
)

BATCH_SIZE = 64

NUM_WORKERS = 0

UNSEEN_LABEL = -1


# ==========================================================
# 2. LOAD MOVE CLASS MAPPING
# ==========================================================

def load_move_mapping():

    if not MAPPING_PATH.exists():

        raise FileNotFoundError(
            f"Move mapping file not found: {MAPPING_PATH}"
        )

    with open(
        MAPPING_PATH,
        "r",
        encoding="utf-8"
    ) as file:

        mapping_data = json.load(file)

    if "original_to_compact" not in mapping_data:

        raise KeyError(
            "The mapping JSON must contain "
            "'original_to_compact'."
        )

    original_to_compact = {

        int(original_id): int(compact_id)

        for original_id, compact_id
        in mapping_data["original_to_compact"].items()

    }

    number_of_classes = int(
        mapping_data["number_of_classes"]
    )

    if len(original_to_compact) != number_of_classes:

        raise ValueError(
            "Mapping entry count does not match "
            "number_of_classes."
        )

    compact_ids = sorted(
        original_to_compact.values()
    )

    expected_ids = list(
        range(number_of_classes)
    )

    if compact_ids != expected_ids:

        raise ValueError(
            "Compact move IDs must be continuous "
            "from 0 to N-1."
        )

    print("\nMOVE MAPPING INFORMATION")
    print("-" * 60)

    print(
        f"Number of move classes: "
        f"{number_of_classes:,}"
    )

    print(
        f"Mapping entries: "
        f"{len(original_to_compact):,}"
    )

    print("Mapping loaded successfully.")

    return (
        original_to_compact,
        number_of_classes
    )


# ==========================================================
# 3. HISTORY CHESS DATASET
# ==========================================================

class HistoryChessDataset(Dataset):

    def __init__(
        self,
        npz_path,
        original_to_compact,
        number_of_classes
    ):

        self.npz_path = Path(npz_path)

        if not self.npz_path.exists():

            raise FileNotFoundError(
                f"History feature file not found: "
                f"{self.npz_path}"
            )

        # Load feature data.
        with np.load(
            self.npz_path,
            allow_pickle=False
        ) as data:

            required_keys = {
                "X",
                "y"
            }

            missing_keys = (
                required_keys.difference(data.files)
            )

            if missing_keys:

                raise KeyError(
                    f"Missing keys in "
                    f"{self.npz_path.name}: "
                    f"{sorted(missing_keys)}"
                )

            self.features = data["X"].astype(
                np.float32,
                copy=False
            )

            original_labels = data["y"].astype(
                np.int64,
                copy=False
            )

        # Validate feature shape.
        if self.features.ndim != 4:

            raise ValueError(
                f"Expected 4D feature array. "
                f"Received {self.features.shape}"
            )

        if self.features.shape[1:] != (
            26,
            8,
            8
        ):

            raise ValueError(
                f"Expected shape (N, 26, 8, 8). "
                f"Received {self.features.shape}"
            )

        if len(self.features) != len(original_labels):

            raise ValueError(
                "Feature count and label count "
                "do not match."
            )

        # --------------------------------------------------
        # Convert original labels into compact labels.
        # --------------------------------------------------

        self.labels = np.full(
            original_labels.shape,
            UNSEEN_LABEL,
            dtype=np.int64
        )

        for index, original_id in enumerate(
            original_labels
        ):

            self.labels[index] = (
                original_to_compact.get(
                    int(original_id),
                    UNSEEN_LABEL
                )
            )

        self.number_of_classes = number_of_classes

        # --------------------------------------------------
        # Dataset information.
        # --------------------------------------------------

        mapped_count = int(
            np.sum(self.labels != UNSEEN_LABEL)
        )

        unseen_count = int(
            np.sum(self.labels == UNSEEN_LABEL)
        )

        print(
            f"\nLoaded: {self.npz_path.name}"
        )

        print(
            f"Samples: {len(self.features):,}"
        )

        print(
            f"Feature shape: {self.features.shape}"
        )

        print(
            f"Mapped labels: {mapped_count:,}"
        )

        print(
            f"Unseen labels: {unseen_count:,}"
        )

        if mapped_count == 0:

            raise ValueError(
                f"No labels matched the mapping "
                f"in {self.npz_path.name}."
            )

        if not np.isfinite(self.features).all():

            raise ValueError(
                f"Non-finite feature values found "
                f"in {self.npz_path.name}."
            )

    def __len__(self):

        return len(self.features)

    def __getitem__(self, index):

        board = torch.from_numpy(
            self.features[index]
        )

        label = torch.tensor(
            self.labels[index],
            dtype=torch.long
        )

        return board, label


# ==========================================================
# 4. CREATE HISTORY DATALOADERS
# ==========================================================

def create_history_dataloaders():

    (
        original_to_compact,
        number_of_classes
    ) = load_move_mapping()

    # Training dataset.
    train_dataset = HistoryChessDataset(

        FEATURE_DIR
        / "train_history_features.npz",

        original_to_compact,

        number_of_classes

    )

    # Validation dataset.
    validation_dataset = HistoryChessDataset(

        FEATURE_DIR
        / "validation_history_features.npz",

        original_to_compact,

        number_of_classes

    )

    # Test dataset is loaded for completeness only.
    # It must not be used for training or model selection.
    test_dataset = HistoryChessDataset(

        FEATURE_DIR
        / "test_history_features.npz",

        original_to_compact,

        number_of_classes

    )

    # DataLoaders.
    train_loader = DataLoader(

        train_dataset,

        batch_size=BATCH_SIZE,

        shuffle=True,

        num_workers=NUM_WORKERS,

        pin_memory=torch.cuda.is_available()

    )

    validation_loader = DataLoader(

        validation_dataset,

        batch_size=BATCH_SIZE,

        shuffle=False,

        num_workers=NUM_WORKERS,

        pin_memory=torch.cuda.is_available()

    )

    test_loader = DataLoader(

        test_dataset,

        batch_size=BATCH_SIZE,

        shuffle=False,

        num_workers=NUM_WORKERS,

        pin_memory=torch.cuda.is_available()

    )

    return (

        train_loader,

        validation_loader,

        test_loader,

        number_of_classes

    )