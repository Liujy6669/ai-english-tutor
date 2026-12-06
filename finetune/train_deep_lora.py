# -*- coding: utf-8 -*-
"""Qwen3.5-4B QLoRA 深度讲解风格训练（Unsloth）。

数据：finetune/gold_deep.jsonl（16 条教研组金样本 × 3 种问法 = 48 条）
输出：finetune/lora_out（LoRA adapter + tokenizer）
"""
import json, os, random, sys, time
from pathlib import Path

ROOT = Path(r"D:\AI工程文件\学习\AI英语私教")
MODEL = r"D:\AI-Models\Qwen3.5-4B-HF"
OUT = ROOT / "finetune" / "lora_out"
MAX_SEQ = 1280

os.environ.setdefault("UNSLOTH_COMPILE_DISABLE", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

import torch
from datasets import Dataset
from unsloth import FastVisionModel, FastLanguageModel
from unsloth import is_bfloat16_supported
from trl import SFTTrainer, SFTConfig

print("torch", torch.__version__, "cuda", torch.cuda.is_available(), flush=True)
if torch.cuda.is_available():
    print("gpu", torch.cuda.get_device_name(0), torch.cuda.get_device_capability(0), flush=True)


def load_model():
    last = None
    for name, fn in (("FastVisionModel", FastVisionModel), ("FastLanguageModel", FastLanguageModel)):
        try:
            print(f"[load] trying {name}", flush=True)
            kwargs = dict(
                model_name=MODEL,
                max_seq_length=MAX_SEQ,
                load_in_4bit=True,
                load_in_8bit=False,
                full_finetuning=False,
                dtype=None,
            )
            model, tok = fn.from_pretrained(**kwargs)
            print(f"[load] OK via {name}: {type(model).__name__}", flush=True)
            return model, tok, name
        except Exception as e:
            last = e
            print(f"[load] {name} failed: {type(e).__name__}: {e}", flush=True)
    raise last


model, tokenizer, loader = load_model()
print("[model] params", sum(p.numel() for p in model.parameters()) / 1e9, "B", flush=True)

targets = r".*(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)$"
model = FastVisionModel.get_peft_model(
    model,
    finetune_vision_layers=False,
    finetune_language_layers=True,
    finetune_attention_modules=True,
    finetune_mlp_modules=True,
    r=16,
    lora_alpha=32,
    lora_dropout=0.05,
    bias="none",
    random_state=42,
    target_modules=targets,
    use_rslora=True,
    loftq_config=None,
)
model.print_trainable_parameters()


def build_text(msgs):
    try:
        return tokenizer.apply_chat_template(
            msgs, tokenize=False, add_generation_prompt=False, enable_thinking=False
        )
    except TypeError:
        return tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False)


rows = []
for line in (ROOT / "finetune" / "gold_deep.jsonl").read_text("utf-8").splitlines():
    if not line.strip():
        continue
    d = json.loads(line)
    sys_msg = ("你是「陆老师」，上海高三英语教师。讲知识点要讲透：先给一句话本质，再讲背后的为什么，"
               "用表格或流程给结构，配正反例，划清边界，最后落到上海高考的变式和相邻考点。"
               "中文讲解，英文例句加粗，不写空话。")
    for q in [d["q"]] + d.get("variants", []):
        text = build_text([
            {"role": "system", "content": sys_msg},
            {"role": "user", "content": q},
            {"role": "assistant", "content": d["a"]},
        ])
        rows.append({"text": text, "cat": d["cat"]})

random.seed(42)
random.shuffle(rows)
ds = Dataset.from_list(rows)
print(f"[data] {len(ds)} samples, avg chars {sum(len(r['text']) for r in rows)//len(rows)}", flush=True)
lens = [len(tokenizer(r["text"], add_special_tokens=False)["input_ids"]) for r in rows[:8]]
print("[data] token lens sample", lens, flush=True)

args = SFTConfig(
    output_dir=str(OUT),
    per_device_train_batch_size=1,
    gradient_accumulation_steps=8,
    warmup_steps=5,
    num_train_epochs=3,
    learning_rate=1e-4,
    fp16=not is_bfloat16_supported(),
    bf16=is_bfloat16_supported(),
    logging_steps=1,
    optim="adamw_8bit",
    weight_decay=0.01,
    lr_scheduler_type="linear",
    seed=42,
    max_length=MAX_SEQ,
    dataset_text_field="text",
    report_to="none",
    save_strategy="no",
)
try:
    trainer = SFTTrainer(model=model, processing_class=tokenizer, train_dataset=ds, args=args)
except TypeError:
    trainer = SFTTrainer(model=model, tokenizer=tokenizer, train_dataset=ds, args=args)

t0 = time.time()
trainer.train()
print(f"[train] done in {(time.time()-t0)/60:.1f} min", flush=True)
OUT.mkdir(parents=True, exist_ok=True)
model.save_pretrained(str(OUT))
tokenizer.save_pretrained(str(OUT))
print(f"[save] {OUT}", flush=True)
