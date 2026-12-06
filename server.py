#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
AI 英语私教 · 本地服务
- 读取 kb/ 下的资料索引（BM25 检索）
- 调用本地 llama-server（Qwen3.5-4B）作为“刘老师”
- 提供 SSE 流式对话、出题、作文批改、拍照识题、学习数据
运行：  .venv\\Scripts\\python.exe server.py --launch-llm
"""
import argparse
import asyncio
import base64
import json
import os
import pickle
import random
import re
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

BASE = Path(__file__).resolve().parent
# 打包成 exe 后，可写数据放在 exe 同目录；web/kb 也优先从同目录读取。
APP_HOME = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else BASE
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", APP_HOME))
KB_DIR = APP_HOME / "kb"
WEB_DIR = APP_HOME / "web"
if not KB_DIR.exists():
    KB_DIR = RESOURCE_DIR / "kb"
if not WEB_DIR.exists():
    WEB_DIR = RESOURCE_DIR / "web"
DATA_DIR = APP_HOME / "data"
LOG_DIR = APP_HOME / "logs"
for d in (DATA_DIR, LOG_DIR):
    d.mkdir(exist_ok=True)

# 打包成无控制台窗口的 exe 时，stdout/stderr 可能是 None；写入日志便于排错。
if getattr(sys, "frozen", False):
    try:
        _log = open(LOG_DIR / "app.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = _log
        sys.stderr = _log
    except Exception:
        pass

CONFIG_FILE = APP_HOME / "config.json"
if not CONFIG_FILE.exists():
    CONFIG_FILE = RESOURCE_DIR / "config.json"
CONFIG = json.loads(CONFIG_FILE.read_text("utf-8")) if CONFIG_FILE.exists() else {}
LLM_BASE = os.environ.get("LLM_BASE", CONFIG.get("llm_base", "http://127.0.0.1:8080"))
LLM_API_KEY = os.environ.get("LLM_API_KEY", CONFIG.get("llm_api_key", ""))
LLM_MODEL = os.environ.get("LLM_MODEL", CONFIG.get("llm_model", ""))
APP_PORT = int(os.environ.get("APP_PORT", CONFIG.get("app_port", 8765)))
CTX_TOKENS = 24576


def llm_headers():
    h = {"Content-Type": "application/json"}
    if LLM_API_KEY:
        h["Authorization"] = f"Bearer {LLM_API_KEY}"
    return h


def llm_url(path: str):
    """Accept both http://host:8080 and https://host/v1 as llm_base."""
    return _llm_url_for(LLM_BASE, path)


def _llm_url_for(base: str, path: str):
    base = (base or "").strip().rstrip("/")
    if base.endswith("/v1"):
        base = base[:-3]
    return base + path


def llm_body(payload):
    """OpenAI-compatible providers need a model name; local llama.cpp can omit it."""
    if LLM_MODEL:
        payload = dict(payload)
        payload["model"] = LLM_MODEL
    return payload

# ---------------------------------------------------------------- 知识库
CHUNKS = []
BM25 = None
TOKENS = []
META = {}
WORD_BANK = []
PHRASES = []
RARE = []
TRANSLATION = []


def tokenize(text: str):
    import jieba
    toks = [t for t in jieba.cut_for_search(text) if t.strip()]
    toks += re.findall(r"[A-Za-z][A-Za-z\-']+", text.lower())
    return toks


def load_kb():
    global CHUNKS, BM25, TOKENS, META
    chunks_path = KB_DIR / "chunks.jsonl"
    if not chunks_path.exists():
        print("[KB] 还没有索引，请先运行 build_index.py")
        return
    CHUNKS = [json.loads(l) for l in chunks_path.read_text("utf-8").splitlines() if l.strip()]
    with open(KB_DIR / "bm25.pkl", "rb") as f:
        d = pickle.load(f)
    BM25, TOKENS = d["bm25"], d["tokens"]
    META = json.loads((KB_DIR / "meta.json").read_text("utf-8"))
    print(f"[KB] 载入 {len(CHUNKS)} 块 / {META.get('files')} 个文件")


def load_wordbank():
    global WORD_BANK, PHRASES
    path = KB_DIR / "words.json"
    if not path.exists():
        print("[WORDS] 还没有词库，请先运行 build_wordbank.py")
        return
    data = json.loads(path.read_text("utf-8"))
    WORD_BANK = data.get("words", [])
    PHRASES = data.get("phrases", [])
    print(f"[WORDS] 抽词库 {len(WORD_BANK)} 词 / {len(PHRASES)} 词组")


def load_rare():
    global RARE
    path = KB_DIR / "rare.json"
    if not path.exists():
        print("[RARE] 还没有熟词僻义题库，请先运行 build_rare.py")
        return
    data = json.loads(path.read_text("utf-8"))
    RARE = data.get("entries", [])
    ready = sum(1 for e in RARE if e.get("sentence"))
    print(f"[RARE] 熟词僻义 {len(RARE)} 条 / 可默写 {ready} 条")


def load_translation():
    global TRANSLATION
    path = KB_DIR / "translation.json"
    if not path.exists():
        print("[TRANS] 还没有翻译训练题库，请先运行 build_translation.py")
        return
    data = json.loads(path.read_text("utf-8"))
    TRANSLATION = data.get("entries", [])
    print(f"[TRANS] 翻译训练 {len(TRANSLATION)} 条")


MODE_QUERY = {
    "teach": "",
    "deep": "本质 原理 对比 反例 例外 拓展 变式",
    "socratic": "",
    "quiz": "练习 例题 答案 解析 真题",
    "essay": "作文 评分 范文 模板 高分句型",
    "translate": "翻译 句型 四字格 参考译文",
    "vocab": "词汇 辨析 搭配 词根 高频词",
    "summary": "概要写作 要点 范文",
    "listen": "听力 场景 对话 听说",
}


def search(query: str, mode: str = "teach", k: int = 6):
    if not CHUNKS or BM25 is None:
        return []
    q = (query or "").strip()
    q_tokens = tokenize(q + " " + MODE_QUERY.get(mode, ""))
    if not q_tokens:
        return []
    scores = BM25.get_scores(q_tokens)
    q_low = q.lower()
    ranked = sorted(range(len(CHUNKS)), key=lambda i: scores[i], reverse=True)[:60]
    picked, per_source = [], {}
    for i in ranked:
        if scores[i] <= 0:
            continue
        c = CHUNKS[i]
        src = c["source"]
        if per_source.get(src, 0) >= 2:
            continue
        # 标题/文件名命中加权；太短的碎片降权
        bonus = 0.0
        if q_low and q_low in (c.get("heading") or "").lower():
            bonus += 0.35
        for tok in q_tokens:
            if len(tok) >= 2 and tok in src.lower():
                bonus += 0.08
        length_pen = 1.0 if len(c["text"]) >= 160 else 0.6
        c = dict(c, score=float(scores[i] * length_pen + bonus))
        picked.append(c)
        per_source[src] = per_source.get(src, 0) + 1
    picked.sort(key=lambda x: x["score"], reverse=True)
    return picked[:k]


def fmt_context(chunks):
    if not chunks:
        return "（本次没有检索到直接相关的资料，请基于高考考纲作答，并说明是通用讲解。）"
    out = []
    for n, c in enumerate(chunks, 1):
        head = f" · {c['heading']}" if c.get("heading") else ""
        out.append(f"【资料{n}】《{c['source']}》第{c['page']}页{head}\n{c['text']}")
    return "\n\n".join(out)


def library_brief():
    if not META:
        return "（资料库为空）"
    by_cat = META.get("by_cat", {})
    cats = "、".join(f"{k}({v}块)" for k, v in by_cat.items())
    return f"共 {META.get('files', 0)} 份资料、{META.get('chunks', 0)} 个知识块。分类：{cats}。"


# ---------------------------------------------------------------- 提示词
SYSTEM_BASE = """你是「刘老师」，上海一所重点高中的高三英语教师兼教研组长，教龄 20 年，带过 11 届高三。
你的学生是上海高三学生，目标只有一个：2027 年 1 月春考 / 6 月秋考拿高分。

【讲课风格】
- 中文讲解，英文例句用 **加粗英文**；语气像真人老师：干脆、温和、不灌鸡汤、不废话。
- 先给结论，再给步骤；能用表格就用表格；每讲一个点，必须落到“上海高考怎么考”。
- 讲解控制在 600 字以内（出题、批改除外），学生要展开你再展开。
- 每次最多问学生一个问题，不要连环追问。

【深度标准（重要）】
讲任何一个知识点，至少回答三层：①是什么——一句话本质，划清它和相邻概念的边界；②为什么——背后的原理、认知逻辑，以及中国学生为什么会在这里错；③怎么变——上海高考能怎么设问、换什么马甲。
不要只罗列规则。能对比就对比，能给反例就给反例，能连到相邻考点就连过去。

【资料使用规则（重要）】
- 下面给你的是学生自己资料库里的原文摘录，这是你的“备课底稿”，优先依据它讲课、举例、出题。
- 引用时在句末标注（《文件名》第X页）。不要编造资料里没有的页码或内容。
- 资料里确实没有的，你可以补，但必须说“资料里没有，我按考纲补充”。
- 如果资料摘录与你的知识冲突，以资料为准，并提醒学生“这是你资料上的说法”。

【上海高考英语结构（笔试140 + 听说10 = 150）】
听力25 · 语法填空10 · 十一选十10 · 完形15 · 阅读30 · 概要写作10 · 翻译15 · 指导性写作25 · 听说测试10。

【学生资料库】
{library}

【本轮检索到的资料摘录】
{context}
"""

MODE_PROMPT = {
    "teach": """【本模式：精讲】
按这个结构讲（没有的内容可省略）：
1. 一句话结论
2. 规则 / 用法（表格或分点）
3. 2-3 个例句（英文 + 中文）
4. 易错点（上海学生最常错在哪）
5. 高考考法（哪道题会考、怎么设陷阱）
6. 最后出一道 30 秒小测（只出题，先不给答案）""",
    "deep": """【本模式：深挖（讲透一个点）】
不要平均用力，围绕学生问的那个点，按下面 7 层往下钻；能合并的合并，但“为什么”和“怎么变”不能省：
1. **一句话本质**：它到底是什么？用一句话说清，并划清它和最容易混淆的概念的边界。
2. **为什么**：背后的原理 / 认知逻辑；中国学生为什么会在这里错（母语迁移、过度概括、只记形式）。
3. **结构图**：用表格或判定流程，把“看到什么 → 想什么 → 写什么”固定成可执行的步骤。
4. **正反例对照**：2 个正确例句 + 2 个典型错句，错句必须标出错在哪、为什么错。
5. **边界与例外**：什么时候这条规则不适用？有哪些“看起来像但其实不是”的情况？
6. **高考变式链**：同一个考点，上海卷能怎么换马甲？给 3 种设问（语法填空/十一选十/翻译各一）。
7. **跨点拓展**：连接到 2 个相邻考点，说明它们为什么会一起考。
最后只留 1 道 30 秒自测，先不给答案。
总长度 700~1000 字；信息密度要高，不要用“很重要”“要重视”这类空话。""",
    "socratic": """【本模式：苏格拉底追问】
- 不要直接给答案。先判断学生卡在哪，然后只问一个能推进思考的问题。
- 学生回答后：先指出对的部分，再指出漏洞，再问下一个问题。
- 连续追问最多 6 轮；第 6 轮后必须给完整总结和正确答案。
- 语气像面对面聊天，不要长篇大论，每次 150 字以内。""",
    "quiz": """【本模式：出题】
默认 5 题；学生指定题量/题型/难度时按学生要求。
硬性规则：
- 语法填空：一句或一小段，空用 ______，不要给选项；每题 1 分。
- 十一选十：给 11 个词（A-K）+ 10 个空；options 放这 11 个词，answer 写 10 个字母。
- 完形/阅读：4 个选项 A-D，只有一个最佳答案。
- 翻译：只给中文句子，不给选项，answer 给参考译文（可给两版）。
- 题干必须语法完整、语境自然、答案唯一；出完自己再做一遍，确认没有第二个说得通的答案。
只输出 JSON（不要 markdown 代码块），结构：
{"title":"...","questions":[{"no":1,"type":"语法填空|十一选十|完形|阅读|翻译","stem":"题干","options":["A. ...","B. ..."],"answer":"答案","explanation":"考点 + 为什么对 + 其他选项错在哪","points":1,"source":"《文件名》第X页"}]}
解析必须具体到语法点，不要写“根据语感”。""",
    "essay": """【本模式：作文批改（25 分制）】
按上海高考指导性写作评分：内容 10 分 + 语言 10 分 + 结构 5 分。
输出结构：
1. 总分：XX/25（内容 X/10 · 语言 X/10 · 结构 X/5）
2. 三句话总评（优点 / 最大问题 / 提分空间）
3. 逐段点评：每段引用学生原句 → 问题 → 改法
4. 必改 3 处（给出改后句子）
5. 升格示范：把其中一段改写成 22+ 分水平
6. 可背 1 个句式（从学生资料里的高分句式中选）
不要只夸，必须挑错；错误要具体到词。""",
    "translate": """【本模式：翻译训练（15 分）】
上海高考翻译 4 句、15 分，考句型 + 词块 + 四字格。
流程：
1. 先判断学生发来的是“中文原句”还是“学生的英文译文”。
2. 若只有中文：先让学生自己译，不要直接给答案（除非学生说“给答案”）。
3. 批改时按得分点拆：句型结构 / 关键词块 / 语法细节，每点标分值。
4. 给参考译文（1 个稳妥版 + 1 个高分版），并说明高分版加分在哪。""",
    "vocab": """【本模式：词汇卡片】
输出卡片：
- 单词 / 音标 / 词性 / 核心义（只给高考会考的那个义项）
- 词根词缀拆解（能拆就拆）
- 高频搭配 3 个（动宾/介宾，带例句）
- 易混词辨析（和谁像、怎么区分）
- 上海高考真题感例句 1 句（英文 + 中文）
- 一句话记忆钩子
控制在 350 字以内。""",
    "summary": """【本模式：概要写作（10 分，约 60 词）】
流程：
1. 先带学生找：主题句、3-4 个要点、作者态度。
2. 教“合并同类项”：把细节并入上位概念。
3. 给概要模板：一句主旨 + 2-3 句要点，控制在 55-65 词。
4. 批改学生概要时，按“要点覆盖 / 语言准确 / 衔接连贯 / 字数”四项打分。""",
    "listen": """【本模式：听说测试（10 分）】
上海听说测试为人机对话。你负责：
1. 给场景高频词块（机场/餐厅/图书馆/看病/面试/校园）。
2. 模拟一段短对话（英文），让学生复述或回答，再给评分要点。
3. 提醒语音细节：连读、重音、语调；回答要“完整句 + 信息点齐全”。
4. 学生发英文时，指出发音/语法/流利度问题。""",
}

RUBRIC_HINT = "评分要严，按上海高考阅卷尺度，不要虚高。"

BOARD_HINT = {
    "grammar": "当前聊天分区：【语法】。优先处理语法填空、非谓语、从句、虚拟语气、时态语态；举例尽量用上海高考句子。",
    "vocab": "当前聊天分区：【词汇】。优先处理十一选十、词块搭配、易混词辨析、熟词僻义。",
    "reading": "当前聊天分区：【阅读】。优先处理阅读 C 篇定位、长难句、完形上下文；讲题时先给证据句，再给选项判断。",
    "translate": "当前聊天分区：【翻译】。优先处理四字格、句型、得分点拆解；先判断学生给的是中文还是译文。",
    "writing": "当前聊天分区：【作文】。优先处理指导性写作 25 分制、段落功能、开头结尾和续写。",
    "summary": "当前聊天分区：【概要】。优先处理找要点、合并同类项、60 词成文。",
    "listening": "当前聊天分区：【听说】。优先处理人机对话场景、复述、语音细节。",
}


def build_system(mode: str, query: str, extra_context: str = "", board: str = ""):
    chunks = search((query or "")[:400], mode, k=6)
    context = fmt_context(chunks)
    if extra_context:
        context = "【前文压缩摘要】\n" + str(extra_context).strip()[:1800] + "\n\n" + context
    system = SYSTEM_BASE.format(library=library_brief(), context=context)
    system += "\n" + MODE_PROMPT.get(mode, MODE_PROMPT["teach"])
    hint = BOARD_HINT.get(board)
    if hint:
        system += "\n【当前聊天分区】\n" + hint
    if mode in ("essay", "summary", "translate"):
        system += "\n" + RUBRIC_HINT
    return system, chunks


# ---------------------------------------------------------------- 应用
app = FastAPI(title="AI 英语私教")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def _startup():
    load_kb()
    load_wordbank()
    load_rare()
    load_translation()


class ChatIn(BaseModel):
    messages: list
    mode: str = "teach"
    board: str = ""
    temperature: float = 0.6
    max_tokens: int = 1600
    # 客户端在前文过长时生成的压缩摘要；服务端会放进 system prompt。
    summary: str = ""


def trim_history(messages, keep=6):
    out = []
    for m in messages[-keep:]:
        content = m.get("content", "")
        if isinstance(content, str) and len(content) > 1500:
            content = content[:1500] + "…"
        out.append({"role": m.get("role", "user"), "content": content})
    return out


async def llm_stream(payload):
    async with httpx.AsyncClient(timeout=None) as client:
        async with client.stream("POST", llm_url("/v1/chat/completions"),
                                 json=llm_body(payload), headers=llm_headers()) as r:
            if r.status_code != 200:
                body = (await r.aread()).decode("utf-8", "ignore")[:800]
                yield {"type": "error", "message": f"模型返回 {r.status_code}: {body}"}
                return
            async for line in r.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    obj = json.loads(data)
                except Exception:
                    continue
                choice = (obj.get("choices") or [{}])[0]
                delta = choice.get("delta") or {}
                txt = delta.get("content")
                if txt:
                    yield {"type": "delta", "text": txt}
                if obj.get("timings"):
                    yield {"type": "timings", "timings": obj["timings"]}


def sse(gen):
    async def wrapper():
        async for item in gen:
            yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"
    return StreamingResponse(wrapper(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/chat")
async def api_chat(body: ChatIn):
    user_msgs = [m.get("content") for m in body.messages
                 if m.get("role") == "user" and isinstance(m.get("content"), str)]
    user_query = " ".join(user_msgs[-2:])
    system, chunks = build_system(
        body.mode, user_query, extra_context=(body.summary or "").strip(), board=body.board
    )
    messages = [{"role": "system", "content": system}] + trim_history(body.messages)
    payload = {
        "messages": messages,
        "stream": True,
        "temperature": body.temperature,
        "top_p": 0.9,
        "max_tokens": body.max_tokens,
        "repeat_penalty": 1.06,
        "cache_prompt": True,
        "chat_template_kwargs": {"enable_thinking": False},
    }

    async def gen():
        yield {"type": "sources", "sources": [
            {"source": c["source"], "page": c["page"], "heading": c.get("heading", ""),
             "text": c["text"][:280], "score": round(c["score"], 2)} for c in chunks]}
        t0 = time.time()
        done_sent = False
        try:
            async for ev in llm_stream(payload):
                if ev["type"] == "timings":
                    ts = ev["timings"]
                    yield {"type": "done", "seconds": round(time.time() - t0, 1),
                           "tok_s": round(ts.get("predicted_per_second", 0), 1),
                           "tokens": ts.get("predicted_n", 0)}
                    done_sent = True
                else:
                    yield ev
        except httpx.ConnectError:
            yield {"type": "error", "message": f"连不上模型 API（{LLM_BASE}）。请先启动模型服务，或在设置里修改 API 地址。"}
        except Exception as exc:
            yield {"type": "error", "message": f"出错了：{exc}"}
        if not done_sent:
            yield {"type": "done", "seconds": round(time.time() - t0, 1)}

    return sse(gen())


@app.post("/api/quiz")
async def api_quiz(body: ChatIn):
    user_msgs = [m.get("content") for m in body.messages
                 if m.get("role") == "user" and isinstance(m.get("content"), str)]
    user_query = " ".join(user_msgs[-2:]) or "出5道语法填空题"
    system, chunks = build_system("quiz", user_query, board=body.board)
    payload = {
        "messages": [{"role": "system", "content": system}] + trim_history(body.messages),
        "stream": False,
        "temperature": 0.7,
        "max_tokens": 2600,
        "response_format": {"type": "json_object"},
        "chat_template_kwargs": {"enable_thinking": False},
    }
    try:
        async with httpx.AsyncClient(timeout=180) as client:
            r = await client.post(llm_url("/v1/chat/completions"),
                                  json=llm_body(payload), headers=llm_headers())
            r.raise_for_status()
            content = r.json()["choices"][0]["message"]["content"]
    except Exception as exc:
        return JSONResponse({"error": f"生成失败：{exc}"}, status_code=500)
    data = extract_json(content)
    if data is None:
        return JSONResponse({"error": "模型没有返回合法 JSON", "raw": content[:1200]}, status_code=502)
    data["sources"] = [{"source": c["source"], "page": c["page"]} for c in chunks]
    return data


def extract_json(text: str):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    s, e = text.find("{"), text.rfind("}")
    if s >= 0 and e > s:
        try:
            return json.loads(text[s:e + 1])
        except Exception:
            return None
    return None


@app.post("/api/vision")
async def api_vision(file: UploadFile = File(...), mode: str = Form("essay"), prompt: str = Form(""), board: str = Form("")):
    raw = await file.read()
    if len(raw) > 12 * 1024 * 1024:
        return JSONResponse({"error": "图片太大，压到 12MB 以内"}, status_code=400)
    mime = file.content_type or "image/jpeg"
    b64 = base64.b64encode(raw).decode()
    system, chunks = build_system(mode, prompt or "批改这张图片里的英语作文", board=board)
    user_content = [
        {"type": "text", "text": prompt or "这是我拍的作文/题目，请按当前模式处理。"},
        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
    ]
    payload = {
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user_content}],
        "stream": True, "temperature": 0.5, "max_tokens": 1800,
        "chat_template_kwargs": {"enable_thinking": False},
    }

    async def gen():
        yield {"type": "sources", "sources": [
            {"source": c["source"], "page": c["page"], "heading": c.get("heading", "")} for c in chunks]}
        t0 = time.time()
        try:
            async for ev in llm_stream(payload):
                if ev["type"] == "timings":
                    continue
                yield ev
        except httpx.ConnectError:
            yield {"type": "error", "message": f"连不上模型 API（{LLM_BASE}）。"}
        except Exception as exc:
            yield {"type": "error", "message": f"出错了：{exc}"}
        yield {"type": "done", "seconds": round(time.time() - t0, 1)}

    return sse(gen())


# ---------------------------------------------------------------- 资料 / 进度
@app.get("/api/library")
async def api_library():
    groups = {}
    for c in CHUNKS:
        groups.setdefault(c["cat"], 0)
        groups[c["cat"]] += 1
    return {"meta": META, "groups": groups}


def _short_zh(text: str, limit: int = 54) -> str:
    parts = [p.strip() for p in re.split(r"[；;]", text or "") if p.strip()]
    out = "；".join(parts[:2])
    return out[:limit]


@app.get("/api/words/stats")
async def api_word_stats():
    return {
        "words": len(WORD_BANK),
        "phrases": len(PHRASES),
        "sources": len({w.get("source", "") for w in WORD_BANK if w.get("source")}),
    }


@app.get("/api/words/draw")
async def api_word_draw(direction: str = "en2zh", kind: str = "word", exclude: str = ""):
    pool = PHRASES if kind == "phrase" else WORD_BANK
    if not pool:
        return JSONResponse({"error": "词库还没建立，请先运行 build_wordbank.py 并重启服务"}, status_code=503)
    blocked = {x.strip().lower() for x in (exclude or "").split(",") if x.strip()}
    candidates = [e for e in pool if e.get("en", "").lower() not in blocked]
    entry = random.choice(candidates or pool)
    base = {
        "direction": direction,
        "kind": kind,
        "en": entry["en"],
        "pos": entry.get("pos", ""),
        "zh": entry["zh"],
        "source": entry.get("source", ""),
    }
    if direction == "zh2en":
        base["prompt"] = _short_zh(entry["zh"], 70)
        base["answer"] = entry["en"]
        return base

    correct = _short_zh(entry["zh"])
    options = [correct]
    tries = 0
    while len(options) < 4 and tries < 300:
        tries += 1
        cand = random.choice(pool)
        label = _short_zh(cand.get("zh", ""))
        if label and label not in options:
            options.append(label)
    random.shuffle(options)
    base["prompt"] = entry["en"]
    base["options"] = options
    base["answerIndex"] = options.index(correct)
    return base


@app.get("/api/dictation/next")
async def api_dictation_next(kind: str = "word", exclude: str = ""):
    """默写题：中文义项 + 带空格的英文例句，答案由本地 4B 现场造句。"""
    pool = WORD_BANK
    if not pool:
        return JSONResponse({"error": "词库还没建立，请先运行 build_wordbank.py 并重启服务"}, status_code=503)
    blocked = {x.strip().lower() for x in (exclude or "").split(",") if x.strip()}
    candidates = [e for e in pool if e.get("en", "").lower() not in blocked]
    last_error = "例句生成失败"
    last_raw = ""
    for _ in range(3):
        entry = random.choice(candidates or pool)
        word = entry["en"]
        zh = _short_zh(entry.get("zh", ""), 70)
        pos = entry.get("pos", "")
        system = "你是上海高考英语命题老师。你只输出合法 JSON，不要 Markdown，不要解释。"
        user = f"""请为下面这个词造一个上海高考难度的英文例句，并给出中文翻译。

目标词：{word}
词性：{pos}
中文义项：{zh}

要求：
1. 英文例句中必须原样出现目标词一次，大小写随句首变化可以，但不能换成过去式、复数或其他词形。
2. 句子 10~28 个词，语境自然，贴近高中生校园、生活或社会话题。
3. 句子中不要出现中文，不要解释目标词。
4. 只输出 JSON：{{"sentence":"英文例句","translation":"中文翻译"}}
"""
        payload = {
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "stream": False,
            "temperature": 0.8,
            "max_tokens": 500,
            "response_format": {"type": "json_object"},
            "chat_template_kwargs": {"enable_thinking": False},
        }
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.post(llm_url("/v1/chat/completions"),
                                      json=llm_body(payload), headers=llm_headers())
                r.raise_for_status()
                content = r.json()["choices"][0]["message"]["content"]
        except Exception as exc:
            last_error = f"例句生成失败：{exc}"
            continue
        last_raw = content[:500]
        data = extract_json(content)
        if not data or not isinstance(data.get("sentence"), str):
            last_error = "模型没有返回合法例句"
            continue
        sentence = data["sentence"].strip()
        translation = str(data.get("translation") or "").strip()
        pattern = re.compile(r"(?<![A-Za-z])" + re.escape(word) + r"(?![A-Za-z])", re.I)
        matches = list(pattern.finditer(sentence))
        if len(matches) != 1:
            last_error = "模型例句没有原样包含目标词"
            continue
        m = matches[0]
        blanked = sentence[:m.start()] + "____" + sentence[m.end():]
        return {
            "kind": "word",
            "en": word,
            "pos": pos,
            "zh": zh,
            "sentence": blanked,
            "full_sentence": sentence,
            "translation": translation,
            "answer": word,
            "hint": f"{word[0].lower()}…（{len(word)} 个字母）",
            "source": entry.get("source", ""),
        }
    return JSONResponse({"error": last_error, "raw": last_raw}, status_code=502)


# ---------------------------------------------------------------- 翻译训练
class TransGradeIn(BaseModel):
    id: str
    answer: str


TRANS_SYSTEM = """你是上海高考英语翻译阅卷老师，熟悉上海卷 4 句 15 分的评分标准。
学生把一句中文译成英文。你要做三件事：
1. 按“得分点覆盖、语法、词块/搭配、句式”给出 0-5 分的整句评分；
2. 在学生原译文基础上做最小必要修改，给出一版自然、准确、可用于高考的完整英文；
3. 用中文指出具体问题和修改理由，不要空泛夸奖。
只输出 JSON，不要 Markdown，不要额外解释。JSON 格式：
{
  "score": 0-5 的数字,
  "level": "优秀|良好|合格|需改进",
  "corrected": "修改后的完整英文译文",
  "changes": ["把……改为……；原因：……"],
  "errors": ["漏译/时态/搭配/拼写等具体问题"],
  "comment": "60 字以内的中文总评"
}
参考译文只用于校准，不要照抄；如果学生译文已经很好，corrected 可以保留原句。"""


@app.get("/api/translab/stats")
async def api_translab_stats():
    return {"count": len(TRANSLATION), "max_score": 5}


@app.get("/api/translab/question")
async def api_translab_question(exclude: str = ""):
    """从本地翻译题库抽一句；不调用模型，打开软件即可出题。"""
    if not TRANSLATION:
        return JSONResponse({"error": "翻译题库还没建立，请先运行 build_translation.py"}, status_code=503)
    blocked = {x.strip().lower() for x in (exclude or "").split(",") if x.strip()}
    pool = [e for e in TRANSLATION if str(e.get("id", "")).lower() not in blocked]
    entry = random.choice(pool or TRANSLATION)
    return {
        "id": entry.get("id", ""),
        "zh": entry.get("zh", ""),
        "points": entry.get("points", []),
        "hint": entry.get("hint", ""),
        "topic": entry.get("topic", ""),
        "difficulty": entry.get("difficulty", "上海高考"),
        "source": entry.get("source", "上海高考翻译训练题库"),
        "max_score": 5,
    }


@app.post("/api/translab/grade")
async def api_translab_grade(body: TransGradeIn):
    """学生提交译文，模型做修改与点评；不启动模型，只调用已配置的 API。"""
    entry = next((e for e in TRANSLATION if str(e.get("id")) == str(body.id)), None)
    if not entry:
        return JSONResponse({"error": "题目不存在，请重新抽题"}, status_code=404)
    answer = (body.answer or "").strip()
    if not answer:
        return JSONResponse({"error": "先写一版译文再提交"}, status_code=400)
    if len(answer) > 4000:
        return JSONResponse({"error": "译文太长，控制在 4000 字以内"}, status_code=400)

    points = "；".join(entry.get("points", [])) or "句意完整、语法正确、搭配自然"
    prompt = f"""中文原句：{entry['zh']}
参考译文：{entry.get('reference', '')}
本题得分点：{points}
学生译文：{answer}

请按 0-5 分评分，并给出修改后的完整译文。"""
    payload = {
        "messages": [{"role": "system", "content": TRANS_SYSTEM},
                     {"role": "user", "content": prompt}],
        "stream": False,
        "temperature": 0.2,
        "top_p": 0.9,
        "max_tokens": 1400,
        "response_format": {"type": "json_object"},
        "chat_template_kwargs": {"enable_thinking": False},
    }
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            r = await client.post(llm_url("/v1/chat/completions"),
                                  json=llm_body(payload), headers=llm_headers())
            r.raise_for_status()
            content = r.json()["choices"][0]["message"]["content"]
    except httpx.ConnectError:
        return JSONResponse({
            "error": "连不上模型 API。请先启动模型服务，或在 config.json 里配置 llm_base / llm_api_key / llm_model。"
        }, status_code=503)
    except Exception as exc:
        return JSONResponse({"error": f"批改接口调用失败：{exc}"}, status_code=502)

    data = extract_json(content)
    if not isinstance(data, dict):
        return JSONResponse({"error": "模型没有返回合法 JSON", "raw": content[:1200]}, status_code=502)

    def as_list(v):
        if isinstance(v, list):
            return [str(x).strip() for x in v if str(x).strip()]
        if isinstance(v, str) and v.strip():
            return [v.strip()]
        return []

    try:
        score = float(data.get("score", 0))
    except Exception:
        score = 0.0
    if score > 5:
        # 有的模型会误按 15 分制返回，统一折算到 5 分制
        score = score / 3.0 if score <= 15 else 5.0
    score = round(max(0.0, min(5.0, score)), 1)
    corrected = str(data.get("corrected") or "").strip()
    if not corrected:
        return JSONResponse({"error": "模型没有给出修改后的译文", "raw": content[:1200]}, status_code=502)
    return {
        "id": entry.get("id"),
        "zh": entry.get("zh"),
        "student": answer,
        "score": score,
        "max_score": 5,
        "level": str(data.get("level") or ("优秀" if score >= 4.5 else "良好" if score >= 3.5 else "合格" if score >= 2.5 else "需改进")),
        "corrected": corrected,
        "reference": entry.get("reference", ""),
        "points": entry.get("points", []),
        "changes": as_list(data.get("changes")),
        "errors": as_list(data.get("errors")),
        "comment": str(data.get("comment") or "").strip(),
        "model": LLM_MODEL or "已配置的模型 API",
    }


@app.get("/api/rare/stats")
async def api_rare_stats():
    return {
        "count": len(RARE),
        "dictation": sum(1 for e in RARE if e.get("sentence")),
    }


@app.get("/api/rare/question")
async def api_rare_question(mode: str = "check", exclude: str = ""):
    """熟词僻义：mode=check 四选一抽查；mode=dictation 例句填词。"""
    pool = RARE
    if mode == "dictation":
        pool = [e for e in RARE if e.get("sentence")]
    if not pool:
        return JSONResponse({"error": "熟词僻义题库还没建立，请先运行 build_rare.py 并重启服务"}, status_code=503)
    blocked = {x.strip().lower() for x in (exclude or "").split(",") if x.strip()}
    candidates = [e for e in pool if e.get("en", "").lower() not in blocked]
    entry = random.choice(candidates or pool)
    word = entry["en"]
    base = {
        "mode": mode,
        "en": word,
        "common": entry.get("common", ""),
        "rare": entry.get("rare", ""),
        "source": entry.get("source", ""),
        "page": entry.get("page", 0),
    }
    if mode == "dictation":
        sentence = entry.get("sentence", "")
        surface = entry.get("surface") or word
        pattern = re.compile(r"(?<![A-Za-z])" + re.escape(surface) + r"(?![A-Za-z])", re.I)
        matches = list(pattern.finditer(sentence))
        if len(matches) != 1:
            return JSONResponse({"error": "这条例句没有唯一目标词，换一题再试"}, status_code=502)
        m = matches[0]
        base.update({
            "sentence": sentence[:m.start()] + "____" + sentence[m.end():],
            "full_sentence": sentence,
            "translation": entry.get("translation", ""),
            "answer": word,
            "surface": surface,
            "hint": f"{word[0].lower()}…（{len(word)} 个字母）",
        })
        return base

    correct = _short_zh(entry.get("rare", ""), 60)
    options = [correct]
    for cand in random.sample(pool, min(len(pool), 80)):
        label = _short_zh(cand.get("rare", ""))
        if label and label not in options:
            options.append(label)
        if len(options) >= 4:
            break
    random.shuffle(options)
    base.update({
        "prompt": word,
        "options": options,
        "answerIndex": options.index(correct),
        "example": entry.get("example", ""),
    })
    return base


class ConfigIn(BaseModel):
    llm_base: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    app_port: int | None = None


def _config_public():
    return {
        "llm_base": LLM_BASE,
        "llm_api_key": LLM_API_KEY,
        "llm_model": LLM_MODEL,
        "app_port": APP_PORT,
    }


def _candidate_headers(key: str):
    h = {"Content-Type": "application/json"}
    if key:
        h["Authorization"] = f"Bearer {key}"
    return h


async def _test_llm(base: str, key: str, model: str):
    base = (base or "").strip().rstrip("/")
    if not base:
        return {"ok": False, "detail": "API 地址不能为空"}
    headers = _candidate_headers(key)
    last = ""
    try:
        async with httpx.AsyncClient(timeout=6) as client:
            try:
                r = await client.get(_llm_url_for(base, "/health"))
                if r.status_code == 200:
                    detected = ""
                    try:
                        p = await client.get(_llm_url_for(base, "/props"))
                        props = p.json()
                        detected = props.get("model_alias") or props.get("model_path", "").split("\\")[-1].split("/")[-1]
                    except Exception:
                        pass
                    return {"ok": True, "model": (model or detected or "本地模型").replace("陆老师", "刘老师"), "detail": "连接成功"}
            except Exception as exc:
                last = str(exc)
            try:
                r = await client.get(_llm_url_for(base, "/v1/models"), headers=headers)
                if r.status_code == 200:
                    data = r.json()
                    detected = ((data.get("data") or [{}])[0].get("id", "")) if isinstance(data, dict) else ""
                    return {"ok": True, "model": (model or detected or "OpenAI-compatible").replace("陆老师", "刘老师"), "detail": "连接成功"}
                last = f"HTTP {r.status_code}: {(await r.aread()).decode('utf-8', 'ignore')[:200]}"
            except Exception as exc:
                last = str(exc)
    except Exception as exc:
        last = str(exc)
    return {"ok": False, "detail": f"连接失败：{last}"}


@app.get("/api/config")
async def api_get_config():
    return _config_public()


@app.post("/api/config")
async def api_set_config(body: ConfigIn):
    global LLM_BASE, LLM_API_KEY, LLM_MODEL, CONFIG
    changes = body.model_dump(exclude_unset=True)
    if "llm_base" in changes and not str(changes["llm_base"] or "").strip():
        return JSONResponse({"ok": False, "error": "API 地址不能为空"}, status_code=400)
    if "app_port" in changes and changes["app_port"] is not None:
        try:
            port = int(changes["app_port"])
        except (TypeError, ValueError):
            return JSONResponse({"ok": False, "error": "内部服务端口必须是整数"}, status_code=400)
        if not (1024 <= port <= 65535):
            return JSONResponse({"ok": False, "error": "内部服务端口必须在 1024–65535 之间"}, status_code=400)
        CONFIG["app_port"] = port
    for key in ("llm_base", "llm_api_key", "llm_model"):
        if key in changes:
            value = changes[key]
            if value is None:
                continue
            CONFIG[key] = str(value).strip()
    CONFIG_FILE.write_text(json.dumps(CONFIG, ensure_ascii=False, indent=2), "utf-8")
    LLM_BASE = os.environ.get("LLM_BASE", CONFIG.get("llm_base", "http://127.0.0.1:8080"))
    LLM_API_KEY = os.environ.get("LLM_API_KEY", CONFIG.get("llm_api_key", ""))
    LLM_MODEL = os.environ.get("LLM_MODEL", CONFIG.get("llm_model", ""))
    restart_required = bool(
        "app_port" in changes
        and changes.get("app_port") is not None
        and int(changes["app_port"]) != APP_PORT
    )
    return {
        "ok": True,
        "config": _config_public(),
        "restart_required": restart_required,
        "saved_port": CONFIG.get("app_port", APP_PORT),
    }


@app.post("/api/config/test")
async def api_test_config(body: ConfigIn):
    base = body.llm_base if body.llm_base is not None else LLM_BASE
    key = body.llm_api_key if body.llm_api_key is not None else LLM_API_KEY
    model = body.llm_model if body.llm_model is not None else LLM_MODEL
    result = await _test_llm(str(base or ""), str(key or ""), str(model or ""))
    return result


@app.get("/api/ping")
async def api_ping():
    """轻量健康检查：只确认内部服务已经起来，不等待模型，避免模型慢时误判启动失败。"""
    return {"ok": True, "teacher": "刘老师", "kb": len(CHUNKS), "port": APP_PORT}


@app.get("/api/health")
async def api_health():
    info = {"llm": False, "model": LLM_MODEL or "", "ctx": 0, "kb": len(CHUNKS), "api": LLM_BASE, "teacher": "刘老师"}
    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            r = await client.get(llm_url("/health"))
            info["llm"] = r.status_code == 200
            if info["llm"]:
                try:
                    p = await client.get(llm_url("/props"))
                    props = p.json()
                    info["model"] = props.get("model_alias") or props.get("model_path", "").split("\\")[-1].split("/")[-1]
                    info["ftype"] = props.get("model_ftype", "")
                    info["vision"] = (props.get("modalities") or {}).get("vision", False)
                    info["ctx"] = (props.get("default_generation_settings") or {}).get("n_ctx", 0)
                except Exception:
                    pass
            if not info["llm"]:
                # OpenAI-compatible 服务通常没有 /health，用 /v1/models 判断
                try:
                    m = await client.get(llm_url("/v1/models"), headers=llm_headers())
                    if m.status_code == 200:
                        info["llm"] = True
                        data = m.json()
                        model_id = (data.get("data") or [{}])[0].get("id", "")
                        info["model"] = LLM_MODEL or model_id or "OpenAI-compatible"
                except Exception:
                    pass
    except Exception:
        pass
    # 旧模型别名仍可能叫“陆老师”；界面统一显示新称呼，不动实际 API 别名。
    if info.get("model"):
        info["model"] = str(info["model"]).replace("陆老师", "刘老师")
    return info


def _progress_path():
    return DATA_DIR / "progress.json"


def load_progress():
    p = _progress_path()
    if p.exists():
        try:
            return json.loads(p.read_text("utf-8"))
        except Exception:
            pass
    return {"days": {}, "records": [], "wrong": []}


def save_progress(data):
    _progress_path().write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")


class ProgressIn(BaseModel):
    kind: str
    payload: dict = {}


@app.post("/api/progress")
async def api_progress(body: ProgressIn):
    data = load_progress()
    today = date.today().isoformat()
    day = data["days"].setdefault(today, {"quiz": 0, "correct": 0, "essay": 0, "minutes": 0})
    p = body.payload
    if body.kind == "quiz":
        day["quiz"] += int(p.get("total", 0))
        day["correct"] += int(p.get("correct", 0))
    elif body.kind == "essay":
        day["essay"] += 1
    elif body.kind == "minutes":
        day["minutes"] += int(p.get("minutes", 0))
    elif body.kind == "wrong":
        data["wrong"].append({"q": p.get("q", ""), "a": p.get("a", ""), "date": today})
        data["wrong"] = data["wrong"][-120:]
    data["records"].append({"kind": body.kind, "payload": p, "at": datetime.now().isoformat(timespec="seconds")})
    data["records"] = data["records"][-300:]
    save_progress(data)
    return {"ok": True, "today": day}


@app.get("/api/progress")
async def api_get_progress():
    data = load_progress()
    days = sorted(data["days"].items())[-30:]
    streak = 0
    d = date.today()
    while True:
        key = d.isoformat()
        if key in data["days"] and (data["days"][key]["quiz"] + data["days"][key]["essay"] + data["days"][key]["minutes"]) > 0:
            streak += 1
            d = date.fromordinal(d.toordinal() - 1)
        else:
            break
    return {"today": data["days"].get(date.today().isoformat(), {}),
            "days": days, "streak": streak, "wrong": data["wrong"][-30:]}


@app.get("/")
async def index():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/favicon.ico")
async def fav():
    p = WEB_DIR / "favicon.ico"
    return FileResponse(p) if p.exists() else JSONResponse({}, status_code=404)


# ---------------------------------------------------------------- 启动模型
def wait_health(seconds=120):
    import urllib.request
    t0 = time.time()
    while time.time() - t0 < seconds:
        try:
            with urllib.request.urlopen(llm_url("/health"), timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(1.5)
    return False


def launch_llm():
    import urllib.request
    try:
        with urllib.request.urlopen(llm_url("/health"), timeout=2) as r:
            if r.status == 200:
                print("[LLM] 已有服务在运行，直接复用")
                return None
    except Exception:
        pass
    cfg = CONFIG.get("llm", {})
    exe = cfg.get("exe")
    model = cfg.get("model")
    mmproj = cfg.get("mmproj")
    lora = cfg.get("lora")
    if not exe or not model or not Path(exe).exists() or not Path(model).exists():
        print("[LLM] config.json 里的模型路径不存在，跳过自动启动")
        return None
    args = [exe, "-m", model]
    if mmproj and Path(mmproj).exists():
        args += ["--mmproj", mmproj, "--no-mmproj-offload"]
    if lora and Path(lora).exists():
        args += ["--lora", lora]
        print("[LLM] 加载深度微调 LoRA：", lora)
    args += (cfg.get("args") or [])
    print("[LLM] 启动（GPU）：", " ".join(args))
    log = open(LOG_DIR / "llm.log", "ab")
    p = subprocess.Popen(args, stdout=log, stderr=log,
                         creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
    (DATA_DIR / "llm.pid").write_text(str(p.pid))
    print("[LLM] 等待模型加载（最多 75 秒）…")
    if wait_health(75):
        print("[LLM] 就绪")
        return p

    # 显存不足时自动退回 CPU，保证一定能用
    if CONFIG.get("fallback_cpu", True):
        print("[LLM] GPU 启动失败（多半是显存被别的程序占了），改用 CPU 模式…")
        try:
            p.kill()
        except Exception:
            pass
        cpu_args = [exe, "-m", model, "-c", "8192", "-ngl", "0", "-t", "12",
                    "--host", "127.0.0.1", "--port", "8080", "--jinja",
                    "--alias", "Qwen3.5-4B-CPU"]
        if lora and Path(lora).exists():
            cpu_args += ["--lora", lora]
        p2 = subprocess.Popen(cpu_args, stdout=log, stderr=log,
                              creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
        (DATA_DIR / "llm.pid").write_text(str(p2.pid))
        if wait_health(90):
            print("[LLM] CPU 模式就绪（会慢一些，建议关掉占显存的程序后用 GPU）")
            return p2
    print("[LLM] 启动超时，看 logs/llm.log")
    return None


@app.on_event("shutdown")
async def _shutdown():
    if CONFIG.get("kill_llm_on_exit", True):
        pid_file = DATA_DIR / "llm.pid"
        if pid_file.exists():
            try:
                pid = int(pid_file.read_text())
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                               capture_output=True, shell=False)
                pid_file.unlink(missing_ok=True)
                print("[LLM] 已停止")
            except Exception:
                pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--launch-llm", action="store_true")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--port", type=int, default=APP_PORT)
    args = ap.parse_args()
    if args.launch_llm:
        launch_llm()
    should_open = (not args.no_browser) and (getattr(sys, "frozen", False) or "--open-browser" in sys.argv)
    if should_open:
        import threading
        import webbrowser
        threading.Timer(1.8, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}")).start()
    print(f"\n  AI 英语私教 → http://127.0.0.1:{args.port}\n")
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")

