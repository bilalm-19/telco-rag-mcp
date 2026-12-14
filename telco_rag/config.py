"""Settings shared by ingest and search."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VAULT_DIR = ROOT / "vault"
ACCESS_FILE = ROOT / "access.yaml"
DATA_DIR = ROOT / "data"

ROLES = ("frontline", "network")
COLLECTION = "support_chunks"

# Ingest and search must use the same model, or distances mean nothing.
MODEL_NAME = "all-MiniLM-L6-v2"
# Chroma's local copy of the model; its tokenizer.json is used to count tokens.
MODEL_DIR = Path.home() / ".cache" / "chroma" / "onnx_models" / MODEL_NAME / "onnx"

# Chroma cuts at 256 tokens; the model's [CLS] and [SEP] markers use 2 of them.
MAX_TOKENS = 254

# Search settings (docs/RETRIEVAL.md).
MAX_QUERY_CHARS = 500
RESULT_CAP = 8  # PLACEHOLDER: set from the eval run, just above the usual number of matches
# PLACEHOLDER, NOT TUNED: None turns the cutoff off. The eval measures distances and sets it.
MAX_DISTANCE = None
