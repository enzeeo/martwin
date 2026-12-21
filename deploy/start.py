"""Container entry point: check the prepared scoring manifest, then serve Martwin.

Environment:
  MARTWIN_DATA_REPO      HF dataset holding the prepared bundle (manifest.json at its root).
  MARTWIN_DATA_REVISION  Optional branch, tag or commit to pin.
  HF_TOKEN               Needed only when that dataset is private.
  GUARDIANS_TERRAIN_DIR  Set this instead to use a bundle already on disk.
  MARTWIN_FEATURE_ENCODER  Defaults to indus. The Northflank image sets pinecone.
  MARTWIN_PINECONE_CATALOG Optional path to the calibrated Pinecone catalog.
  PINECONE_API_KEY       Required for Pinecone feature matching.
  OPENROUTER_API_KEY     Required for representation selection.
  PORT                   Defaults to 7860, the port Hugging Face Spaces expects.
"""

import os
import sys
from pathlib import Path

import uvicorn

APP_DIR = Path(__file__).resolve().parents[1]


if __name__ == "__main__":
    if os.environ.get("MARTWIN_FEATURE_ENCODER") == "pinecone" and not os.environ.get("PINECONE_API_KEY"):
        print("Warning: PINECONE_API_KEY is not set; Pinecone feature matching will fail.", flush=True)
    if not os.environ.get("OPENROUTER_API_KEY"):
        print("Warning: OPENROUTER_API_KEY is not set; feature selection will fail.", flush=True)
    os.chdir(APP_DIR)
    sys.path.insert(0, str(APP_DIR))
    if (repo := os.environ.get("MARTWIN_DATA_REPO")) and not os.environ.get("GUARDIANS_TERRAIN_DIR"):
        from src.backend.web import scoring_backend

        try:
            scoring_backend()
        except FileNotFoundError:
            raise SystemExit(f"{repo} has no prepared manifest.json at its root.") from None
        except (OSError, RuntimeError, ValueError):
            raise SystemExit(f"Could not read the prepared manifest from {repo}. Check the dataset and its access.") from None
        print(f"Scoring manifest ready from {repo}. Terrain will be read on demand.", flush=True)
    uvicorn.run("src.backend.web:app", host="0.0.0.0", port=int(os.environ.get("PORT", "7860")))
