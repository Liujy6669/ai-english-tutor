# -*- coding: utf-8 -*-
"""
Qwen3.5-4B QLoRA 微调（8GB 显存向）
用法： .venv-train\\Scripts\\python.exe train_lora.py
前置： pip install unsloth trl datasets peft accelerate
数据： 同目录 sft.jsonl（由 make_sft.py 生成）
说明： 8GB 卡把 max_seq_length 降到 1024、batch 1、梯度累积 8；
       如果 OOM，先把 per_device_train_batch_size 降到 1 之外的 1（没写错，就是 1），
       再把 max_seq_length 降到 768。
"""
import json
from pathlib import Path

import torch
from datasets import load_dataset
from transformers import TrainingArguments
from trl import SFTTrainer
from unsloth import FastLanguageModel

BASE = Path(__file__).resolve().parent
MODEL_DIR = r"D:\AI-Models\Qwen3.5-4B-HF"          # 本地 HF 权重；没有就把 model_name 换成 "unsloth/Qwen3.5-4B"
MAX_SEQ = 1024

model, tokenizer = FastLanguageModel.from_pretrained(
    model_name=MODEL_DIR,
    max_seq_length=MAX_SEQ,
    dtype=torch.bfloat16,
    load_in_4bit=True,
)

model = FastLanguageModel.get_peft_model(
    model,
    r=16,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                    "gate_proj", "up_proj", "down_proj"],
    lora_alpha=16,
    lora_dropout=0.05,
    bias="none",
    use_gradient_checkpointing="unsloth",
    random_state=3407,
)

raw = load_dataset("json", data_files=str(BASE / "sft.jsonl"), split="train")


def formatting(example):
    text = tokenizer.apply_chat_template(example["messages"], tokenize=False,
                                         add_generation_prompt=False)
    return {"text": text}


ds = raw.map(formatting, remove_columns=raw.column_names)
ds = ds.train_test_split(test_size=0.05, seed=42)
print(f"训练 {len(ds['train'])} 条 / 验证 {len(ds['test'])} 条")

trainer = SFTTrainer(
    model=model,
    tokenizer=tokenizer,
    train_dataset=ds["train"],
    eval_dataset=ds["test"],
    dataset_text_field="text",
    max_seq_length=MAX_SEQ,
    packing=False,
    args=TrainingArguments(
        per_device_train_batch_size=1,
        gradient_accumulation_steps=8,
        warmup_ratio=0.05,
        num_train_epochs=1,
        learning_rate=2e-4,
        fp16=not torch.cuda.is_bf16_supported(),
        bf16=torch.cuda.is_bf16_supported(),
        logging_steps=5,
        optim="adamw_8bit",
        weight_decay=0.01,
        lr_scheduler_type="linear",
        seed=3407,
        output_dir=str(BASE / "lora_out"),
        save_steps=100,
        save_total_limit=2,
        report_to="none",
    ),
)

trainer.train()
model.save_pretrained(str(BASE / "lora_out"))
tokenizer.save_pretrained(str(BASE / "lora_out"))
print("LoRA 已保存到 finetune/lora_out")
print("转 GGUF： python llama.cpp/convert_lora_to_gguf.py lora_out --outtype f16 --outfile lora.gguf")
print("加载： llama-server ... --lora lora.gguf")
