
import csv
import json
from pathlib import Path

# ---------------------------------------------------------
# PROJECT PATHS
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_CSV = (
    PROJECT_ROOT
    / "ai"
    / "evaluation"
    / "tactical_safety_historical_comparison.csv"
)

OUTPUT_JSON = (
    PROJECT_ROOT
    / "ai"
    / "evaluation"
    / "tactical_style_preservation_report.json"
)


# ---------------------------------------------------------
# LOAD DATA
# ---------------------------------------------------------

def load_results():

    if not INPUT_CSV.exists():
        raise FileNotFoundError(
            f"Evaluation CSV not found: {INPUT_CSV}"
        )

    with open(
        INPUT_CSV,
        "r",
        encoding="utf-8",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        return list(reader)


# ---------------------------------------------------------
# ANALYZE STYLE PRESERVATION
# ---------------------------------------------------------

def analyze_results(rows):

    total = len(rows)

    if total == 0:
        raise ValueError("Evaluation CSV contains no records.")

    original_matches = 0
    adjusted_matches = 0

    changed_moves = 0
    unchanged_moves = 0

    improved_imitation = 0
    reduced_imitation = 0
    unchanged_imitation = 0

    original_risks = []
    adjusted_risks = []

    original_high_risk = 0
    adjusted_high_risk = 0

    changed_and_risk_reduced = 0
    changed_but_risk_not_reduced = 0

    for row in rows:

        actual_move = row["actual_user_move"]
        original_move = row["original_top_move"]
        adjusted_move = row["adjusted_top_move"]

        original_risk = float(row["original_top_risk"])
        adjusted_risk = float(row["adjusted_top_risk"])

        original_risks.append(original_risk)
        adjusted_risks.append(adjusted_risk)

        original_correct = (
            original_move == actual_move
        )

        adjusted_correct = (
            adjusted_move == actual_move
        )

        if original_correct:
            original_matches += 1

        if adjusted_correct:
            adjusted_matches += 1

        if original_move != adjusted_move:

            changed_moves += 1

            if adjusted_risk < original_risk:
                changed_and_risk_reduced += 1
            else:
                changed_but_risk_not_reduced += 1

        else:
            unchanged_moves += 1

        if adjusted_correct and not original_correct:
            improved_imitation += 1

        elif original_correct and not adjusted_correct:
            reduced_imitation += 1

        else:
            unchanged_imitation += 1

        if original_risk >= 3.0:
            original_high_risk += 1

        if adjusted_risk >= 3.0:
            adjusted_high_risk += 1

    original_accuracy = original_matches / total
    adjusted_accuracy = adjusted_matches / total

    original_average_risk = (
        sum(original_risks) / total
    )

    adjusted_average_risk = (
        sum(adjusted_risks) / total
    )

    report = {
        "evaluated_positions": total,

        "original_cnn": {
            "historical_top1_matches": original_matches,
            "historical_top1_accuracy_percent": round(
                original_accuracy * 100,
                2
            ),
            "average_immediate_material_risk": round(
                original_average_risk,
                4
            ),
            "high_risk_positions": original_high_risk
        },

        "tactically_adjusted_cnn": {
            "historical_top1_matches": adjusted_matches,
            "historical_top1_accuracy_percent": round(
                adjusted_accuracy * 100,
                2
            ),
            "average_immediate_material_risk": round(
                adjusted_average_risk,
                4
            ),
            "high_risk_positions": adjusted_high_risk
        },

        "style_preservation": {
            "top_moves_changed": changed_moves,
            "top_moves_unchanged": unchanged_moves,
            "historical_imitation_improved": improved_imitation,
            "historical_imitation_reduced": reduced_imitation,
            "historical_imitation_unchanged": unchanged_imitation
        },

        "tactical_effect": {
            "average_material_risk_reduction": round(
                original_average_risk - adjusted_average_risk,
                4
            ),
            "changed_moves_with_lower_risk": (
                changed_and_risk_reduced
            ),
            "changed_moves_without_lower_risk": (
                changed_but_risk_not_reduced
            )
        },

        "interpretation": (
            "Historical top-1 agreement measures imitation of "
            "the actual move in the sampled games, not objective "
            "chess strength. The sample includes positions from "
            "the complete PGN dataset and is not an independent "
            "held-out evaluation."
        )
    }

    return report


# ---------------------------------------------------------
# DISPLAY REPORT
# ---------------------------------------------------------

def display_report(report):

    original = report["original_cnn"]
    adjusted = report["tactically_adjusted_cnn"]
    style = report["style_preservation"]
    tactical = report["tactical_effect"]

    print("\n" + "=" * 70)
    print("DARE2MATE - STYLE PRESERVATION ANALYSIS")
    print("=" * 70)

    print(
        f"Evaluated positions: "
        f"{report['evaluated_positions']}"
    )

    print("\nHISTORICAL TOP-1 MOVE AGREEMENT")
    print("-" * 70)

    print(
        f"Original CNN: "
        f"{original['historical_top1_matches']} matches "
        f"({original['historical_top1_accuracy_percent']}%)"
    )

    print(
        f"Adjusted CNN: "
        f"{adjusted['historical_top1_matches']} matches "
        f"({adjusted['historical_top1_accuracy_percent']}%)"
    )

    print("\nSTYLE PRESERVATION")
    print("-" * 70)

    print(
        f"Top moves changed: "
        f"{style['top_moves_changed']}"
    )

    print(
        f"Top moves unchanged: "
        f"{style['top_moves_unchanged']}"
    )

    print(
        f"Historical imitation improved: "
        f"{style['historical_imitation_improved']}"
    )

    print(
        f"Historical imitation reduced: "
        f"{style['historical_imitation_reduced']}"
    )

    print(
        f"Historical imitation unchanged: "
        f"{style['historical_imitation_unchanged']}"
    )

    print("\nTACTICAL EFFECT")
    print("-" * 70)

    print(
        f"Average risk reduction: "
        f"{tactical['average_material_risk_reduction']}"
    )

    print(
        f"Changed moves with lower risk: "
        f"{tactical['changed_moves_with_lower_risk']}"
    )

    print(
        f"Changed moves without lower risk: "
        f"{tactical['changed_moves_without_lower_risk']}"
    )

    print("\nHIGH-RISK POSITIONS")
    print("-" * 70)

    print(
        f"Original CNN: {original['high_risk_positions']}"
    )

    print(
        f"Adjusted CNN: {adjusted['high_risk_positions']}"
    )

    print("=" * 70)


# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------

def main():

    print("=" * 70)
    print("DARE2MATE - STYLE PRESERVATION EVALUATION")
    print("=" * 70)

    rows = load_results()

    print(f"\nLoaded {len(rows)} historical comparison records.")

    report = analyze_results(rows)

    display_report(report)

    with open(
        OUTPUT_JSON,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4
        )

    print(f"\nReport saved: {OUTPUT_JSON}")
    print("\nAnalysis completed.")


if __name__ == "__main__":

    try:
        main()

    except Exception as error:
        print(f"\nERROR: {error}")
        raise
