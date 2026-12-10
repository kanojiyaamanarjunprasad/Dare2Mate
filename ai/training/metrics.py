
import torch


# ==========================================================
# 1. CONFIGURATION
# ==========================================================

UNSEEN_LABEL = -1


# ==========================================================
# 2. AVERAGE METER
# ==========================================================

class AverageMeter:
    """
    Calculates and stores a weighted average.
    """

    def __init__(self):

        self.reset()

    def reset(self):

        self.total = 0.0
        self.count = 0
        self.average = 0.0

    def update(self, value, number_of_samples=1):

        if number_of_samples <= 0:
            return

        self.total += value * number_of_samples

        self.count += number_of_samples

        self.average = self.total / self.count

    def get_average(self):

        return self.average


# ==========================================================
# 3. TOP-1 AND TOP-5 ACCURACY
# ==========================================================

def calculate_accuracy(logits, labels, topk=(1, 5)):
    """
    Calculates accuracy using mapped labels only.

    Unseen labels (-1) are excluded from accuracy.

    Returns:
        top1
        top5
        valid_count
        unseen_count
        total_count
    """

    if logits.ndim != 2:

        raise ValueError(
            "Logits must have shape (batch_size, classes)."
        )

    if labels.ndim != 1:

        raise ValueError(
            "Labels must have shape (batch_size,)."
        )

    if logits.shape[0] != labels.shape[0]:

        raise ValueError(
            "Logits and labels have different batch sizes."
        )

    if labels.dtype != torch.long:

        raise ValueError(
            "Labels must use torch.int64 datatype."
        )

    if not torch.isfinite(logits).all():

        raise ValueError(
            "Logits contain NaN or infinite values."
        )

    number_of_classes = logits.shape[1]

    if not topk or min(topk) <= 0:

        raise ValueError(
            "Top-k values must be positive."
        )

    max_k = max(topk)

    if max_k > number_of_classes:

        raise ValueError(
            "Requested top-k exceeds the number of classes."
        )

    # Identify mapped and unseen labels.
    valid_mask = labels != UNSEEN_LABEL

    valid_labels = labels[valid_mask]

    total_count = labels.size(0)

    valid_count = valid_labels.size(0)

    unseen_count = total_count - valid_count

    # Validate mapped labels.
    if valid_count > 0:

        if (
            valid_labels.min().item() < 0
            or valid_labels.max().item() >= number_of_classes
        ):

            raise ValueError(
                "Mapped labels are outside the valid class range."
            )

    results = {
        "top1": 0.0,
        "top5": 0.0,
        "valid_count": valid_count,
        "unseen_count": unseen_count,
        "total_count": total_count
    }

    # No mapped samples in this batch.
    if valid_count == 0:

        return results

    valid_logits = logits[valid_mask]

    # Get the highest-scoring predictions.
    predictions = torch.topk(
        valid_logits,
        k=max_k,
        dim=1
    ).indices

    correct = predictions.eq(
        valid_labels.view(-1, 1)
    )

    for k in topk:

        correct_count = (
            correct[:, :k]
            .any(dim=1)
            .sum()
            .item()
        )

        accuracy = (
            correct_count / valid_count
        ) * 100.0

        results[f"top{k}"] = accuracy

    return results


# ==========================================================
# 4. TRAINING METRICS TRACKER
# ==========================================================

class TrainingMetrics:
    """
    Tracks loss, accuracy and unseen samples.

    Loss and accuracy are averaged over mapped samples.
    Unseen samples are reported separately.
    """

    def __init__(self):

        self.reset()

    def reset(self):

        self.loss_meter = AverageMeter()

        self.top1_meter = AverageMeter()

        self.top5_meter = AverageMeter()

        self.total_samples = 0

        self.valid_samples = 0

        self.unseen_samples = 0

    def update(self, loss, accuracy):

        valid_count = accuracy["valid_count"]

        unseen_count = accuracy["unseen_count"]

        total_count = accuracy["total_count"]

        # Track total dataset coverage.
        self.total_samples += total_count

        self.valid_samples += valid_count

        self.unseen_samples += unseen_count

        # Update loss and accuracy only when mapped
        # samples exist in the batch.
        if valid_count > 0:

            self.loss_meter.update(
                loss,
                valid_count
            )

            self.top1_meter.update(
                accuracy["top1"],
                valid_count
            )

            self.top5_meter.update(
                accuracy["top5"],
                valid_count
            )

    def get_results(self):

        coverage = 0.0

        if self.total_samples > 0:

            coverage = (
                self.valid_samples / self.total_samples
            ) * 100.0

        return {

            "loss": self.loss_meter.get_average(),

            "top1_accuracy": (
                self.top1_meter.get_average()
            ),

            "top5_accuracy": (
                self.top5_meter.get_average()
            ),

            "total_samples": self.total_samples,

            "valid_samples": self.valid_samples,

            "unseen_samples": self.unseen_samples,

            "coverage_percent": coverage
        }


# ==========================================================
# 5. TEST METRICS
# ==========================================================

def test_metrics():

    print("\n" + "=" * 60)

    print("DARE2MATE TRAINING METRICS TEST")

    print("=" * 60)

    # ------------------------------------------------------
    # Test Top-1 and Top-5 accuracy
    # ------------------------------------------------------

    logits = torch.tensor([

        [0.9, 0.1, 0.2, 0.3, 0.4],

        [0.1, 0.8, 0.7, 0.2, 0.3],

        [0.1, 0.2, 0.3, 0.9, 0.4],

        [0.8, 0.7, 0.6, 0.5, 0.4]

    ])

    labels = torch.tensor(
        [0, 2, 4, 3],
        dtype=torch.long
    )

    accuracy = calculate_accuracy(
        logits,
        labels,
        topk=(1, 5)
    )

    print("\nACCURACY TEST")

    print("-" * 60)

    print(f"Top-1 Accuracy: {accuracy['top1']:.2f}%")

    print(f"Top-5 Accuracy: {accuracy['top5']:.2f}%")

    assert accuracy["top1"] == 25.0

    assert accuracy["top5"] == 100.0

    # ------------------------------------------------------
    # Test unseen-label handling
    # ------------------------------------------------------

    unseen_labels = torch.tensor(
        [0, -1, 2, -1],
        dtype=torch.long
    )

    unseen_logits = torch.tensor([

        [0.9, 0.1, 0.2, 0.3, 0.4],

        [0.1, 0.8, 0.7, 0.2, 0.3],

        [0.1, 0.2, 0.9, 0.3, 0.4],

        [0.8, 0.7, 0.6, 0.5, 0.4]

    ])

    unseen_accuracy = calculate_accuracy(
        unseen_logits,
        unseen_labels,
        topk=(1, 5)
    )

    print("\nUNSEEN LABEL TEST")

    print("-" * 60)

    print(
        f"Total samples: "
        f"{unseen_accuracy['total_count']}"
    )

    print(
        f"Mapped samples: "
        f"{unseen_accuracy['valid_count']}"
    )

    print(
        f"Unseen samples: "
        f"{unseen_accuracy['unseen_count']}"
    )

    print(
        f"Top-1 Accuracy: "
        f"{unseen_accuracy['top1']:.2f}%"
    )

    assert unseen_accuracy["valid_count"] == 2

    assert unseen_accuracy["unseen_count"] == 2

    assert unseen_accuracy["top1"] == 100.0

    # ------------------------------------------------------
    # Test AverageMeter
    # ------------------------------------------------------

    meter = AverageMeter()

    meter.update(2.0, 2)

    meter.update(4.0, 2)

    print("\nAVERAGE METER TEST")

    print("-" * 60)

    print(
        f"Calculated average: "
        f"{meter.get_average():.2f}"
    )

    assert meter.get_average() == 3.0

    # ------------------------------------------------------
    # Test TrainingMetrics
    # ------------------------------------------------------

    tracker = TrainingMetrics()

    tracker.update(
        loss=1.5,
        accuracy={
            "top1": 25.0,
            "top5": 100.0,
            "valid_count": 2,
            "unseen_count": 2,
            "total_count": 4
        }
    )

    results = tracker.get_results()

    print("\nTRAINING METRICS TRACKER TEST")

    print("-" * 60)

    print(f"Loss: {results['loss']:.4f}")

    print(
        f"Top-1 Accuracy: "
        f"{results['top1_accuracy']:.2f}%"
    )

    print(
        f"Top-5 Accuracy: "
        f"{results['top5_accuracy']:.2f}%"
    )

    print(
        f"Unseen samples: "
        f"{results['unseen_samples']}"
    )

    print(
        f"Coverage: "
        f"{results['coverage_percent']:.2f}%"
    )

    assert results["loss"] == 1.5

    assert results["top1_accuracy"] == 25.0

    assert results["top5_accuracy"] == 100.0

    assert results["unseen_samples"] == 2

    assert results["coverage_percent"] == 50.0

    # ------------------------------------------------------
    # Final verification
    # ------------------------------------------------------

    print("\n" + "=" * 60)

    print("ALL METRICS TESTS PASSED")

    print("=" * 60)


# ==========================================================
# 6. PROGRAM ENTRY POINT
# ==========================================================

if __name__ == "__main__":

    test_metrics()
