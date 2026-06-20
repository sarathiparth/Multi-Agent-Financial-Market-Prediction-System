import numpy as np


def compute_calibration_table(
    confidences: np.ndarray,
    actual_outcomes: np.ndarray,
    n_bins: int = 10,
) -> dict:
    bin_edges = np.linspace(0, 100, n_bins + 1)
    bin_indices = np.digitize(confidences, bin_edges) - 1
    bin_indices = np.clip(bin_indices, 0, n_bins - 1)

    results = []
    total_n = len(confidences)
    ece = 0.0

    for b in range(n_bins):
        mask = bin_indices == b
        n_in_bin = int(np.sum(mask))
        if n_in_bin == 0:
            results.append({
                "bin": f"{int(bin_edges[b])}-{int(bin_edges[b+1])}",
                "count": 0,
                "confidence": 0.0,
                "accuracy": 0.0,
                "error": 0.0,
            })
            continue

        bin_confidence = float(np.mean(confidences[mask]) / 100.0)
        bin_accuracy = float(np.mean(actual_outcomes[mask]))
        error = abs(bin_accuracy - bin_confidence)
        ece += (n_in_bin / total_n) * error

        results.append({
            "bin": f"{int(bin_edges[b])}-{int(bin_edges[b+1])}",
            "count": n_in_bin,
            "confidence": round(bin_confidence, 3),
            "accuracy": round(bin_accuracy, 3),
            "error": round(error, 3),
        })

    return {
        "per_bin": results,
        "ece": round(ece, 3),
        "total_predictions": total_n,
    }
