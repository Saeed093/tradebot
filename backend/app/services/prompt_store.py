from __future__ import annotations

from datetime import datetime
from pathlib import Path

DEFAULT_PROMPT_DIR = Path("./data/prompt")
CUSTOM_PROMPT_FILE = "custom_prompt.txt"
FEEDBACK_LOG_FILE = "feedback_log.txt"


def _ensure_dir(prompt_dir: Path) -> Path:
    prompt_dir.mkdir(parents=True, exist_ok=True)
    return prompt_dir


def get_custom_prompt(prompt_dir: Path | str = DEFAULT_PROMPT_DIR) -> str:
    base = _ensure_dir(Path(prompt_dir))
    path = base / CUSTOM_PROMPT_FILE
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8").strip()


def set_custom_prompt(content: str, prompt_dir: Path | str = DEFAULT_PROMPT_DIR) -> str:
    base = _ensure_dir(Path(prompt_dir))
    path = base / CUSTOM_PROMPT_FILE
    cleaned = (content or "").strip()
    path.write_text(cleaned, encoding="utf-8")
    return cleaned


def append_feedback(note: str, prompt_dir: Path | str = DEFAULT_PROMPT_DIR) -> str:
    base = _ensure_dir(Path(prompt_dir))
    cleaned = (note or "").strip()
    if not cleaned:
        return get_custom_prompt(base)

    log_path = base / FEEDBACK_LOG_FILE
    timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(f"\n[{timestamp}] {cleaned}\n")

    existing = get_custom_prompt(base)
    bullet = f"- {cleaned}"
    if bullet in existing:
        return existing

    if existing:
        merged = existing + "\n" + bullet
    else:
        merged = "User trading guidance and corrections:\n" + bullet
    return set_custom_prompt(merged, base)
