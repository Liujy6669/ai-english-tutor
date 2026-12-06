# -*- coding: utf-8 -*-
"""Qwen3.5-4B QLoRA 深度讲解训练（transformers Trainer 版，绕开 TRL 的视觉预处理）。"""
import json, os, random, time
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
from transformers import Trainer, TrainingArguments, DataCollatorForSeq2Seq
from unsloth import FastVisionModel, is_bfloat16_supported

print("torch", torch.__version__, "cuda", torch.cuda.is_available(), flush=True)
model, tokenizer = FastVisionModel.from_pretrained(
    model_name=MODEL, max_seq_length=MAX_SEQ, load_in_4bit=True,
    load_in_8bit=False, full_finetuning=False, dtype=None,
)
print("[load] OK", type(model).__name__, flush=True)

model = FastVisionModel.get_peft_model(
    model,
    finetune_vision_layers=False, finetune_language_layers=True,
    finetune_attention_modules=True, finetune_mlp_modules=True,
    r=16, lora_alpha=32, lora_dropout=0.05, bias="none",
    random_state=42,
    target_modules=r".*(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)$",
    use_rslora=True, loftq_config=None,
)
model.print_trainable_parameters()
TEXT_TOK = getattr(tokenizer, "tokenizer", tokenizer)

SYS = ("你是「陆老师」，上海高三英语教师。讲知识点要讲透：先给一句话本质，再讲背后的为什么，"
       "用表格或流程给结构，配正反例，划清边界，最后落到上海高考的变式和相邻考点。"
       "中文讲解，英文例句加粗，不写空话。")

rows = []
for line in (ROOT / "finetune" / "gold_deep.jsonl").read_text("utf-8").splitlines():
    if not line.strip():
        continue
    d = json.loads(line)
    for q in [d["q"]] + d.get("variants", []):
        prompt = tokenizer.apply_chat_template(
            [{"role": "system", "content": SYS}, {"role": "user", "content": q}],
            tokenize=False, add_generation_prompt=True, enable_thinking=False,
        )
        answer = d["a"] + "<|im_end|>\n"
        p_ids = TEXT_TOK(prompt, add_special_tokens=False)["input_ids"]
        a_ids = TEXT_TOK(answer, add_special_tokens=False)["input_ids"]
        if len(p_ids) + len(a_ids) > MAX_SEQ:
            keep = MAX_SEQ - len(p_ids)
            if keep < 128:
                p_ids = p_ids[-(MAX_SEQ - 256):]
                keep = 256
            a_ids = a_ids[:keep]
        ids = p_ids + a_ids
        rows.append({
            "input_ids": ids,
            "attention_mask": [1] * len(ids),
            "labels": [-100] * len(p_ids) + a_ids,
        })

random.seed(42)
random.shuffle(rows)
ds = Dataset.from_list(rows)
print("[data]", len(ds), "maxlen", max(len(r["input_ids"]) for r in rows), flush=True)

collator = DataCollatorForSeq2Seq(
    tokenizer=TEXT_TOK, model=None, padding=True,
    label_pad_token_id=-100, pad_to_multiple_of=8,
)
args = TrainingArguments(
    output_dir=str(OUT),
    per_device_train_batch_size=1,
    gradient_accumulation_steps=4,
    num_train_epochs=6,
    learning_rate=2e-4,
    warmup_ratio=0.05,
    bf16=is_bfloat16_supported(),
    fp16=not is_bfloat16_supported(),
    logging_steps=1,
    optim="adamw_8bit",
    weight_decay=0.01,
    lr_scheduler_type="linear",
    seed=42,
    report_to=[],
    save_strategy="no",
    gradient_checkpointing=False,
    max_grad_norm=0.3,
    remove_unused_columns=False,
    dataloader_num_workers=0, dataloader_pin_memory=False,
)
trainer = Trainer(model=model, args=args, train_dataset=ds, data_collator=collator)
t0 = time.time()
trainer.train()
print(f"[train] done {(time.time()-t0)/60:.1f} min", flush=True)
OUT.mkdir(parents=True, exist_ok=True)
model.save_pretrained(str(OUT))
tokenizer.save_pretrained(str(OUT))
print("[save]", OUT, flush=True)


