# -*- coding: utf-8 -*-
"""用本地 9B 教师模型生成“深度讲解”训练数据（7 层结构）。

输出 finetune/deep_sft.jsonl，每行：
{"id":..., "cat":..., "question":..., "answer":..., "messages":[...]}
支持断点续跑：已存在的 id 会跳过。
"""
import json, os, re, sys, time, urllib.request
from pathlib import Path

ROOT = Path(r"D:\AI工程文件\学习\AI英语私教")
KB = ROOT / "kb"
OUT = ROOT / "finetune" / "deep_sft.jsonl"
TEACHER = "http://127.0.0.1:8091/v1/chat/completions"

import pickle
import jieba


def tokenize(text):
    toks = [t for t in jieba.cut_for_search(text) if t.strip()]
    toks += re.findall(r"[A-Za-z][A-Za-z\-']+", text.lower())
    return toks


CHUNKS = [json.loads(l) for l in (KB / "chunks.jsonl").read_text("utf-8").splitlines() if l.strip()]
with open(KB / "bm25.pkl", "rb") as f:
    _d = pickle.load(f)
BM25 = _d["bm25"]


def search(q, k=3):
    scores = BM25.get_scores(tokenize(q))
    ranked = sorted(range(len(CHUNKS)), key=lambda i: scores[i], reverse=True)[:60]
    out, seen = [], set()
    for i in ranked:
        if scores[i] <= 0:
            break
        c = CHUNKS[i]
        if c["source"] in seen:
            continue
        seen.add(c["source"])
        out.append(c)
        if len(out) >= k:
            break
    return out


TOPICS = [
    # 语法 30
    ("语法", "虚拟语气里 if 省略后，为什么要把 were/should/had 提到主语前面？"),
    ("语法", "非谓语动词和定语从句的边界到底在哪？什么时候必须用非谓语？"),
    ("语法", "主语从句里 that 和 what 为什么总选错？判断的底层标准是什么？"),
    ("语法", "定语从句里 where 和 which 的边界怎么划？"),
    ("语法", "状语从句的省略为什么只能省主语和 be？"),
    ("语法", "英语倒装句的触发条件到底有哪些？怎么一眼识别？"),
    ("语法", "强调句和定语从句怎么一眼区分？"),
    ("语法", "情态动词表推测的确定性阶梯怎么记？must/may/might/can't 怎么排？"),
    ("语法", "主谓一致的“就近原则”什么时候失效？"),
    ("语法", "名词性从句的语序为什么不能倒装？"),
    ("语法", "不定式和动名词作宾语，怎么判断用哪个？"),
    ("语法", "现在分词和过去分词作状语，怎么选？"),
    ("语法", "with 复合结构为什么能替代从句？它和独立主格什么关系？"),
    ("语法", "比较级里 any other 和 other 的区别到底是什么？"),
    ("语法", "虚拟语气中 should 省略的触发词有哪些？怎么系统记？"),
    ("语法", "语法填空有提示词时，怎么判断填谓语还是非谓语？"),
    ("语法", "语法填空无提示词时，怎么判断填介词还是连词？"),
    ("语法", "冠词的泛指和特指在上海卷怎么设陷阱？"),
    ("语法", "代词 it / that / one / those 怎么区分？"),
    ("语法", "现在完成时和一般过去时的边界怎么划？"),
    ("语法", "被动语态什么时候不能用？"),
    ("语法", "形容词和副词的比较级修饰语有哪些？"),
    ("语法", "祈使句的反意疑问句为什么用 will you？"),
    ("语法", "独立主格和分词作状语怎么区分？"),
    ("语法", "语法填空中词性转换的判定顺序是什么？"),
    ("语法", "定语从句中 that 和 which 什么时候不能互换？"),
    ("语法", "让步状语从句的 as/though 倒装怎么构造？"),
    ("语法", "虚拟语气里混合时间条件句怎么判断？"),
    ("语法", "非谓语作定语时，doing 和 done 怎么选？"),
    ("语法", "语法填空怎么判断填的是连词还是关系代词？"),
    # 词汇 10
    ("词汇", "十一选十里，怎么用词性先排除一半选项？"),
    ("词汇", "形近词 adopt / adapt / adept 怎么记才不混？"),
    ("词汇", "核心动词 turn 的十几个义项怎么串成网络？"),
    ("词汇", "为什么背了 2100 词组还是用不出来？"),
    ("词汇", "词汇题里熟词僻义怎么预判？"),
    ("词汇", "名词可数与不可数的边界怎么判断？"),
    ("词汇", "前缀和后缀哪个更能决定词性？"),
    ("词汇", "同义词辨析应该靠什么维度？"),
    ("词汇", "十一选十的复现线索怎么找？"),
    ("词汇", "怎么用构词法猜超纲词？"),
    # 翻译 20
    ("翻译", "翻译里“越……越……”怎么处理？"),
    ("翻译", "四字格“举世闻名”怎么译才不中式？"),
    ("翻译", "无主句翻译怎么补主语？"),
    ("翻译", "翻译里“已经”一定要用 already 吗？"),
    ("翻译", "“据说”有哪几种译法，怎么选？"),
    ("翻译", "翻译中并列谓语怎么避免重复？"),
    ("翻译", "“不仅……而且……”的倒装怎么用？"),
    ("翻译", "中文长定语怎么拆成英文？"),
    ("翻译", "翻译里数字和单位的表达规则是什么？"),
    ("翻译", "“使……能够”有哪些升级表达？"),
    ("翻译", "翻译评分里“句型”和“词块”哪个优先？"),
    ("翻译", "怎么避免翻译里的“的的不休”？"),
    ("翻译", "“随着……”除了 with 还能怎么译？"),
    ("翻译", "翻译里被动和主动怎么选？"),
    ("翻译", "四字格“因地制宜”怎么意译？"),
    ("翻译", "“不得不”有哪些层次不同的译法？"),
    ("翻译", "翻译里时间状语放句首还是句末？"),
    ("翻译", "“A 是 B 的几倍”怎么译才准确？"),
    ("翻译", "中文的“了”在翻译里怎么处理？"),
    ("翻译", "翻译里遇到文化负载词怎么办？"),
    # 作文 20
    ("英语作文", "指导性写作开头怎么 3 句入题？"),
    ("英语作文", "作文里怎么把“我认为”写出层次？"),
    ("英语作文", "建议信的主体段怎么排布？"),
    ("英语作文", "作文如何避免“高级词堆砌”？"),
    ("英语作文", "图表作文怎么描述趋势？"),
    ("英语作文", "作文结尾怎么升华而不空喊？"),
    ("英语作文", "书信作文的称呼和落款规则是什么？"),
    ("英语作文", "怎么用让步段提升内容分？"),
    ("英语作文", "作文里例子怎么写得具体？"),
    ("英语作文", "申请信怎么突出匹配度？"),
    ("英语作文", "作文中衔接词怎么用才不机械？"),
    ("英语作文", "怎么把简单句改成有节奏的复合句？"),
    ("英语作文", "作文 25 分里结构分怎么拿满？"),
    ("英语作文", "作文如何同时回应题目里的两个要点？"),
    ("英语作文", "作文修改时先改内容还是先改语言？"),
    ("英语作文", "作文开头如何避免模板腔？"),
    ("英语作文", "议论文主体段怎么用 PEEL 结构？"),
    ("英语作文", "作文里怎么写得“具体”而不是“空泛”？"),
    ("英语作文", "作文中数据怎么引用才自然？"),
    ("英语作文", "作文 20 分和 23 分的差距在哪里？"),
    # 概要 5
    ("概要", "概要写作怎么找主旨句？"),
    ("概要", "实验研究报告类概要怎么压缩方法部分？"),
    ("概要", "概要里怎么处理数据和例子？"),
    ("概要", "概要写作的字数怎么控制？"),
    ("概要", "概要怎么避免抄原文？"),
    # 听说 5
    ("听说", "听说测试里朗读怎么处理连读？"),
    ("听说", "快速应答怎么抓疑问词？"),
    ("听说", "情景提问怎么避免语法错误？"),
    ("听说", "听说复述怎么记笔记？"),
    ("听说", "听说测试常见扣分点有哪些？"),
]

GEN_SYSTEM = """你是「陆老师」，上海重点高中高三英语教研组长，教龄 20 年，带过 11 届高三。
你的任务：把一个高三考点讲透，供另一个模型学习“怎么把课讲深”。

硬性要求：
1. 只讲共时的语法/用法逻辑，绝对不要编造词源、古英语史、心理学实验或统计数据；不要出现“古英语、词源、历史演变、语言学研究表明”这类内容。
2. 第 2 层“为什么”不许写“语法规定”“固定用法”这种循环解释，必须用**最小对比**：如果不用这个形式，改写成另一种形式，句子会变成什么意思、为什么不合语法/不合逻辑。要让学生看到这个形式的不可替代性。
3. 中文讲解；英文例句用 **加粗**；例句必须语法正确、语境自然。
4. 严格按 7 层写，每层用「1. 本质」这样的编号开头：
   1. 本质：一句话说清是什么，并划清与最易混概念的边界。
   2. 为什么：用最小对比（A 写法 vs B 写法）讲清机制，再点出中国学生为什么会错（母语迁移/过度概括/只记形式）。
   3. 结构：用表格或判定流程，把“看到什么→想什么→写什么”固定成步骤。
   4. 正反例：2 个正确例句 + 2 个典型错句，错句标出错因。
   5. 边界：什么时候不适用，有哪些“看起来像但不是”的情况。
   6. 高考变式：同一考点在上海卷的 3 种设问，每种给一道完整题干（语法填空/十一选十/翻译各一）。
   7. 跨点拓展：连接 2 个相邻考点，说清它们共享的底层判断，而不是硬扯。
5. 总长度 700~1000 字，信息密度要高，不要写“很重要”“要重视”这类空话。
6. 不要出现“资料1”“第X页”这类引用标记，也不要点名具体文件。
7. 只输出 JSON：{"question":"学生问题","answer":"完整讲解"}，answer 里的换行写成 \\n。"""

TRAIN_SYSTEM = ("你是「陆老师」，上海高三英语教师。讲知识点要讲透：先给一句话本质，再讲背后的为什么，"
                "用表格或流程给结构，配正反例，划清边界，最后落到上海高考的变式和相邻考点。"
                "中文讲解，英文例句加粗，不写空话。")


def call_teacher(messages, max_tokens=1800, temperature=0.65):
    body = json.dumps({
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "top_p": 0.9,
        "response_format": {"type": "json_object"},
        "chat_template_kwargs": {"enable_thinking": False},
    }, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(TEACHER, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=360) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def parse_json(txt):
    t = txt.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j <= i:
        raise ValueError("no json")
    return json.loads(t[i:j + 1])


def valid(q, a):
    if not (8 <= len(q) <= 80):
        return "question length"
    if not (600 <= len(a) <= 2000):
        return "answer length %d" % len(a)
    layers = ["本质", "为什么", "结构", "反例", "边界", "变式", "拓展"]
    if sum(1 for x in layers if x in a) < 5:
        return "layers"
    if len(re.findall(r"[A-Za-z][^\n。]{8,}[.!?]", a)) < 3:
        return "examples"
    if re.search(r"资料\s*\d|第\s*\d+\s*页", a):
        return "citation"
    if re.search(r"古英语|词源|历史演变|语言学研究表明|心理学家|研究表明", a):
        return "pseudo-fact"
    return ""


def main():
    done = set()
    if OUT.exists():
        for line in OUT.read_text("utf-8").splitlines():
            try:
                done.add(json.loads(line)["id"])
            except Exception:
                pass
    print(f"[start] done={len(done)} total={len(TOPICS)}", flush=True)
    ok = fail = 0
    with OUT.open("a", encoding="utf-8") as f:
        for idx, (cat, q) in enumerate(TOPICS):
            tid = f"deep_{idx:03d}"
            if tid in done:
                continue
            ctx = search(q, 3)
            ctx_txt = "\n\n".join(
                f"《{c['source']}》第{c['page']}页 {c.get('heading','')}\n{c['text'][:900]}" for c in ctx
            ) or "（无检索结果）"
            user = f"【备课底稿】\n{ctx_txt}\n\n【要讲透的点】{q}"
            t0 = time.time()
            try:
                raw = call_teacher([
                    {"role": "system", "content": GEN_SYSTEM},
                    {"role": "user", "content": user},
                ])
                obj = parse_json(raw)
                qq = str(obj.get("question", q)).strip() or q
                aa = str(obj.get("answer", "")).strip()
                why = valid(qq, aa)
                if why:
                    raise ValueError(why)
                rec = {
                    "id": tid, "cat": cat, "question": qq, "answer": aa,
                    "source": ctx[0]["source"] if ctx else "",
                    "messages": [
                        {"role": "system", "content": TRAIN_SYSTEM},
                        {"role": "user", "content": qq},
                        {"role": "assistant", "content": aa},
                    ],
                }
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                ok += 1
                print(f"[{idx+1}/{len(TOPICS)}] OK {cat} {len(aa)}字 {time.time()-t0:.0f}s :: {qq}", flush=True)
            except Exception as e:
                fail += 1
                print(f"[{idx+1}/{len(TOPICS)}] FAIL {cat} {e} {time.time()-t0:.0f}s :: {q}", flush=True)
    print(f"[done] ok={ok} fail={fail} file={OUT}", flush=True)


if __name__ == "__main__":
    main()
