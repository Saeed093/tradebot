"""Fine-tune Qwen2.5-VL-7B with QLoRA for chart analysis."""

import json
import yaml
import torch
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass

from transformers import (
    AutoProcessor,
    Qwen2VLForConditionalGeneration,
    TrainingArguments,
    Trainer,
    BitsAndBytesConfig,
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from datasets import Dataset
from PIL import Image


@dataclass
class TrainingConfig:
    model_name: str = "Qwen/Qwen2.5-VL-7B-Instruct"
    output_dir: str = "../checkpoints"
    train_file: str = "../../data/processed/train.jsonl"
    val_file: str = "../../data/processed/val.jsonl"
    epochs: int = 5
    batch_size: int = 1
    gradient_accumulation_steps: int = 8
    learning_rate: float = 2e-5
    lora_rank: int = 64
    lora_alpha: int = 128
    max_image_size: int = 1280

    @classmethod
    def from_yaml(cls, model_config_path: str, training_config_path: str) -> "TrainingConfig":
        with open(model_config_path) as f:
            model_cfg = yaml.safe_load(f)
        with open(training_config_path) as f:
            train_cfg = yaml.safe_load(f)

        return cls(
            model_name=model_cfg["model"]["name"],
            lora_rank=model_cfg["lora"]["rank"],
            lora_alpha=model_cfg["lora"]["alpha"],
            epochs=train_cfg["training"]["epochs"],
            batch_size=train_cfg["training"]["batch_size"],
            gradient_accumulation_steps=train_cfg["training"]["gradient_accumulation_steps"],
            learning_rate=train_cfg["training"]["learning_rate"],
            train_file=train_cfg["data"]["train_file"],
            val_file=train_cfg["data"]["val_file"],
            output_dir=train_cfg["output"]["output_dir"],
        )


def load_dataset(file_path: str) -> Dataset:
    """Load a JSONL dataset file."""
    samples = []
    with open(file_path) as f:
        for line in f:
            samples.append(json.loads(line))
    return Dataset.from_list(samples)


def setup_model(config: TrainingConfig):
    """Load base model with 4-bit quantization and apply LoRA."""
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,
        bnb_4bit_use_double_quant=True,
    )

    model = Qwen2VLForConditionalGeneration.from_pretrained(
        config.model_name,
        quantization_config=bnb_config,
        device_map="auto",
        torch_dtype=torch.bfloat16,
    )

    model = prepare_model_for_kbit_training(model)

    lora_config = LoraConfig(
        r=config.lora_rank,
        lora_alpha=config.lora_alpha,
        target_modules=[
            "q_proj", "k_proj", "v_proj", "o_proj",
            "gate_proj", "up_proj", "down_proj",
        ],
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
    )

    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()

    processor = AutoProcessor.from_pretrained(config.model_name)
    return model, processor


def train(config: TrainingConfig):
    """Run the training loop."""
    print(f"[{datetime.now()}] Starting training with config:")
    print(f"  Model: {config.model_name}")
    print(f"  LoRA rank: {config.lora_rank}, alpha: {config.lora_alpha}")
    print(f"  Epochs: {config.epochs}, LR: {config.learning_rate}")

    model, processor = setup_model(config)

    train_dataset = load_dataset(config.train_file)
    val_dataset = load_dataset(config.val_file) if Path(config.val_file).exists() else None

    print(f"  Train samples: {len(train_dataset)}")
    if val_dataset:
        print(f"  Val samples: {len(val_dataset)}")

    output_dir = Path(config.output_dir) / datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir.mkdir(parents=True, exist_ok=True)

    training_args = TrainingArguments(
        output_dir=str(output_dir),
        num_train_epochs=config.epochs,
        per_device_train_batch_size=config.batch_size,
        gradient_accumulation_steps=config.gradient_accumulation_steps,
        learning_rate=config.learning_rate,
        lr_scheduler_type="cosine",
        warmup_ratio=0.05,
        weight_decay=0.01,
        logging_steps=10,
        save_steps=100,
        eval_strategy="steps" if val_dataset else "no",
        eval_steps=50 if val_dataset else None,
        save_total_limit=3,
        bf16=True,
        gradient_checkpointing=True,
        report_to="none",
        remove_unused_columns=False,
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=val_dataset,
    )

    print(f"\n[{datetime.now()}] Training started...")
    trainer.train()

    final_path = output_dir / "final"
    model.save_pretrained(str(final_path))
    processor.save_pretrained(str(final_path))
    print(f"\n[{datetime.now()}] Training complete. Model saved to {final_path}")

    return str(final_path)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Train the trading model")
    parser.add_argument("--config-dir", type=str, default="../config")
    args = parser.parse_args()

    config = TrainingConfig.from_yaml(
        f"{args.config_dir}/model_config.yaml",
        f"{args.config_dir}/training_config.yaml",
    )
    train(config)
