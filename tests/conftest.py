import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["PALUCONNECT_MODE"] = "demo"  # les tests n'appellent jamais l'API payante
os.environ.setdefault("BASE_SQLITE", "/tmp/paluconnect-test.db")
os.environ.setdefault("JOURNAL", "/tmp/paluconnect-test.jsonl")
