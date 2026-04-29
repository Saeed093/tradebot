"""Evaluate model performance on test dataset."""

import json
import re
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field


@dataclass
class EvalResult:
    total: int = 0
    correct_bias: int = 0
    correct_type: int = 0
    valid_entries: int = 0
    trades_with_outcome: int = 0
    wins: int = 0
    losses: int = 0
    total_rr: float = 0.0

    @property
    def bias_accuracy(self) -> float:
        return self.correct_bias / self.total * 100 if self.total > 0 else 0

    @property
    def type_accuracy(self) -> float:
        return self.correct_type / self.total * 100 if self.total > 0 else 0

    @property
    def win_rate(self) -> float:
        total = self.wins + self.losses
        return self.wins / total * 100 if total > 0 else 0

    @property
    def avg_rr(self) -> float:
        return self.total_rr / self.trades_with_outcome if self.trades_with_outcome > 0 else 0

    def to_dict(self) -> dict:
        return {
            "total_samples": self.total,
            "bias_accuracy": round(self.bias_accuracy, 1),
            "type_accuracy": round(self.type_accuracy, 1),
            "win_rate": round(self.win_rate, 1),
            "avg_risk_reward": round(self.avg_rr, 2),
            "wins": self.wins,
            "losses": self.losses,
        }


def parse_prediction(text: str) -> dict:
    """Parse model output text into structured prediction."""
    prediction = {
        "bias": None,
        "trade_type": None,
        "entry_price": None,
        "stop_loss": None,
        "take_profit": None,
    }

    bias_match = re.search(r'\*\*Bias:\*\*\s*(\w+)', text, re.IGNORECASE)
    if bias_match:
        prediction["bias"] = bias_match.group(1).lower()

    type_match = re.search(r'\*\*Type:\*\*\s*(BUY|SELL)', text, re.IGNORECASE)
    if type_match:
        prediction["trade_type"] = type_match.group(1).upper()

    entry_match = re.search(r'\*\*Entry:\*\*\s*([\d.]+)', text)
    if entry_match:
        prediction["entry_price"] = float(entry_match.group(1))

    sl_match = re.search(r'\*\*Stop Loss:\*\*\s*([\d.]+)', text)
    if sl_match:
        prediction["stop_loss"] = float(sl_match.group(1))

    tp_match = re.search(r'\*\*Take Profit(?:\s*\d)?:\*\*\s*([\d.]+)', text)
    if tp_match:
        prediction["take_profit"] = float(tp_match.group(1))

    return prediction


def evaluate_prediction(prediction: dict, ground_truth: dict) -> dict:
    """Compare a prediction against ground truth."""
    results = {
        "bias_correct": prediction.get("bias") == ground_truth.get("bias"),
        "type_correct": prediction.get("trade_type") == ground_truth.get("trade_type"),
    }

    if all(prediction.get(k) for k in ["entry_price", "stop_loss", "take_profit"]):
        results["has_valid_entry"] = True
        entry = prediction["entry_price"]
        sl = prediction["stop_loss"]
        tp = prediction["take_profit"]

        risk = abs(entry - sl)
        reward = abs(tp - entry)
        results["risk_reward"] = reward / risk if risk > 0 else 0
    else:
        results["has_valid_entry"] = False
        results["risk_reward"] = 0

    return results


def run_evaluation(predictions_file: str, test_file: str) -> EvalResult:
    """Run full evaluation on predictions vs test set."""
    result = EvalResult()

    with open(predictions_file) as f:
        predictions = [json.loads(line) for line in f]

    with open(test_file) as f:
        ground_truths = [json.loads(line) for line in f]

    for pred, gt in zip(predictions, ground_truths):
        result.total += 1
        parsed = parse_prediction(pred.get("output", ""))
        gt_parsed = parse_prediction(gt["conversations"][-1]["content"])

        eval_result = evaluate_prediction(parsed, gt_parsed)

        if eval_result["bias_correct"]:
            result.correct_bias += 1
        if eval_result["type_correct"]:
            result.correct_type += 1
        if eval_result["has_valid_entry"]:
            result.valid_entries += 1
            result.total_rr += eval_result["risk_reward"]
            result.trades_with_outcome += 1

    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Evaluate model predictions")
    parser.add_argument("--predictions", type=str, required=True)
    parser.add_argument("--test-file", type=str, required=True)
    args = parser.parse_args()

    result = run_evaluation(args.predictions, args.test_file)
    print("Evaluation Results:")
    for key, value in result.to_dict().items():
        print(f"  {key}: {value}")
