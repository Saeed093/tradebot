"""Parse MQ5 (MetaTrader 5) source files and extract strategy logic."""

import re
from pathlib import Path


def extract_strategy_info(content: str) -> dict:
    """Extract key information from an MQ5 file."""
    info = {
        "type": None,
        "inputs": [],
        "functions": [],
        "order_logic": [],
        "indicators": [],
    }

    if "Expert" in content or "OnTick" in content:
        info["type"] = "Expert Advisor"
    elif "Custom" in content or "OnCalculate" in content:
        info["type"] = "Custom Indicator"
    elif "Script" in content:
        info["type"] = "Script"

    for match in re.finditer(r'input\s+(\w+)\s+(\w+)\s*=\s*(.+?);', content):
        info["inputs"].append({
            "type": match.group(1),
            "name": match.group(2),
            "default": match.group(3).strip(),
        })

    for match in re.finditer(r'(?:void|int|double|bool|string)\s+(\w+)\s*\(', content):
        func_name = match.group(1)
        if func_name not in ["OnInit", "OnDeinit", "OnTick", "OnCalculate", "OnStart"]:
            info["functions"].append(func_name)

    indicator_patterns = [
        r'i(MA|RSI|MACD|ATR|Bands|Stochastic|CCI|ADX|OBV)',
        r'iCustom',
    ]
    for pattern in indicator_patterns:
        for match in re.finditer(pattern, content):
            if match.group(0) not in info["indicators"]:
                info["indicators"].append(match.group(0))

    order_patterns = [
        r'OrderSend\s*\(',
        r'trade\.(Buy|Sell|BuyLimit|SellLimit|BuyStop|SellStop)',
        r'PositionOpen',
    ]
    for pattern in order_patterns:
        for match in re.finditer(pattern, content):
            info["order_logic"].append(match.group(0).strip())

    return info


def parse_file(filepath: Path) -> dict:
    """Parse an MQ5 file and return extracted information."""
    content = filepath.read_text(encoding="utf-8", errors="ignore")
    info = extract_strategy_info(content)
    info["raw_content"] = content
    info["filename"] = filepath.name
    return info


def summarize_strategy(info: dict) -> str:
    """Generate a human-readable summary of the MQ5 strategy."""
    parts = []
    if info["type"]:
        parts.append(f"Type: {info['type']}")
    if info["indicators"]:
        parts.append(f"Indicators: {', '.join(info['indicators'])}")
    if info["inputs"]:
        parts.append(f"Parameters: {len(info['inputs'])} inputs")
        for inp in info["inputs"][:5]:
            parts.append(f"  - {inp['name']} ({inp['type']}) = {inp['default']}")
    if info["order_logic"]:
        parts.append(f"Order logic: {len(info['order_logic'])} trade operations found")
    if info["functions"]:
        parts.append(f"Custom functions: {', '.join(info['functions'][:10])}")
    return "\n".join(parts)


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        if path.exists():
            info = parse_file(path)
            print(summarize_strategy(info))
