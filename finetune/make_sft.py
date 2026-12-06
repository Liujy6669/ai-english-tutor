# -*- coding: utf-8 -*-
"""
用本地 4B 模型，从知识库里自动造「陆老师风格」的微调数据。
前置：私教服务已启动（127.0.0.1:8080）。
用法： python make_sft.py --n 200 --cat 语法
"""
import argparse
import json
import random
import re
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
KB = BASE.parent / "kb" / "chunks.jsonl"
OUT = BASE / "sft.jsonl"
LLM = "http://127.0.0.1:8080/v1/chat/completions"

SYSTEM = """你是「陆老师」，上海重点高中高三英语教师。用中文讲解，英文例句加粗；先结论后步骤；每个点都落到上海高考怎么考；讲解不超过 400 字。"""

TASKS = [
    ("teach", "请根据下面的资料，像上课一样讲清这个知识点，并说明上海高考会怎么考：\n\n{chunk}"),
    ("quiz", "请根据下面的资料，出一道上海高考风格的题（附答案和解析），只出 1 道：\n\n{chunk}"),
    ("vocab", "请把下面资料里的核心词汇/短语做成一张高考向词汇卡（词根、搭配、辨析、例句）：\n\n{chunk}"),
]


def call(prompt, max_tokens=700):
    payload = {
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
        "stream": False, "temperature": 0.7, "max_tokens": max_tokens,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(LLM, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"].strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--cat", default="")
    ap.add_argument("--min-len", type=int, default=300)
    args = ap.parse_args()

    chunks = [json.loads(l) for l in KB.read_text("utf-8").splitlines() if l.strip()]
    chunks = [c for c in chunks if len(c["text"]) >= args.min_len]
    if args.cat:
        chunks = [c for c in chunks if args.cat in c["cat"]]
    random.shuffle(chunks)
    chunks = chunks[: args.n * 2]

    done = set()
    if OUT.exists():
        for line in OUT.read_text("utf-8").splitlines():
            try:
                done.add(json.loads(line)["meta"]["chunk_id"])
            except Exception:
                pass

    n = 0
    with OUT.open("a", encoding="utf-8") as f:
        for c in chunks:
            if n >= args.n:
                break
            if c["id"] in done:
                continue
            kind, tpl = random.choice(TASKS)
            try:
                answer = call(tpl.format(chunk=c["text"][:1200]))
            except Exception as exc:
                print("  ! 生成失败：", exc)
                time.sleep(3)
                continue
            if len(answer) < 60:
                continue
            rec = {
                "messages": [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": f"【{c['cat']}｜{c['source']} 第{c['page']}页】\n" + tpl.format(chunk=c["text"][:1200])},
                    {"role": "assistant", "content": answer},
                ],
                "meta": {"chunk_id": c["id"], "kind": kind, "source": c["source"], "page": c["page"]},
            }
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            n += 1
            print(f"[{n}/{args.n}] {kind} · {c['source']} P{c['page']}")
    print(f"完成，写入 {OUT}")


if __name__ == "__main__":
    main()
