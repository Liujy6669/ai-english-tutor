# -*- coding: utf-8 -*-
"""
从「上海高考英语熟词偏义表.pdf」生成熟词僻义题库 kb/rare.json。
用法：  .venv\\Scripts\\python.exe build_rare.py
"""
import io
import json
import re
import time
import zipfile
from pathlib import Path

import pymupdf as fitz

BASE = Path(__file__).resolve().parent
KB_ROOT = Path(r"D:\AI工程文件\学习\英语知识梳理")
KB_DIR = BASE / "kb"
KB_DIR.mkdir(exist_ok=True)

RARE_ZIP = KB_ROOT / "【EduVault 万象资源库】上海高考英语熟词偏义表.zip"
WORD_RE = re.compile(r"^[A-Za-z][A-Za-z'./ -]*$")
WATERMARK = re.compile(r"#\[\[.*?\]\]#", re.S)
CJK_GAP = re.compile(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])")


def clean(s: str) -> str:
    s = WATERMARK.sub("", s or "")
    s = re.sub(r"Zenith+", "", s, flags=re.I)
    s = re.sub(r"#\[\[.*", "", s, flags=re.S)
    s = re.sub(r"\s+", " ", s).strip()
    s = CJK_GAP.sub("", s)
    s = re.sub(r"\s*……\s*", "……", s)
    s = re.sub(r"\s*；\s*", "；", s)
    s = re.sub(r"\s+([，。；：、！？）】》])", r"\1", s)
    s = re.sub(r"([（【《])\s+", r"\1", s)
    return s.strip(" ，,；;、")


def words_in_cell(page, rect):
    x0, y0, x1, y1 = rect
    return " ".join(
        w[4] for w in page.get_text("words")
        if w[0] >= x0 - 1 and w[2] <= x1 + 1 and w[1] >= y0 - 1 and w[3] <= y1 + 1
    )


def split_dictation(example: str, word: str):
    """从『英文例句（中文翻译）』里取一句只含目标词一次的英文句子。

    返回 (sentence, translation, surface)：surface 是句中实际出现的词形
    （例如 abandon 在例句里是 abandoned），默写时按这个词形挖空，
    判分时接受原词或该词形。
    """
    english = re.split(r"（", example, maxsplit=1)[0].strip()
    translation = ""
    m = re.search(r"（(.+?)）", example, re.S)
    if m:
        translation = clean(m.group(1))
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", english)

    def find_base(sent):
        pat = re.compile(r"(?<![A-Za-z])" + re.escape(word) + r"(?![A-Za-z])", re.I)
        ms = list(pat.finditer(sent))
        return ms[0].group(0) if len(ms) == 1 else ""

    for sent in sentences:
        sent = sent.strip()
        surface = find_base(sent)
        if surface:
            return sent, translation, surface
    surface = find_base(english)
    if surface:
        return english, translation, surface

    # 原词在例句里是变形（abandoned / applies / studying…）时，
    # 仍然用原句默写，按实际词形挖空；判分同时接受原词。
    variants = [w.strip() for w in word.split("/") if w.strip()]
    forms = []
    for v in variants:
        forms.extend([v, v + "s", v + "es", v + "ed", v + "d", v + "ing",
                      v + "er", v + "est", v + "ly"])
        if v.endswith("e"):
            forms.extend([v[:-1] + "ing", v[:-1] + "ed"])
        if v.endswith("y"):
            forms.extend([v[:-1] + "ies", v[:-1] + "ied"])
    forms = sorted({f for f in forms if f}, key=len, reverse=True)
    surface_re = re.compile(
        r"(?<![A-Za-z])(" + "|".join(re.escape(f) for f in forms) + r")(?![A-Za-z])",
        re.I,
    )
    for sent in sentences:
        sent = sent.strip()
        ms = list(surface_re.finditer(sent))
        if len(ms) == 1:
            return sent, translation, ms[0].group(1)
    ms = list(surface_re.finditer(english))
    if len(ms) == 1:
        return english, translation, ms[0].group(1)
    return "", translation, ""


def main():
    t0 = time.time()
    with zipfile.ZipFile(RARE_ZIP) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".pdf")]
        data = z.read(names[0])

    doc = fitz.open(stream=data, filetype="pdf")
    entries = []
    for page_index, page in enumerate(doc):
        try:
            tables = page.find_tables().tables
        except Exception:
            continue
        words = page.get_text("words")
        for table in tables:
            for row in table.rows:
                if len(row.cells) != 4 or any(c is None for c in row.cells):
                    continue
                cells = []
                for rect in row.cells:
                    cells.append(clean(words_in_cell(page, rect)))
                word, common, rare, example = cells
                if word.lower() in ("单词", "word"):
                    continue
                if not WORD_RE.fullmatch(word):
                    continue
                word = re.sub(r"\s+", "", word)
                if not word or not rare or not example:
                    continue
                sentence, translation, surface = split_dictation(example, word)
                entries.append({
                    "en": word,
                    "common": common,
                    "rare": rare,
                    "example": example,
                    "sentence": sentence,
                    "surface": surface,
                    "translation": translation,
                    "page": page_index + 1,
                    "source": f"{RARE_ZIP.name}/{names[0]}",
                })

    # 同一个词只留第一条；优先留有可默写例句的条目
    dedup = {}
    for e in entries:
        key = e["en"].lower()
        cur = dedup.get(key)
        if cur is None or (not cur["sentence"] and e["sentence"]):
            dedup[key] = e
    out = sorted(dedup.values(), key=lambda x: x["en"].lower())
    payload = {
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "count": len(out),
        "entries": out,
    }
    path = KB_DIR / "rare.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"熟词僻义 {len(out)} 条 · {path} · {path.stat().st_size/1024:.1f} KB · {time.time()-t0:.1f}s")
    with_sentence = sum(1 for e in out if e["sentence"])
    print(f"可默写例句 {with_sentence} 条 / 无例句 {len(out)-with_sentence} 条")
    for e in out[:5]:
        print(" ", e["en"], "|", e["common"], "|", e["rare"], "|", e["sentence"][:80])


if __name__ == "__main__":
    main()
