from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib import request
from urllib.error import URLError


@dataclass
class RuntimeModel:
    """Represents the model currently used for inference."""

    name: str
    trained: bool
    source: str
    backend: str = "default"

    def predict(self, image_path: str) -> dict[str, Any]:
        # Default prediction used until a trained model is wired in.
        return {
            "bias": "bearish",
            "trade_type": "SELL",
            "entry_price": 1.0845,
            "stop_loss": 1.0875,
            "take_profit": 1.0790,
            "reasoning": (
                "[Default model loaded - untrained] Using baseline output while "
                "training data/model weights are not ready."
            ),
            "zones": [
                {
                    "type": "order_block",
                    "price_start": 1.0845,
                    "price_end": 1.0860,
                    "label": "Bearish OB",
                },
                {
                    "type": "fvg",
                    "price_start": 1.0820,
                    "price_end": 1.0835,
                    "label": "Fair Value Gap",
                },
            ],
            "confidence": 0.05 if not self.trained else 0.5,
        }


@dataclass
class OllamaQwenModel(RuntimeModel):
    ollama_base_url: str = "http://127.0.0.1:11434"
    backend: str = "ollama"

    def predict(self, image_path: str) -> dict[str, Any]:
        prompt = (
            "You are a Smart Money Concepts assistant. "
            "Given a chart image path, provide a basic directional test prediction. "
            "Return strict JSON only with keys: "
            "bias,trade_type,entry_price,stop_loss,take_profit,reasoning,zones,confidence. "
            f"chart_path={image_path}"
        )
        payload = json.dumps(
            {
                "model": self.name,
                "stream": False,
                "prompt": prompt,
                "format": {
                    "type": "object",
                    "properties": {
                        "bias": {"type": "string"},
                        "trade_type": {"type": "string"},
                        "entry_price": {"type": "number"},
                        "stop_loss": {"type": "number"},
                        "take_profit": {"type": "number"},
                        "reasoning": {"type": "string"},
                        "zones": {"type": "array"},
                        "confidence": {"type": "number"},
                    },
                    "required": [
                        "bias",
                        "trade_type",
                        "entry_price",
                        "stop_loss",
                        "take_profit",
                        "reasoning",
                        "zones",
                        "confidence",
                    ],
                },
            }
        ).encode("utf-8")

        req = request.Request(
            url=f"{self.ollama_base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=20) as response:
                raw = json.loads(response.read().decode("utf-8"))
            model_response = raw.get("response", "{}")
            parsed = json.loads(model_response)
            return {
                "bias": parsed.get("bias", "neutral"),
                "trade_type": parsed.get("trade_type", "BUY"),
                "entry_price": float(parsed.get("entry_price", 1.0)),
                "stop_loss": float(parsed.get("stop_loss", 0.99)),
                "take_profit": float(parsed.get("take_profit", 1.01)),
                "reasoning": parsed.get("reasoning", "Qwen basic test output."),
                "zones": parsed.get("zones", []),
                "confidence": float(parsed.get("confidence", 0.2)),
            }
        except (URLError, TimeoutError, json.JSONDecodeError, ValueError):
            return {
                "bias": "neutral",
                "trade_type": "BUY",
                "entry_price": 1.0,
                "stop_loss": 0.99,
                "take_profit": 1.01,
                "reasoning": (
                    "[Qwen unavailable at runtime] Falling back to baseline output. "
                    "Start Ollama and pull the configured Qwen model."
                ),
                "zones": [],
                "confidence": 0.1,
            }


_loaded_model: RuntimeModel | None = None


def load_default_model(
    model_dir: str | Path | None = None,
    qwen_model: str = "qwen2.5:3b-instruct",
    ollama_base_url: str = "http://127.0.0.1:11434",
    inference_backend: str = "ollama",
) -> RuntimeModel:
    """Always load a usable model object, preferring untrained base Qwen."""
    global _loaded_model

    resolved_dir = Path(model_dir) if model_dir else Path("./ml/checkpoints")
    if inference_backend.lower() == "ollama":
        _loaded_model = OllamaQwenModel(
            name=qwen_model,
            trained=False,
            source=str(resolved_dir),
            ollama_base_url=ollama_base_url,
        )
    else:
        _loaded_model = RuntimeModel(
            name="smc-default-untrained",
            trained=False,
            source=str(resolved_dir),
        )
    return _loaded_model


def get_loaded_model() -> RuntimeModel:
    """Return a loaded model, lazily initializing a default one if needed."""
    global _loaded_model
    if _loaded_model is None:
        return load_default_model()
    return _loaded_model
