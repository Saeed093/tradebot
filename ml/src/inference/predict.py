"""Run inference on chart images using the fine-tuned model."""

import torch
import yaml
from pathlib import Path
from PIL import Image

from transformers import AutoProcessor, Qwen2VLForConditionalGeneration, BitsAndBytesConfig
from peft import PeftModel


class TradingPredictor:
    """Loads the fine-tuned model and runs inference on chart images."""

    def __init__(self, checkpoint_path: str, base_model: str = "Qwen/Qwen2.5-VL-7B-Instruct"):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"

        bnb_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16,
        )

        base = Qwen2VLForConditionalGeneration.from_pretrained(
            base_model,
            quantization_config=bnb_config,
            device_map="auto",
            torch_dtype=torch.bfloat16,
        )
        self.model = PeftModel.from_pretrained(base, checkpoint_path)
        self.model.eval()

        self.processor = AutoProcessor.from_pretrained(base_model)

    def predict(
        self,
        image_path: str,
        pair: str = "UNKNOWN",
        timeframe: str = "H1",
        max_tokens: int = 1024,
    ) -> str:
        """Run prediction on a single chart image."""
        image = Image.open(image_path).convert("RGB")

        prompt = (
            f"Analyze this {pair} {timeframe} chart using Smart Money Concepts. "
            "Identify order blocks, liquidity levels, and fair value gaps. "
            "Provide a trade recommendation with entry, stop loss, and take profit."
        )

        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": image},
                    {"type": "text", "text": prompt},
                ],
            }
        ]

        text = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.processor(
            text=[text],
            images=[image],
            return_tensors="pt",
            padding=True,
        ).to(self.device)

        with torch.no_grad():
            output_ids = self.model.generate(
                **inputs,
                max_new_tokens=max_tokens,
                do_sample=False,
                temperature=0.1,
            )

        generated = output_ids[0][inputs.input_ids.shape[1]:]
        response = self.processor.decode(generated, skip_special_tokens=True)
        return response

    def batch_predict(self, image_paths: list[str], pair: str = "UNKNOWN", timeframe: str = "H1") -> list[str]:
        """Run predictions on multiple chart images."""
        results = []
        for path in image_paths:
            result = self.predict(path, pair=pair, timeframe=timeframe)
            results.append(result)
        return results


def load_predictor(config_path: str = "../config/model_config.yaml") -> TradingPredictor | None:
    """Load predictor from config. Returns None if no checkpoint exists."""
    with open(config_path) as f:
        config = yaml.safe_load(f)

    checkpoint_dir = Path("../checkpoints")
    if not checkpoint_dir.exists():
        return None

    checkpoints = sorted(checkpoint_dir.iterdir(), reverse=True)
    if not checkpoints:
        return None

    latest = checkpoints[0] / "final"
    if not latest.exists():
        return None

    return TradingPredictor(
        checkpoint_path=str(latest),
        base_model=config["model"]["name"],
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run chart prediction")
    parser.add_argument("--image", type=str, required=True)
    parser.add_argument("--pair", type=str, default="EURUSD")
    parser.add_argument("--timeframe", type=str, default="H1")
    parser.add_argument("--checkpoint", type=str, required=True)
    args = parser.parse_args()

    predictor = TradingPredictor(args.checkpoint)
    result = predictor.predict(args.image, pair=args.pair, timeframe=args.timeframe)
    print(result)
