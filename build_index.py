# -*- coding: utf-8 -*-
"""
把工作区里的英语资料（PDF / DOCX / PPTX / TXT / MD）切成知识块，建立本地检索索引。
用法：  .venv\\Scripts\\python.exe build_index.py
"""
import io
import json
import os
import pickle
import re
import sys
import time
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
KB_ROOT = Path(os.environ.get("KB_ROOT", r"D:\AI工程文件\学习"))
KB_DIR = BASE / "kb"
CHUNK_SIZE = 760
OVERLAP = 120
SUPPORTED = {".pdf", ".docx", ".pptx", ".txt", ".md", ".zip"}
SKIP_DIRS = {"AI英语私教", ".venv", "__pycache__", ".git"}

try:
    import jieba
    jieba.setLogLevel(20)
except Exception as exc:  # pragma: no cover
    print("[FATAL] 缺少 jieba:", exc)
    sys.exit(1)


def clean_text(text: str) -> str:
    text = text.replace("\u3000", " ").replace("\xa0", " ")
    text = re.sub(r"#\[\[[^\]]+\]\]", "", text)
    text = re.sub(r"(?:Zenith\s*){2,}", "", text, flags=re.I)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pdf_stream(data: bytes):
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    pages = []
    doc = fitz.open(stream=data, filetype="pdf")
    for i, page in enumerate(doc):
        try:
            txt = page.get_text("text")
        except Exception:
            txt = ""
        pages.append((i + 1, clean_text(txt)))
    doc.close()
    return pages


def extract_pdf(path: Path):
    return extract_pdf_stream(path.read_bytes())


def _docx_pages(d):
    out = []
    for p in d.paragraphs:
        if p.text.strip():
            out.append(p.text)
    for table in d.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                out.append(" | ".join(cells))
    return [(1, clean_text("\n".join(out)))]


def extract_docx_stream(data: bytes):
    import docx
    return _docx_pages(docx.Document(io.BytesIO(data)))


def extract_docx(path: Path):
    import docx
    return _docx_pages(docx.Document(str(path)))


def extract_pptx_stream(data: bytes):
    from pptx import Presentation
    prs = Presentation(io.BytesIO(data))
    pages = []
    for i, slide in enumerate(prs.slides):
        parts = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                parts.append(shape.text)
        pages.append((i + 1, clean_text("\n".join(parts))))
    return pages


def extract_pptx(path: Path):
    from pptx import Presentation
    prs = Presentation(str(path))
    pages = []
    for i, slide in enumerate(prs.slides):
        parts = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                parts.append(shape.text)
        pages.append((i + 1, clean_text("\n".join(parts))))
    return pages


def zip_category(name: str) -> str:
    if "语法" in name:
        return "语法"
    if "翻译" in name or "四字格" in name:
        return "翻译"
    if any(k in name for k in ("词汇", "词组", "短语", "单词", "熟词", "混淆词", "3500", "1305", "688")):
        return "词汇"
    if "阅读" in name:
        return "综合"
    return "综合"


def extract_zip(path: Path):
    """把 zip 里的 PDF/DOCX/PPTX 逐份抽出来，source 记成 zip名/内部文件名。"""
    out = []
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            name = info.filename
            if info.is_dir() or name.startswith("__MACOSX") or "/." in name:
                continue
            suffix = Path(name).suffix.lower()
            if suffix not in {".pdf", ".docx", ".pptx", ".txt", ".md"}:
                continue
            try:
                data = z.read(info)
                if suffix == ".pdf":
                    pages = extract_pdf_stream(data)
                elif suffix == ".docx":
                    pages = extract_docx_stream(data)
                elif suffix == ".pptx":
                    pages = extract_pptx_stream(data)
                else:
                    pages = [(1, clean_text(data.decode("utf-8", errors="ignore")))]
                out.append((f"{path.name}/{name}", pages))
            except Exception as exc:
                print(f"  ! 跳过 {path.name}/{name}: {exc}")
    return out


def split_chunks(text: str, size=CHUNK_SIZE, overlap=OVERLAP):
    text = text.strip()
    if not text:
        return []
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n(?=[一二三四五六七八九十]+、)", text) if p.strip()]
    chunks, buf = [], ""
    for p in paras:
        if len(buf) + len(p) + 1 <= size:
            buf = (buf + "\n" + p).strip()
            continue
        if buf:
            chunks.append(buf)
        while len(p) > size * 1.6:
            chunks.append(p[:size])
            p = p[size - overlap:]
            if len(p) < overlap:
                break
        buf = p
    if buf:
        chunks.append(buf)
    # 给每个块补一点上文，避免“答案在上一段”
    merged = []
    prev_tail = ""
    for c in chunks:
        merged.append((prev_tail + "\n" + c).strip() if prev_tail else c)
        prev_tail = c[-overlap:]
    return [m for m in merged if len(m) > 30]


HEAD_RE = re.compile(r"^([一二三四五六七八九十]+[、.．]|\d+[、.．]|第[一二三四五六七八九十]+[章节讲部分]|Part\s+[IVX\d]+|Unit\s+\d+)", re.I)


def guess_heading(chunk: str) -> str:
    for line in chunk.splitlines()[:4]:
        line = line.strip()
        if 2 <= len(line) <= 40 and HEAD_RE.match(line):
            return line
    return ""


def english_words(text: str):
    return re.findall(r"[A-Za-z][A-Za-z\-']+", text.lower())


def tokenize(text: str):
    """中文用 jieba 搜索模式，英文按词，数字保留。"""
    toks = [t for t in jieba.cut_for_search(text) if t.strip()]
    toks += english_words(text)
    return toks


def main():
    KB_DIR.mkdir(exist_ok=True)
    files = []
    for p in KB_ROOT.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in SUPPORTED:
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        files.append(p)
    files.sort()

    chunks, scanned = [], []
    t0 = time.time()
    for idx, path in enumerate(files, 1):
        rel = str(path.relative_to(KB_ROOT))
        parts = path.relative_to(KB_ROOT).parts
        is_zip = path.suffix.lower() == ".zip"
        cat = zip_category(path.name) if is_zip else (parts[1] if len(parts) > 2 else "综合")
        try:
            suffix = path.suffix.lower()
            if is_zip:
                docs = extract_zip(path)
            elif suffix == ".pdf":
                docs = [(rel, extract_pdf(path))]
            elif suffix == ".docx":
                docs = [(rel, extract_docx(path))]
            elif suffix == ".pptx":
                docs = [(rel, extract_pptx(path))]
            else:
                docs = [(rel, [(1, clean_text(path.read_text("utf-8", errors="ignore")))])]
        except Exception as exc:
            print(f"  ! 跳过 {rel}: {exc}")
            continue

        added = total_chars = doc_count = 0
        for doc_name, pages in docs:
            doc_suffix = Path(doc_name).suffix.lower()
            chars = sum(len(t) for _, t in pages)
            total_chars += chars
            doc_count += 1
            if doc_suffix == ".pdf" and chars < len(pages) * 40:
                scanned.append({"source": doc_name, "pages": len(pages)})
                print(f"  · 扫描版(无文字层) {doc_name} pages={len(pages)}")
                continue
            before = len(chunks)
            for pageno, text in pages:
                for chunk in split_chunks(text):
                    chunks.append({
                        "id": len(chunks),
                        "source": doc_name,
                        "cat": cat,
                        "page": pageno,
                        "heading": guess_heading(chunk),
                        "text": chunk,
                    })
            added += len(chunks) - before

        print(f"[{idx}/{len(files)}] {rel}  docs={doc_count}  chars={total_chars}  +{added}块")

    for i, c in enumerate(chunks):
        c["id"] = i

    print(f"\n共 {len(chunks)} 块，来源 {len(files)} 个文件，耗时 {time.time()-t0:.1f}s")

    # 写入 chunks
    with open(KB_DIR / "chunks.jsonl", "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    # 词表与 BM25
    from rank_bm25 import BM25Okapi
    corpus_tokens = [tokenize(c["text"] + " " + c["heading"] + " " + c["source"]) for c in chunks]
    bm25 = BM25Okapi(corpus_tokens, k1=1.4, b=0.72)
    with open(KB_DIR / "bm25.pkl", "wb") as f:
        pickle.dump({"bm25": bm25, "tokens": corpus_tokens}, f)

    # 主题统计
    stats = {}
    for c in chunks:
        stats[c["cat"]] = stats.get(c["cat"], 0) + 1
    meta = {
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "kb_root": str(KB_ROOT),
        "files": len(files),
        "chunks": len(chunks),
        "chars": sum(len(c["text"]) for c in chunks),
        "by_cat": stats,
        "scanned": scanned,
        "sources": sorted({c["source"] for c in chunks}),
    }
    with open(KB_DIR / "meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print("索引已写入", KB_DIR)
    for k, v in stats.items():
        print(f"  {k}: {v} 块")
    if scanned:
        print(f"  扫描版PDF {len(scanned)} 个（无文字层，应用内可用视觉模型看页图）")


if __name__ == "__main__":
    main()
