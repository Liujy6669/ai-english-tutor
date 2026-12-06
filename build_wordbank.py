# -*- coding: utf-8 -*-
"""
从「上海高考英语词汇手册」和「2100词组」两个 zip 里生成抽词用的 kb/words.json。
用法：  .venv\\Scripts\\python.exe build_wordbank.py
"""
import io
import json
import re
import time
import zipfile
from pathlib import Path

import docx

BASE = Path(__file__).resolve().parent
KB_ROOT = Path(r"D:\AI工程文件\学习\英语知识梳理")
KB_DIR = BASE / "kb"
KB_DIR.mkdir(exist_ok=True)

VOCAB_ZIP = KB_ROOT / "【EduVault 万象资源库】上海高考英语词汇手册.zip"
PHRASE_ZIP = KB_ROOT / "【EduVault 万象资源库】上海高考英语2100词组必背清单.zip"

WORD_RE = re.compile(r"^[A-Za-z][A-Za-z' .\-/]*$")
HEADER_WORDS = {"词形", "编号", "word", "words"}


def clean(s: str) -> str:
    s = (s or "").replace("\u3000", " ").replace("\xa0", " ").strip()
    s = re.sub(r"\s+", " ", s)
    return s.strip(" ；;，,、")


REGION_TAG = re.compile(
    r"[<〈【\[]\s*(?:主美|英式|美式|英|美|贬|褒|口|俚|书|正式|非正式|旧|罕|方|澳|加|新|南非|苏格兰|爱尔兰)\s*[>〉】\]]"
)


def clean_zh(s: str) -> str:
    """去掉词义里的地域/语体标签，例如 <英>飞机 → 飞机。"""
    s = REGION_TAG.sub("", clean(s))
    s = re.sub(r"\s+", " ", s)
    return s.strip(" ；;，,、")


def add_senses(entry: dict, zh: str):
    for part in re.split(r"[；;]", zh):
        p = clean_zh(part)
        if not p:
            continue
        if p not in entry["senses"]:
            entry["senses"].append(p)


def add_pos(entry: dict, pos: str):
    pos = clean(pos)
    pos = re.sub(r"\.{2,}", ".", pos)
    if pos and pos not in entry["pos"]:
        entry["pos"].append(pos)


def parse_words() -> list:
    entries = {}
    with zipfile.ZipFile(VOCAB_ZIP) as z:
        names = sorted(n for n in z.namelist() if n.lower().endswith(".docx"))
        for name in names:
            d = docx.Document(io.BytesIO(z.read(name)))
            for table in d.tables:
                for row in table.rows:
                    cells = [clean(c.text) for c in row.cells]
                    if len(cells) < 4:
                        continue
                    if len(cells) >= 5 and cells[2].lower() == cells[1].lower():
                        word, pos, zh = cells[1], cells[3], cells[4]
                    else:
                        word, pos, zh = cells[1], cells[2], cells[3]
                    if not word or word.lower() in HEADER_WORDS:
                        continue
                    if not WORD_RE.fullmatch(word) or len(word) > 60 or not zh:
                        continue
                    key = word.lower()
                    e = entries.get(key)
                    if e is None:
                        e = entries[key] = {
                            "en": word,
                            "pos": [],
                            "senses": [],
                            "source": f"{VOCAB_ZIP.name}/{name}",
                        }
                    add_pos(e, pos)
                    add_senses(e, zh)

    out = []
    for e in entries.values():
        if not e["senses"]:
            continue
        out.append({
            "en": e["en"],
            "pos": " / ".join(e["pos"])[:40],
            "zh": "；".join(e["senses"]),
            "source": e["source"],
        })
    out.sort(key=lambda x: x["en"].lower())
    return out


def clean_phrase_en(s: str) -> str:
    s = clean(s).replace("／", "/")
    s = re.sub(r"\.{2,}\s*", "... ", s)
    s = re.sub(r"\s*/\s*", "/", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip(" ,;，；")


def clean_phrase_zh(s: str) -> str:
    s = clean(s).replace("／", "/")
    s = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", s)
    s = re.sub(r"\s*/\s*", "/", s)
    s = re.sub(r"\s*…\s*", "…", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip(" ,;，；")


def parse_phrases() -> list:
    entries = {}
    with zipfile.ZipFile(PHRASE_ZIP) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".docx")]
        for name in names:
            d = docx.Document(io.BytesIO(z.read(name)))
            for table in d.tables:
                for row in table.rows:
                    cells = [clean(c.text) for c in row.cells]
                    if len(cells) < 3:
                        continue
                    en, zh = cells[0], cells[1]
                    # 2100 词组表是 3 列：编号 | 英文 | 中文
                    if not re.search(r"[A-Za-z]", en) or not re.search(r"[\u4e00-\u9fff]", zh):
                        en, zh = cells[1], cells[2] if len(cells) >= 3 else (cells[0], cells[1])
                    if not re.search(r"[A-Za-z]", en) or not re.search(r"[\u4e00-\u9fff]", zh):
                        continue
                    en, zh = clean_phrase_en(en), clean_phrase_zh(zh)
                    if len(en) > 90 or len(zh) > 120:
                        continue
                    key = en.lower()
                    if key in entries:
                        continue
                    entries[key] = {
                        "en": en,
                        "zh": zh,
                        "source": f"{PHRASE_ZIP.name}/{name}",
                    }
    out = sorted(entries.values(), key=lambda x: x["en"].lower())
    return out


def main():
    t0 = time.time()
    words = parse_words()
    phrases = parse_phrases()
    payload = {
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "word_count": len(words),
        "phrase_count": len(phrases),
        "words": words,
        "phrases": phrases,
    }
    path = KB_DIR / "words.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"词条 {len(words)} · 词组 {len(phrases)} · {path} · {path.stat().st_size/1024/1024:.2f} MB · {time.time()-t0:.1f}s")
    for w in words[:5]:
        print(" ", w["en"], "|", w["pos"], "|", w["zh"][:60])


if __name__ == "__main__":
    main()
