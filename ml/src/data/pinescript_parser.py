"""Parse PineScript files and extract strategy logic."""

import re
from pathlib import Path


def extract_strategy_info(content: str) -> dict:
    """Extract key information from a PineScript file."""
    info = {
        "title": None,
        "version": None,
        "inputs": [],
        "conditions": [],
        "entry_logic": [],
        "exit_logic": [],
        "indicators": [],
    }

    title_match = re.search(r'(?:strategy|indicator)\s*\(\s*["\'](.+?)["\']', content)
    if title_match:
        info["title"] = title_match.group(1)

    version_match = re.search(r'//@version=(\d+)', content)
    if version_match:
        info["version"] = int(version_match.group(1))

    for match in re.finditer(r'(\w+)\s*=\s*input(?:\.\w+)?\s*\((.+?)\)', content):
        info["inputs"].append({
            "name": match.group(1),
            "params": match.group(2).strip(),
        })

    indicator_patterns = [
        r'(ta\.(?:sma|ema|rsi|macd|atr|bb|stoch|cci|adx|obv)\w*)\s*\(',
        r'(ta\.(?:crossover|crossunder|highest|lowest))\s*\(',
    ]
    for pattern in indicator_patterns:
        for match in re.finditer(pattern, content):
            if match.group(1) not in info["indicators"]:
                info["indicators"].append(match.group(1))

    for match in re.finditer(r'(?:strategy\.entry|if\s+.*?(?:long|buy|sell|short).*?$)', content, re.MULTILINE):
        info["entry_logic"].append(match.group(0).strip())

    for match in re.finditer(r'(?:strategy\.close|strategy\.exit)', content):
        info["exit_logic"].append(match.group(0).strip())

    return info


def parse_file(filepath: Path) -> dict:
    """Parse a PineScript file and return extracted information."""
    content = filepath.read_text(encoding="utf-8", errors="ignore")
    info = extract_strategy_info(content)
    info["raw_content"] = content
    info["filename"] = filepath.name
    return info


def summarize_strategy(info: dict) -> str:
    """Generate a human-readable summary of the strategy."""
    parts = []
    if info["title"]:
        parts.append(f"Strategy: {info['title']}")
    if info["indicators"]:
        parts.append(f"Indicators: {', '.join(info['indicators'])}")
    if info["inputs"]:
        parts.append(f"Parameters: {len(info['inputs'])} configurable inputs")
    if info["entry_logic"]:
        parts.append(f"Entry conditions: {len(info['entry_logic'])} rules")
    if info["exit_logic"]:
        parts.append(f"Exit conditions: {len(info['exit_logic'])} rules")
    return "\n".join(parts)


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        if path.exists():
            info = parse_file(path)
            print(summarize_strategy(info))
        else:
            print(f"File not found: {path}")
