from pathlib import Path
import datetime


def ensure_dummy_file() -> str:
    path = Path("dummy_file.txt")
    if not path.exists():
        path.write_text(
            f"Dummy file\n{datetime.datetime.now()}",
            encoding="utf-8"
        )
    return str(path.resolve())
