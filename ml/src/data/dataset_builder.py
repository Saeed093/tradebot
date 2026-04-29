"""Build JSONL training datasets from annotated chart data."""

import json
import random
from pathlib import Path
from typing import Optional


SYSTEM_PROMPT = (
    "You are an expert forex trader specializing in Smart Money Concepts (SMC). "
    "Analyze charts to identify order blocks, fair value gaps (FVGs), liquidity levels, "
    "and supply/demand zones. Provide trade recommendations with precise entry, "
    "stop loss, and take profit levels."
)

USER_PROMPT_TEMPLATE = (
    "<image>\nAnalyze this {pair} {timeframe} chart using Smart Money Concepts. "
    "Identify order blocks, liquidity levels, and fair value gaps. "
    "Provide a trade recommendation with entry, stop loss, and take profit."
)


def build_sample(
    image_path: str,
    pair: str,
    timeframe: str,
    annotation: dict,
) -> dict:
    """Build a single training sample from a chart and its annotation."""
    zones_text = ""
    if annotation.get("zones"):
        zones_text = "\n**Key Zones:**\n"
        for zone in annotation["zones"]:
            zones_text += f"- {zone['type'].replace('_', ' ').title()} at {zone['price_start']:.5f}-{zone['price_end']:.5f}"
            if zone.get("label"):
                zones_text += f" ({zone['label']})"
            zones_text += "\n"

    trade_text = ""
    if annotation.get("trade_type"):
        trade_text = f"""
## Trade Setup
- **Type:** {annotation['trade_type']}
- **Entry:** {annotation.get('entry_price', 'N/A')}
- **Stop Loss:** {annotation.get('stop_loss', 'N/A')}
- **Take Profit:** {annotation.get('take_profit', 'N/A')}"""

    assistant_content = f"""## Analysis
**Bias:** {annotation.get('bias', 'neutral')}
{zones_text}{trade_text}"""

    if annotation.get("notes"):
        assistant_content += f"\n\n**Notes:** {annotation['notes']}"

    return {
        "image": image_path,
        "conversations": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": USER_PROMPT_TEMPLATE.format(pair=pair, timeframe=timeframe),
            },
            {
                "role": "assistant",
                "content": assistant_content.strip(),
            },
        ],
    }


def build_dataset(
    annotations_dir: Path,
    output_dir: Path,
    train_ratio: float = 0.8,
    val_ratio: float = 0.1,
    seed: int = 42,
) -> dict:
    """Build train/val/test JSONL files from annotation JSON files."""
    output_dir.mkdir(parents=True, exist_ok=True)
    samples = []

    for ann_file in annotations_dir.glob("*.json"):
        with open(ann_file) as f:
            ann = json.load(f)

        sample = build_sample(
            image_path=ann["image_path"],
            pair=ann.get("pair", "UNKNOWN"),
            timeframe=ann.get("timeframe", "H1"),
            annotation=ann,
        )
        samples.append(sample)

    random.seed(seed)
    random.shuffle(samples)

    n = len(samples)
    train_end = int(n * train_ratio)
    val_end = int(n * (train_ratio + val_ratio))

    splits = {
        "train": samples[:train_end],
        "val": samples[train_end:val_end],
        "test": samples[val_end:],
    }

    for split_name, split_data in splits.items():
        output_path = output_dir / f"{split_name}.jsonl"
        with open(output_path, "w") as f:
            for sample in split_data:
                f.write(json.dumps(sample) + "\n")

    return {
        "total": n,
        "train": len(splits["train"]),
        "val": len(splits["val"]),
        "test": len(splits["test"]),
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Build training dataset")
    parser.add_argument("--annotations-dir", type=str, default="../../data/annotations")
    parser.add_argument("--output-dir", type=str, default="../../data/processed")
    args = parser.parse_args()

    result = build_dataset(Path(args.annotations_dir), Path(args.output_dir))
    print(f"Dataset built: {result}")
