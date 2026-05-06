from __future__ import annotations

import json
import re
import base64
import math
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib import request
from urllib.error import URLError
from PIL import Image


@dataclass
class RuntimeModel:
    """Represents the model currently used for inference."""

    name: str
    trained: bool
    source: str
    backend: str = "default"

    def analyze_text(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        """Non-Ollama backend: return a minimal placeholder brief."""
        return {
            "overall_bias": "mixed",
            "summary": (
                "[No LLM backend] Set INFERENCE_BACKEND=ollama and run Ollama with your Qwen model "
                "to generate AI market briefs."
            ),
            "sectors_to_buy": [],
            "sectors_to_avoid": [],
            "actions": [],
            "key_risks": [],
            "key_catalysts": [],
        }

    def predict(self, image_path: str, extra_context: str | None = None) -> dict[str, Any]:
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
    timeout_sec: int = 120
    backend: str = "ollama"
    _CURRENCY_CODES = {
        "USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD",
        "SEK", "NOK", "DKK", "SGD", "HKD",
    }

    @staticmethod
    def _chart_image_base64(image_path: str) -> str | None:
        img_path = Path(image_path)
        if not img_path.exists():
            return None
        try:
            with Image.open(img_path) as img:
                img = img.convert("RGB")
                width, height = img.size

                # If user uploads a full app screenshot, remove right-side UI panel noise.
                if height > 0 and (width / height) >= 1.75:
                    crop_x = int(width * 0.72)
                    img = img.crop((0, 0, crop_x, height))

                buffer = io.BytesIO()
                img.save(buffer, format="PNG")
                return base64.b64encode(buffer.getvalue()).decode("utf-8")
        except Exception:
            return None

    def _request_generate(self, prompt: str, image_path: str | None = None) -> dict[str, Any]:
        payload_obj: dict[str, Any] = {
            "model": self.name,
            "stream": False,
            "prompt": prompt,
            "format": {
                "type": "object",
                "properties": {
                        "symbol": {"type": "string"},
                        "current_price": {"type": "number"},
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
                        "symbol",
                        "current_price",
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

        if image_path:
            chart_img_b64 = self._chart_image_base64(image_path)
            if chart_img_b64:
                payload_obj["images"] = [chart_img_b64]

        payload = json.dumps(
            payload_obj
        ).encode("utf-8")
        req = request.Request(
            url=f"{self.ollama_base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with request.urlopen(req, timeout=self.timeout_sec) as response:
            return json.loads(response.read().decode("utf-8"))

    @staticmethod
    def _extract_json(response_text: str) -> dict[str, Any]:
        try:
            return json.loads(response_text)
        except json.JSONDecodeError:
            match = re.search(r"\{[\s\S]*\}", response_text)
            if not match:
                raise
            return json.loads(match.group(0))

    @staticmethod
    def _normalize_zones(raw_zones: Any) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []
        if not isinstance(raw_zones, list):
            return normalized
        for zone in raw_zones:
            if not isinstance(zone, dict):
                continue
            start = zone.get("price_start", zone.get("price", zone.get("price_level")))
            end = zone.get("price_end", start)
            if start is None:
                continue
            normalized.append(
                {
                    "type": str(zone.get("type", zone.get("zone_name", "zone"))).lower().replace(" ", "_"),
                    "price_start": float(start),
                    "price_end": float(end),
                    "label": zone.get("label") or zone.get("zone_name"),
                }
            )
        return normalized

    @staticmethod
    def _scale_to_anchor(value: float, anchor: float) -> float:
        if value <= 0 or anchor <= 0:
            return value
        ratio = value / anchor
        if 0.125 <= ratio <= 8:
            return value

        best_value = value
        best_gap = abs(value - anchor)
        for power in range(-6, 7):
            candidate = value * (10 ** power)
            gap = abs(candidate - anchor)
            if gap < best_gap:
                best_gap = gap
                best_value = candidate
        return best_value

    @classmethod
    def _sanitize_trade_levels(
        cls,
        trade_type: str,
        current_price: float,
        entry_price: float,
        stop_loss: float,
        take_profit: float,
    ) -> tuple[float, float, float]:
        anchor = current_price if current_price > 0 else (entry_price if entry_price > 0 else 1.0)
        entry = cls._scale_to_anchor(entry_price, anchor)
        sl = cls._scale_to_anchor(stop_loss, anchor)
        tp = cls._scale_to_anchor(take_profit, anchor)

        # If values are still implausibly far from the chart anchor, rebuild sane defaults.
        if any(abs(v - anchor) / anchor > 0.25 for v in (entry, sl, tp)):
            if trade_type == "SELL":
                entry = anchor
                sl = anchor * 1.003
                tp = anchor * 0.997
            else:
                entry = anchor
                sl = anchor * 0.997
                tp = anchor * 1.003

        if trade_type == "SELL":
            sl = max(sl, entry * 1.001)
            tp = min(tp, entry * 0.999)
        else:
            sl = min(sl, entry * 0.999)
            tp = max(tp, entry * 1.001)

        return round(entry, 6), round(sl, 6), round(tp, 6)

    @classmethod
    def _normalize_anchor_for_symbol(cls, anchor: float, symbol: str) -> float:
        if anchor <= 0:
            return anchor
        text = (symbol or "").upper().replace(" ", "")
        if "/" not in text:
            return anchor
        base, quote = text.split("/", 1)
        if base not in cls._CURRENCY_CODES or quote not in cls._CURRENCY_CODES:
            return anchor

        if quote == "JPY":
            low, high = 50.0, 300.0
        else:
            low, high = 0.5, 5.0

        if low <= anchor <= high:
            return anchor

        best = anchor
        best_gap = float("inf")
        for power in range(-6, 7):
            candidate = anchor * (10 ** power)
            if low <= candidate <= high:
                gap = abs(math.log10(max(candidate, 1e-9)) - math.log10((low + high) / 2))
                if gap < best_gap:
                    best_gap = gap
                    best = candidate
        return best

    @classmethod
    def _normalize_prediction(cls, parsed: dict[str, Any]) -> dict[str, Any]:
        confidence_raw = float(parsed.get("confidence", 0.2))
        # Normalize to 0..1 if model returns percentage-style confidence.
        confidence = confidence_raw / 100 if confidence_raw > 1 else confidence_raw
        confidence = min(max(confidence, 0.0), 1.0)

        trade_type = str(parsed.get("trade_type", "BUY")).upper()
        if trade_type not in {"BUY", "SELL"}:
            trade_type = "BUY"
        bias = str(parsed.get("bias", "neutral")).lower()
        symbol = str(parsed.get("symbol", "")).strip()

        current_price = float(
            parsed.get("current_price", parsed.get("price", parsed.get("entry_price", 1.0)))
        )
        current_price = cls._normalize_anchor_for_symbol(current_price, symbol)
        entry_raw = float(parsed.get("entry_price", current_price))
        sl_raw = float(parsed.get("stop_loss", current_price))
        tp_raw = float(parsed.get("take_profit", current_price))
        entry, stop_loss, take_profit = cls._sanitize_trade_levels(
            trade_type=trade_type,
            current_price=current_price,
            entry_price=entry_raw,
            stop_loss=sl_raw,
            take_profit=tp_raw,
        )

        zones = cls._normalize_zones(parsed.get("zones", []))
        for zone in zones:
            zone["price_start"] = cls._scale_to_anchor(float(zone["price_start"]), entry)
            zone["price_end"] = cls._scale_to_anchor(float(zone["price_end"]), entry)

        return {
            "bias": bias,
            "trade_type": trade_type,
            "entry_price": entry,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "reasoning": parsed.get("reasoning", "Qwen basic test output."),
            "zones": zones,
            "confidence": confidence,
        }

    def predict(self, image_path: str, extra_context: str | None = None) -> dict[str, Any]:
        prompt_parts = [
            "You are a Smart Money Concepts vision assistant.",
            "Analyze only the candlestick chart area in the image and ignore any app UI panels/buttons/text.",
            "Analyze the chart and provide a basic directional prediction.",
            "First extract the chart current price from the right axis and use it as anchor.",
            "entry_price, stop_loss, and take_profit must stay in the same numeric scale as current_price",
            "(never switch to 10x/100x/1000x scale).",
            "For SELL: stop_loss > entry_price > take_profit.",
            "For BUY: stop_loss < entry_price < take_profit.",
        ]
        if extra_context:
            prompt_parts.append(
                "Apply the following user trading guidance, corrections, and preferences strictly:\n"
                + extra_context.strip()
            )
        prompt_parts.append(
            "Return strict JSON only with keys: "
            "symbol,current_price,bias,trade_type,entry_price,stop_loss,take_profit,reasoning,zones,confidence."
        )
        prompt = "\n".join(prompt_parts)
        try:
            raw = self._request_generate(prompt, image_path=image_path)
            model_response = raw.get("response", "{}")
            parsed = self._extract_json(model_response)
            return self._normalize_prediction(parsed)
        except (URLError, TimeoutError, json.JSONDecodeError, ValueError):
            try:
                # One retry handles transient Ollama cold-load hiccups.
                raw = self._request_generate(prompt, image_path=image_path)
                parsed = self._extract_json(raw.get("response", "{}"))
                return self._normalize_prediction(parsed)
            except (URLError, TimeoutError, json.JSONDecodeError, ValueError):
                return {
                    "bias": "neutral",
                    "trade_type": "BUY",
                    "entry_price": 1.0,
                    "stop_loss": 0.99,
                    "take_profit": 1.01,
                    "reasoning": (
                        "[Qwen request failed] Using baseline output for this call."
                    ),
                    "zones": [],
                    "confidence": 0.1,
                }

    def warm_up(self) -> bool:
        payload = json.dumps(
            {
                "model": self.name,
                "stream": False,
                "prompt": "ready",
                "options": {"num_predict": 1},
            }
        ).encode("utf-8")
        req = request.Request(
            url=f"{self.ollama_base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=self.timeout_sec) as response:
                json.loads(response.read().decode("utf-8"))
            return True
        except (URLError, TimeoutError, json.JSONDecodeError, ValueError):
            return False

    def _request_text_json(
        self,
        model_name: str,
        prompt: str,
        schema: dict[str, Any] | None,
    ) -> dict[str, Any]:
        payload_obj: dict[str, Any] = {
            "model": model_name,
            "stream": False,
            "prompt": prompt,
            "options": {"temperature": 0.2},
        }
        if schema is not None:
            payload_obj["format"] = schema
        payload = json.dumps(payload_obj).encode("utf-8")
        req = request.Request(
            url=f"{self.ollama_base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        timeout = max(self.timeout_sec, 240)
        with request.urlopen(req, timeout=timeout) as response:
            raw = json.loads(response.read().decode("utf-8"))
        return self._extract_json(raw.get("response", "{}"))

    def analyze_text(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        """Structured JSON output from plain text (no image). Uses Ollama /api/generate format."""
        prompt = f"{system.strip()}\n\n{user.strip()}"
        candidates = [self.name]
        # qwen2.5vl can assert/crash on text+schema in some Ollama builds; retry text-only sibling.
        if self.name.startswith("qwen2.5vl:"):
            candidates.append("qwen2.5:3b-instruct")
        for model_name in candidates:
            # 1) strict schema mode
            for _ in range(2):
                try:
                    return self._request_text_json(model_name=model_name, prompt=prompt, schema=schema)
                except (URLError, TimeoutError, json.JSONDecodeError, ValueError, OSError):
                    continue
            # 2) relaxed mode without format schema (some Ollama builds/models fail with format)
            for _ in range(2):
                try:
                    return self._request_text_json(model_name=model_name, prompt=prompt, schema=None)
                except (URLError, TimeoutError, json.JSONDecodeError, ValueError, OSError):
                    continue
        return {
            "overall_bias": "mixed",
            "summary": "[Qwen request failed] Could not generate market brief.",
            "sectors_to_buy": [],
            "sectors_to_avoid": [],
            "actions": [],
            "key_risks": ["Model unavailable — verify Ollama is running."],
            "key_catalysts": [],
        }


_loaded_model: RuntimeModel | None = None


def load_default_model(
    model_dir: str | Path | None = None,
    qwen_model: str = "qwen2.5:3b-instruct",
    ollama_base_url: str = "http://127.0.0.1:11434",
    inference_backend: str = "ollama",
    ollama_timeout_sec: int = 120,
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
            timeout_sec=ollama_timeout_sec,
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
