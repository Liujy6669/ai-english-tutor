# -*- coding: utf-8 -*-
"""
生成「翻译训练」题库 kb/translation.json。
题目按上海高考翻译风格编写；参考译文用于本地抽题和模型批改校准。
用法：.venv\\Scripts\\python.exe build_translation.py
"""
import json
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
KB_DIR = BASE / "kb"
KB_DIR.mkdir(exist_ok=True)

ITEMS = [
    {
        "zh": "面对网店的挑战，这家百年老店多措并举，最终转危为机，再创辉煌。",
        "reference": "Faced with the challenge of online shops, this century-old shop took various measures and finally turned the crisis into an opportunity, recreating its former glory.",
        "points": ["Faced with... 作状语", "take various measures", "turn the crisis into an opportunity", "recreate its former glory"],
        "hint": "先确定主干：这家老店多措并举、转危为机；前半句用 faced with 作状语。",
        "topic": "四字格 · 商业", "difficulty": "中等",
    },
    {
        "zh": "在太空遨游一周后，载人飞船安全着陆；那一刻，原本寂静无声的发射中心一片欢腾。",
        "reference": "After traveling in space for a week, the manned spaceship landed safely. At that moment, the quiet launch center burst into cheers.",
        "points": ["After traveling... 时间状语", "manned spaceship", "land safely", "burst into cheers"],
        "hint": "“一片欢腾”不要直译，用 burst into cheers / was filled with cheers。",
        "topic": "航天 · 场面", "difficulty": "中等",
    },
    {
        "zh": "为了能让妈妈好好休息，小王把水槽和碗橱擦得干干净净，一尘不染。",
        "reference": "In order for his mother to have a good rest, Xiao Wang cleaned the sink and the cupboard thoroughly, leaving them spotless.",
        "points": ["in order for sb. to do", "clean... thoroughly", "leave... spotless", "sink and cupboard"],
        "hint": "“一尘不染”用 spotless；用 leaving them... 表示结果。",
        "topic": "生活 · 四字格", "difficulty": "基础",
    },
    {
        "zh": "每周三，这些大学生都会雷打不动地去孤儿院做志愿者，教孩子们剪纸和编织。",
        "reference": "Every Wednesday, these college students make it a rule to volunteer at an orphanage, teaching the children there paper-cutting and knitting.",
        "points": ["make it a rule to do", "volunteer at an orphanage", "teaching... 作伴随状语", "paper-cutting and knitting"],
        "hint": "“雷打不动”可意译为 make it a rule to do；后半句用现在分词作伴随。",
        "topic": "公益 · 习惯", "difficulty": "中等",
    },
    {
        "zh": "这首歌在今年艺术节上首发时引起轰动，但只是昙花一现。",
        "reference": "When first released at this year's art festival, the song caused a sensation, but it was just a flash in the pan.",
        "points": ["when first released 省略结构", "cause a sensation", "a flash in the pan", "but 连接转折"],
        "hint": "“昙花一现”可用 a flash in the pan；“首发”用 release。",
        "topic": "文化 · 成语", "difficulty": "中等",
    },
    {
        "zh": "与学生时代的他相比，那名士兵简直判若两人。",
        "reference": "Compared with what he was like as a student, the soldier was quite a different person.",
        "points": ["compared with...", "what he was like as a student", "quite a different person", "比较结构"],
        "hint": "“判若两人”不要直译，用 be quite a different person。",
        "topic": "人物 · 成语", "difficulty": "基础",
    },
    {
        "zh": "随着体力逐渐恢复正常，那位业余自行车手的夺冠之梦不再遥不可及。",
        "reference": "As his physical strength gradually returned to normal, the amateur cyclist's dream of winning the championship was no longer beyond reach.",
        "points": ["as 引导伴随变化", "return to normal", "dream of doing", "beyond reach"],
        "hint": "“遥不可及”用 beyond reach；“随着”用 as。",
        "topic": "体育 · 成语", "difficulty": "中等",
    },
    {
        "zh": "博物馆疏于管理，展品积灰，门厅冷清，急需改善。",
        "reference": "The museum is poorly managed; its exhibits are covered with dust, and its hall is deserted. It is in urgent need of improvement.",
        "points": ["be poorly managed", "be covered with dust", "deserted", "be in urgent need of"],
        "hint": "四个短句可合并为并列句；“急需”用 be in urgent need of。",
        "topic": "文化 · 场所", "difficulty": "中等",
    },
    {
        "zh": "当谈到办公室冲突时，专家建议多反思自己，多换位思考，并及时与同事沟通。",
        "reference": "When it comes to office conflicts, experts suggest that we reflect on ourselves more, put ourselves in others' shoes, and communicate with colleagues in time.",
        "points": ["when it comes to", "suggest that... (should) do", "put oneself in others' shoes", "communicate with... in time"],
        "hint": "“换位思考”用 put oneself in others' shoes；suggest 后从句用虚拟语气。",
        "topic": "职场 · 建议", "difficulty": "较难",
    },
    {
        "zh": "有人声称这种减肥药丸效果显著、立竿见影，且对身体无害，但事实远非如此。",
        "reference": "Some people claim that these weight-loss pills are effective and produce immediate results without doing harm to the body, but this is far from the truth.",
        "points": ["claim that...", "produce immediate results", "do harm to", "far from the truth"],
        "hint": "“立竿见影”用 produce immediate results；“远非如此”用 far from the truth。",
        "topic": "健康 · 观点", "difficulty": "较难",
    },
    {
        "zh": "学习新技能并不容易，但练习一段时间后，进步常常是立竿见影的。",
        "reference": "Learning new skills is not easy, but after practicing for a while, progress is often immediate.",
        "points": ["动名词作主语", "after practicing for a while", "progress is immediate", "but 转折"],
        "hint": "“立竿见影”在此处可译为 immediate，不必逐字翻。",
        "topic": "学习 · 成长", "difficulty": "基础",
    },
    {
        "zh": "这家公司重视创新，鼓励员工提出不同意见，因此能在激烈的市场竞争中立于不败之地。",
        "reference": "The company values innovation and encourages employees to voice different opinions, so it can remain invincible in the fierce market competition.",
        "points": ["value innovation", "encourage sb. to do", "voice different opinions", "remain invincible"],
        "hint": "“立于不败之地”用 remain invincible；“提出意见”用 voice opinions。",
        "topic": "商业 · 创新", "difficulty": "中等",
    },
    {
        "zh": "虽然天气恶劣，救援人员仍然不顾个人安危，第一时间赶到现场。",
        "reference": "Despite the terrible weather, the rescue workers rushed to the scene at once, regardless of their own safety.",
        "points": ["despite + 名词", "rush to the scene", "at once", "regardless of"],
        "hint": "“不顾”用 regardless of；“第一时间”用 at once / immediately。",
        "topic": "社会 · 救援", "difficulty": "基础",
    },
    {
        "zh": "只有充分利用课余时间，你才能在学业和兴趣之间找到平衡。",
        "reference": "Only by making full use of your spare time can you strike a balance between your studies and your interests.",
        "points": ["only by... 置于句首倒装", "make full use of", "strike a balance between", "spare time"],
        "hint": "only + 状语置于句首时，主句要部分倒装。",
        "topic": "学习 · 平衡", "difficulty": "较难",
    },
    {
        "zh": "这本书不仅开阔了我的视野，而且让我重新思考了人与自然的关系。",
        "reference": "This book not only broadened my horizons but also made me rethink the relationship between man and nature.",
        "points": ["not only... but also...", "broaden one's horizons", "make sb. do", "the relationship between... and..."],
        "hint": "not only 置于句首时注意倒装；这里也可用正常语序。",
        "topic": "阅读 · 自然", "difficulty": "中等",
    },
    {
        "zh": "随着科技的发展，人工智能正在改变我们的生活方式，也带来了新的挑战。",
        "reference": "With the development of technology, artificial intelligence is changing our way of life and bringing new challenges.",
        "points": ["with + 名词短语", "artificial intelligence", "way of life", "bring new challenges"],
        "hint": "“随着”用 with；“正在改变”用现在进行时。",
        "topic": "科技 · 生活", "difficulty": "基础",
    },
    {
        "zh": "老师建议我们每天坚持阅读，因为语言学习需要日积月累。",
        "reference": "The teacher advises us to keep reading every day, because language learning requires constant accumulation.",
        "points": ["advise sb. to do", "keep doing", "require", "constant accumulation"],
        "hint": "“日积月累”可译为 constant accumulation，不必逐字翻。",
        "topic": "学习 · 阅读", "difficulty": "基础",
    },
    {
        "zh": "尽管遇到许多困难，他从未放弃自己的梦想，最终取得了成功。",
        "reference": "Although he encountered many difficulties, he never gave up his dream and finally succeeded.",
        "points": ["although 让步状语从句", "encounter difficulties", "give up", "finally succeed"],
        "hint": "although 不能与 but 连用；主句用 never gave up。",
        "topic": "成长 · 坚持", "difficulty": "基础",
    },
    {
        "zh": "这座城市以其悠久的历史和独特的文化吸引了来自世界各地的游客。",
        "reference": "The city attracts tourists from all over the world with its long history and unique culture.",
        "points": ["attract... with...", "from all over the world", "long history", "unique culture"],
        "hint": "“以……吸引……”用 attract sb. with sth.。",
        "topic": "城市 · 文化", "difficulty": "基础",
    },
    {
        "zh": "我们应该养成节约用水的好习惯，为保护环境贡献自己的力量。",
        "reference": "We should form the good habit of saving water and make our own contribution to protecting the environment.",
        "points": ["form the habit of", "save water", "make a contribution to", "protect the environment"],
        "hint": "make a contribution to 后接名词或动名词。",
        "topic": "环保 · 责任", "difficulty": "基础",
    },
    {
        "zh": "他刚到家就下起了大雨。",
        "reference": "It began to rain heavily as soon as he got home.",
        "points": ["as soon as", "begin to do", "rain heavily", "过去时"],
        "hint": "“刚……就……”用 as soon as；注意主从句时态一致。",
        "topic": "日常 · 时间", "difficulty": "基础",
    },
    {
        "zh": "直到失去了健康，他才意识到它的重要性。",
        "reference": "He didn't realize the importance of health until he lost it.",
        "points": ["not... until...", "realize the importance of", "lose health", "代词 it 指代 health"],
        "hint": "“直到……才……”用 not... until...；不要写成 until... did...。",
        "topic": "健康 · 感悟", "difficulty": "基础",
    },
    {
        "zh": "无论遇到什么困难，你都应该保持乐观。",
        "reference": "No matter what difficulties you encounter, you should stay optimistic.",
        "points": ["no matter what 引导让步", "encounter difficulties", "stay optimistic", "情态动词 should"],
        "hint": "no matter what 后接名词；也可用 whatever difficulties。",
        "topic": "成长 · 心态", "difficulty": "基础",
    },
    {
        "zh": "正是这次经历让我明白了坚持的意义。",
        "reference": "It was this experience that made me understand the meaning of persistence.",
        "points": ["强调句 It was... that...", "make sb. do", "the meaning of", "persistence"],
        "hint": "“正是……”用强调句；make 后接动词原形。",
        "topic": "成长 · 经历", "difficulty": "中等",
    },
    {
        "zh": "如果当初听了他的建议，我们就不会犯这样的错误。",
        "reference": "If we had followed his advice, we would not have made such a mistake.",
        "points": ["if 虚拟条件句（过去）", "had followed", "would not have made", "such a mistake"],
        "hint": "与过去事实相反：if + had done，主句 would have done。",
        "topic": "学习 · 虚拟", "difficulty": "较难",
    },
    {
        "zh": "上海以其开放包容的城市精神闻名于世，吸引着越来越多的年轻人来这里追梦。",
        "reference": "Shanghai is known worldwide for its open and inclusive city spirit, attracting more and more young people to come here to pursue their dreams.",
        "points": ["be known for", "open and inclusive", "attracting... 作伴随", "pursue one's dreams"],
        "hint": "“闻名于世”用 be known worldwide；“吸引着”可用现在分词作伴随。",
        "topic": "城市 · 上海", "difficulty": "中等",
    },
    {
        "zh": "由于准备工作充分，这次活动取得了圆满成功。",
        "reference": "Thanks to thorough preparations, the activity was a complete success.",
        "points": ["thanks to", "thorough preparations", "a complete success", "因果关系"],
        "hint": "“由于”可用 thanks to / because of；success 在此可数。",
        "topic": "活动 · 因果", "difficulty": "基础",
    },
    {
        "zh": "我们应该学会尊重不同的文化，而不是用自己的标准去评判别人。",
        "reference": "We should learn to respect different cultures instead of judging others by our own standards.",
        "points": ["learn to do", "respect different cultures", "instead of", "judge... by..."],
        "hint": "“而不是”用 instead of；judge 后接 by 表示标准。",
        "topic": "文化 · 尊重", "difficulty": "中等",
    },
    {
        "zh": "网络使人们的生活更加便利，但也带来了个人信息安全的问题。",
        "reference": "The Internet makes people's lives more convenient, but it also brings the problem of personal information security.",
        "points": ["make + 宾语 + 形容词", "more convenient", "bring the problem of", "personal information security"],
        "hint": "make 后接形容词作宾补；两个分句用 but 连接。",
        "topic": "科技 · 网络", "difficulty": "基础",
    },
    {
        "zh": "站在山顶，我们被眼前的美景深深吸引，忘记了旅途的疲惫。",
        "reference": "Standing at the top of the mountain, we were deeply attracted by the beautiful scenery before us and forgot the tiredness of the journey.",
        "points": ["standing... 作状语", "be attracted by", "the scenery before us", "forget the tiredness"],
        "hint": "现在分词作状语，逻辑主语是 we；用 be attracted by。",
        "topic": "旅行 · 自然", "difficulty": "中等",
    },
    {
        "zh": "阅读不仅能增长知识，还能让我们在忙碌的生活中找到片刻宁静。",
        "reference": "Reading can not only increase our knowledge but also help us find a moment of peace in our busy lives.",
        "points": ["reading 作主语", "not only... but also...", "increase knowledge", "a moment of peace"],
        "hint": "not only... but also... 连接两个动词短语；reading 作主语用单数。",
        "topic": "阅读 · 生活", "difficulty": "中等",
    },
    {
        "zh": "这位科学家把一生都奉献给了研究，他的精神值得我们学习。",
        "reference": "The scientist devoted his whole life to research, and his spirit is worth learning from.",
        "points": ["devote... to...", "whole life", "be worth doing", "learn from"],
        "hint": "devote... to... 的 to 是介词；be worth doing 用主动表被动。",
        "topic": "人物 · 科学", "difficulty": "中等",
    },
    {
        "zh": "不管别人怎么说，她都坚持自己的选择。",
        "reference": "No matter what others said, she stuck to her choice.",
        "points": ["no matter what", "stick to", "her choice", "让步状语从句"],
        "hint": "“坚持选择”用 stick to her choice；注意 stick 的过去式 stuck。",
        "topic": "成长 · 选择", "difficulty": "基础",
    },
    {
        "zh": "随着人们环保意识的增强，越来越多的城市开始推广垃圾分类。",
        "reference": "As people's awareness of environmental protection grows, more and more cities are beginning to promote garbage sorting.",
        "points": ["as 引导伴随变化", "awareness of", "more and more", "promote garbage sorting"],
        "hint": "“随着……增强”用 as... grows；推广用 promote。",
        "topic": "环保 · 城市", "difficulty": "中等",
    },
    {
        "zh": "我建议你每天留出半小时锻炼身体，这对你的健康大有好处。",
        "reference": "I suggest that you set aside half an hour every day to exercise, which will do a lot of good to your health.",
        "points": ["suggest that... (should) do", "set aside", "which 引导非限制性定语从句", "do good to"],
        "hint": "suggest 后从句用虚拟语气；后半句可用 which 指代前面整件事。",
        "topic": "健康 · 建议", "difficulty": "较难",
    },
]


def main():
    entries = []
    for i, item in enumerate(ITEMS, 1):
        entry = {
            "id": f"t{i:03d}",
            "zh": item["zh"],
            "reference": item["reference"],
            "points": item["points"],
            "hint": item["hint"],
            "topic": item["topic"],
            "difficulty": item["difficulty"],
            "source": "上海高考翻译训练题库",
        }
        entries.append(entry)
    payload = {
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "count": len(entries),
        "entries": entries,
    }
    path = KB_DIR / "translation.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"翻译训练 {len(entries)} 条 · {path} · {path.stat().st_size/1024:.1f} KB")


if __name__ == "__main__":
    main()
