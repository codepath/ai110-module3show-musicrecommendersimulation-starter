"""Appends every recommendation run to a JSON Lines file so decisions can be audited."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

LOG_PATH = Path("logs") / "recommendations.jsonl"


def log_run(record: Dict, path: Path = LOG_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), **record}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
