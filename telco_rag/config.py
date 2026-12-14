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
RESULT_CAP = 8
# A result must be under the ceiling AND within the window of the best result.
# Chosen on eval/questions.csv, checked once on eval/questions_holdout.csv (see the decision log).
MAX_DISTANCE = 0.75
RELATIVE_WINDOW = 0.15
