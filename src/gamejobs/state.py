import json
from pathlib import Path


def load_seen(path: Path) -> set:
    try:
        return set(json.loads(Path(path).read_text()))
    except (FileNotFoundError, ValueError):
        return set()


def save_seen(path: Path, seen: set) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(sorted(seen), indent=0))
