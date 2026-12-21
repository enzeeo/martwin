"""Compare local INDUS with Pinecone Starter and optionally save the calibrated catalog."""

import argparse
import json
from pathlib import Path

from src.backend._feature_rules import scope_objective
from src.backend.feature_selection import _catalog_data, _score_documents, choose_features
from src.backend.pinecone_embeddings import MODEL, catalog_digest, cosine_scores, embed

# Group related objectives so the evaluation set uses different terrain themes.
CALIBRATION = (
    "Compare slope, surface roughness, and wheel-scale obstacles for a rover.",
    "Find where a wheeled vehicle could travel without getting bogged down.",
    "Test rover navigation on slopes. Ignore vegetation and absolute elevation.",
    "Study grain size and mineralogy in an ancient lake bed.",
    "Compare deposits left behind when a basin of standing water dried up.",
    "Compare former river channels. Ignore modern lake water.",
    "Find Earth terrain similar in dune shape and sand grain size.",
    "Find windswept sandy ridges that lie over looser material.",
    "Study soil texture without considering the shape of the ground.",
)
EVALUATION = (
    "Compare subsurface ice and surface temperature. Ignore snow cover.",
    "Study what stays frozen below the ground through repeated warming and cooling.",
    "Measure temperature changes between hot days and cold nights.",
    "Find exposed rocks in an arid environment with sparse vegetation.",
    "Look for a dry place where few plants cover the rocks.",
    "Compare bare ground without considering vegetation or rock composition.",
    "Ignore vegetation and slope.",
    "Find a site to hold a team meeting and schedule lunch.",
)


def indus_selections():
    return {
        objective: choose_features(objective, score_documents=_score_documents)
        for objective in CALIBRATION + EVALUATION
    }


def compare(objectives, expected, pinecone_scores, threshold):
    rows = []
    for objective in objectives:
        pinecone = choose_features(
            objective,
            score_documents=lambda _views, _documents: {
                "scores": pinecone_scores[objective], "threshold": threshold
            },
        )
        baseline = set(expected[objective])
        selected = set(pinecone)
        union = baseline | selected
        rows.append({
            "objective": objective,
            "indus": expected[objective],
            "pinecone": pinecone,
            "added": sorted(selected - baseline),
            "missing": sorted(baseline - selected),
            "jaccard": len(baseline & selected) / len(union) if union else 1.0,
        })
    return rows


def summary(rows):
    return {
        "mean_jaccard": sum(row["jaccard"] for row in rows) / len(rows),
        "exact_matches": sum(not row["added"] and not row["missing"] for row in rows),
        "added": sum(len(row["added"]) for row in rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--indus-only", action="store_true", help="Run the offline baseline only")
    mode.add_argument("--output", type=Path, help="Save the calibrated catalog to a new file")
    args = parser.parse_args()

    baseline = indus_selections()
    if args.indus_only:
        print(json.dumps(baseline, indent=2))
        return
    if args.output and args.output.exists():
        parser.error("Output already exists. Use a new path.")

    catalog, _, _, documents = _catalog_data()
    passages = embed([document["text"] for document in documents], "passage")
    views = {
        objective: scope_objective(objective, catalog)["views"]
        for objective in baseline
    }
    unique = list(dict.fromkeys(view for parts in views.values() for view in parts))
    queries = dict(zip(unique, embed(unique, "query")))
    scores = {
        objective: cosine_scores([queries[view] for view in parts], passages, documents)
        for objective, parts in views.items()
    }

    candidates = []
    for step in range(50, 101):
        threshold = step / 100
        rows = compare(CALIBRATION, baseline, scores, threshold)
        candidates.append({**summary(rows), "threshold": threshold})

    # Fit against INDUS parity on only the calibration themes. For ties prefer
    # more exact matches, fewer added concepts, then the stricter cutoff.
    ranked = sorted(
        candidates,
        key=lambda item: (
            item["mean_jaccard"], item["exact_matches"], -item["added"], item["threshold"]
        ),
        reverse=True,
    )
    threshold = ranked[0]["threshold"]
    calibration = compare(CALIBRATION, baseline, scores, threshold)
    evaluation = compare(EVALUATION, baseline, scores, threshold)
    print(json.dumps({
        "model": MODEL,
        "threshold": threshold,
        "sweep": ranked,
        "calibration": {"summary": summary(calibration), "rows": calibration},
        "evaluation": {"summary": summary(evaluation), "rows": evaluation},
    }, indent=2))

    if args.output:
        with args.output.open("x", encoding="utf-8") as target:
            json.dump({
                "model": MODEL,
                "input_type": "passage",
                "catalog_sha256": catalog_digest(documents),
                "threshold": threshold,
                "vectors": passages.tolist(),
            }, target, separators=(",", ":"))
            target.write("\n")


if __name__ == "__main__":
    main()
