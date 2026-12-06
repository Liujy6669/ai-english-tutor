# -*- coding: utf-8 -*-
"""教研组手写「深度讲解」金样本。每条 7 层，用于 LoRA 风格训练。
运行本文件会生成 gold_deep.jsonl。
"""
import json
from pathlib import Path

DATA = [
    {
        "id": "g_virtual_inversion",
        "cat": "语法",
        "q": "虚拟语气里 if 省略后，为什么要把 were/should/had 提到主语前面？",
        "variants": ["if 省略的虚拟条件句为什么要倒装？", "Were I you 这种写法是怎么来的？"],
        "a": """1. 本质：这是**省略 if 的虚拟条件句**，把 were/should/had 提到主语前，用倒装代替连词 if。它不是疑问句，只是条件句的“压缩版”。
2. 为什么：条件句必须有一个“条件标记”。有 if 时，if 就是标记；省略 if 后标记消失，只能把助动词提前来补位。对比：**If I were you, I would apologize.** 与 **Were I you, I would apologize.** 两句话义完全相同；如果写成 I were you, I would...，读者会把它当成陈述句，条件关系就断了。
3. 结构：看到虚拟条件句 → 有 if 吗 → 有就保留 → 没有就找 were/should/had → 提到主语前 → 主句结构不变。否定词 not 留在主语后：**Had I not known, I would have come.**
4. 正反例：正确 **Were she here, she would help us.** / **Had he left earlier, he would have caught the train.** 错误 **Was I you, I would...**（were 不能改成 was）；**Had he left earlier, he would catch the train.**（主句时态与过去相反，应用 would have caught）。
5. 边界：从句里没有 were/should/had 时不能省 if，例如 **If you heat ice, it melts.** 不能写成 Heat ice, it melts. 另外，正式书面语才常用倒装，口语里保留 if 更自然。
6. 高考变式：语法填空 **______ (be) I you, I would take the chance.**（Were）；十一选十在句中挖空选 Were；翻译“要是他早点出发，就不会误车” → **Had he set off earlier, he would not have missed the train.**
7. 跨点拓展：它和“only + 状语置句首”的倒装共享同一个判断——**句首出现否定/条件标记时，助动词提前**；也和“虚拟语气时态后退”一起考，先判时间，再判形式。""",
    },
    {
        "id": "g_nonfinite_vs_clause",
        "cat": "语法",
        "q": "非谓语动词和定语从句的边界到底在哪？",
        "variants": ["什么时候用分词作定语，什么时候必须用定语从句？", "The man standing there 和 The man who is standing there 有什么区别？"],
        "a": """1. 本质：定语从句是**一个完整的主谓结构**做定语；非谓语是**动词降级成短语**做定语。前者自带主语和时态，后者靠逻辑主语和语态。
2. 为什么：一个简单句只能有一个谓语。要修饰名词、又不想让两个谓语打架，只有两条路：把动作放进从句，或把动词降级。对比：**The man who stands at the gate is my teacher.** 与 **The man standing at the gate is my teacher.** 第一句用 who stands 明确“一般现在”；第二句用 standing 把动作压成分词。若写成 The man stands at the gate is my teacher，两个谓语相撞，句子不成立。
3. 结构：空格后是完整主谓 → 定语从句；只有动词 → 非谓语；再判主动/被动、进行/完成。主动进行用 doing，被动完成用 done，目的/将来用 to do。
4. 正反例：正确 **The book lying on the desk is mine.** / **The book which lies on the desk is mine.** 错误 **The book lies on the desk is mine.**（双谓语）；**The book lain on the desk is mine.**（lie 的过去分词是 lain，但此处表状态应用 lying）。
5. 边界：非谓语的逻辑主语必须与主句主语一致。**Walking down the street, I saw a dog.** 对；**Walking down the street, a dog saw me.** 逻辑主语变成 dog，句意荒诞，应改成 **When I was walking down the street, I saw a dog.**
6. 高考变式：语法填空 **The girl ______ (sit) by the window is my sister.**（sitting）；十一选十选现在分词；翻译“站在门口的那个人是我的老师” → **The man standing at the gate is my teacher.**
7. 跨点拓展：它和非谓语作状语共享“逻辑主语”判断；和定语从句共享“先行词在从句中作什么成分”的判断。先定成分，再定形式。""",
    },
    {
        "id": "g_where_which",
        "cat": "语法",
        "q": "定语从句里 where 和 which 的边界怎么划？",
        "variants": ["什么时候用 where，什么时候用 which？", "The city where I visited 为什么错？"],
        "a": """1. 本质：where = 介词 + which，在从句中作**地点状语**；which 在从句中作**主语或宾语**。判断标准不是“先行词是不是地点”，而是“从句缺什么成分”。
2. 为什么：从句缺宾语时，必须用 which/that 填坑；用 where 就等于“状语已经有了，宾语还缺着”，句子不完整。对比：**The city where I was born is beautiful.**（I was born in the city，缺状语）与 **The city which I visited is beautiful.**（I visited the city，缺宾语）。写成 The city where I visited 就是 visited 后面缺宾语，错。
3. 结构：把先行词代回从句 → 看从句缺主语/宾语/状语 → 缺主/宾用 which/that → 缺地点状语用 where = in/at which。
4. 正反例：正确 **This is the house where he lives.** / **This is the house which he bought.** 错误 **This is the house where he bought.**（bought 缺宾语）；**This is the house which he lives.**（lives 不缺宾语，缺介词 in）。
5. 边界：先行词是 case、point、situation、stage 等抽象“地点”时，也可用 where；但只要从句缺宾语，仍然只能用 which。**I've reached a point where I need a break.** 对；**the point which he made** 对，因为 made 缺宾语。
6. 高考变式：语法填空 **The school ______ he studied has changed.**（where）；十一选十选 where；翻译“这就是我出生的城市” → **This is the city where I was born.**
7. 跨点拓展：它和“介词 + which”是同一件事的两种写法；也和“关系副词 when/why”共享“先行词在从句中作状语”的判断。先划成分，再选词。""",
    },
    {
        "id": "g_that_what",
        "cat": "语法",
        "q": "主语从句里 that 和 what 为什么总选错？",
        "variants": ["名词性从句中 that 和 what 怎么区分？", "That he said 和 What he said 有什么区别？"],
        "a": """1. 本质：that 只起连接作用，**不作任何成分**；what = the thing that，**在从句中作主语、宾语或表语**。一句话：从句缺成分用 what，不缺成分用 that。
2. 为什么：名词性从句需要一个“连接词”把从句嵌进主句。that 是纯连接词，后面必须是完整句子；what 既是连接词又是代词，自己就是那个缺失的成分。对比：**That he lied surprised us.**（he lied 完整）与 **What he said surprised us.**（said 缺宾语，what 补上）。写成 That he said surprised us，句意变成“他说了那件事”，而且 that 不占成分，said 仍缺宾语。
3. 结构：划出从句 → 看主谓宾是否齐全 → 齐全用 that → 缺主/宾/表用 what → 注意语序用陈述语序。
4. 正反例：正确 **What matters is your attitude.** / **That she passed the exam made us happy.** 错误 **That matters is your attitude.**（matters 缺主语）；**What she passed the exam made us happy.**（从句完整，what 多余）。
5. 边界：that 在宾语从句中可省略，在主语从句、同位语从句中不可省；whether/if 也不作成分，别和 what 混。**Whether he will come is unknown.** 对。
6. 高考变式：语法填空 **______ he said at the meeting surprised everyone.**（What）；十一选十选 What；翻译“他所做的事让我们感动” → **What he did moved us.**
7. 跨点拓展：它和定语从句的 that 共享“that 不作成分”的判断；和强调句的 that 也共享“去掉框架句子仍完整”的检验。先看缺不缺成分，再看句子是否完整。""",
    },
    {
        "id": "g_cleft_vs_relative",
        "cat": "语法",
        "q": "强调句和定语从句怎么一眼区分？",
        "variants": ["It was in the park that I met him 是强调句还是定语从句？", "强调句的 that 和定语从句的 that 有什么区别？"],
        "a": """1. 本质：强调句是 **It is/was + 被强调部分 + that/who + 其余** 的固定框架，去掉框架后剩下的部分仍是完整句子；定语从句的 that 在从句中作成分，去掉后从句会缺胳膊少腿。
2. 为什么：强调句只是把某个成分“拎出来”放在聚光灯下，句子骨架不变；定语从句是用一个句子修饰名词，that 必须充当主/宾。对比：**It was in the park that I met him.** 去掉 It was...that → **I met him in the park.** 完整；**This is the park that I visited.** 去掉 that → I visited 缺宾语。
3. 结构：去掉 It is/was 和 that → 能还原成完整句子 → 强调句；不能还原、从句缺成分 → 定语从句。再看被强调部分：人可用 who，时间/地点仍用 that，不用 when/where。
4. 正反例：正确 **It was in 2020 that he went abroad.** / **This is the book that he bought.** 错误 **It was in the park where I met him.**（强调句不用 where）；**It was the park that I met him.**（强调地点应为 in the park）。
5. 边界：强调句不能强调谓语动词；要强调谓语用 do/does/did。**He did come yesterday.** 对。另外，It is...that 也可能是“主语从句 + 定语从句”，要靠还原法验。
6. 高考变式：语法填空 **It was not until midnight ______ he finished the work.**（that）；十一选十选 that；翻译“正是在那家书店，我遇到了他” → **It was in that bookstore that I met him.**
7. 跨点拓展：它和“not until 的强调句”一起考；也和“主语从句 It is important that...”共享 It is...that 外形，靠“去掉后是否完整”区分。""",
    },
    {
        "id": "g_present_perfect",
        "cat": "语法",
        "q": "现在完成时和一般过去时的边界怎么划？",
        "variants": ["什么时候用现在完成时，什么时候用一般过去时？", "I have lost my key 和 I lost my key 有什么区别？"],
        "a": """1. 本质：现在完成时 = **过去发生的动作与现在有联系**（结果、经历、持续）；一般过去时 = **过去某个时间的事实**，与现在切断。
2. 为什么：时间状语和说话人的关注点决定时态。**I have lost my key.** 意思是“钥匙现在还没找到，我进不了门”；**I lost my key yesterday.** 只陈述昨天丢了钥匙，不关心现在。若把 yesterday 和 have lost 连用，时间坐标冲突，错。
3. 结构：先看时间词 → yesterday/ago/in 2020/last week 用一般过去；already/yet/so far/since/for 用现在完成 → 再看是否强调现在结果 → 最后看动词是瞬间还是延续。
4. 正反例：正确 **I have lived here for ten years.** / **I moved here ten years ago.** 错误 **I have bought the book for three years.**（buy 是瞬间动词，不能与 for 连用，应说 have had）；**I have seen him yesterday.**（yesterday 与完成时冲突）。
5. 边界：瞬间动词的完成时不能表持续，要换成状态动词：have had / have been in / have known。since 后接时间点，for 后接时间段。
6. 高考变式：语法填空 **Since 2019, the city ______ (take) on a new look.**（has taken）；十一选十选过去分词；翻译“我已经在这里住了十年” → **I have lived here for ten years.**
7. 跨点拓展：它和过去完成时共享“时间参照点”的判断；和被动语态一起考“has been done”。先定时间轴，再定语态。""",
    },
    {
        "id": "g_grammar_predicate",
        "cat": "语法",
        "q": "语法填空有提示词时，怎么判断填谓语还是非谓语？",
        "variants": ["语法填空给动词提示词，什么时候填谓语什么时候填非谓语？", "有提示词的语法填空怎么判断时态和语态？"],
        "a": """1. 本质：先看**这句话有没有谓语**。没有谓语 → 填谓语（定时态、语态、主谓一致）；已经有谓语 → 填非谓语（定主动/被动、目的/伴随）。
2. 为什么：一个简单句只能有一个谓语。出题人给动词提示词，就是让你判断这个动词在句中是“主干”还是“枝叶”。对比：**He ______ (walk) to school when he saw an old friend.** 主句缺谓语 → walked；**______ (walk) to school, he saw an old friend.** 已有 saw → Walking。
3. 结构：划出句子 → 找连词/关系词 → 数谓语 → 缺谓语就填谓语 → 不缺就填非谓语 → 再判主动被动。
4. 正反例：正确 **The letter ______ (send) yesterday has arrived.**（was sent，从句谓语）；**______ (send) yesterday, the letter has arrived.**（Sent，非谓语）。错误 **The letter sending yesterday has arrived.**（信被寄，应用过去分词）；**He walking to school saw an old friend.**（walk 与 saw 双谓语，应加 and 或改分词）。
5. 边界：并列谓语用 and/but 连接，不算双谓语；从句缺谓语也算缺。祈使句、情态动词后的动词原形不要误判为非谓语。
6. 高考变式：语法填空 **______ (face) with the challenge, she didn't give up.**（Faced）；十一选十选过去分词；翻译“面对困难，她没有放弃” → **Faced with difficulties, she didn't give up.**
7. 跨点拓展：它和非谓语作定语/状语共享“逻辑主语”判断；和时态语态共享“时间+主被动”判断。先定主干，再定枝叶。""",
    },
    {
        "id": "g_eleven_pos",
        "cat": "词汇",
        "q": "十一选十里，怎么用词性先排除一半选项？",
        "variants": ["十一选十有什么快速提分方法？", "十一选十怎么判断空格填什么词性？"],
        "a": """1. 本质：十一选十考的不是“认识 11 个词”，而是**先定词性、再定词义**。词性错一定错，词义错还有可能蒙对。
2. 为什么：英语句子的位置决定词性。冠词/形容词后是名词；主语后、情态动词后是动词；名词前是形容词；动词/形容词/句子前后是副词。先把 11 个词按名词、动词、形容词、副词分组，再把 10 个空按位置定词性，选项立刻从 11 个缩到 2-3 个。
3. 结构：①标词性（注意一词多性）→ ②标空位（看冠词、介词、主谓宾）→ ③同词性匹配 → ④用复现、搭配、逻辑验。
4. 正反例：正确 **The ______ of the study surprised us.** 空位在 the 后、of 前，必须是名词，选 **findings**；**She ______ the problem calmly.** 主语后缺谓语，选动词 **approached**。错误 **She approached the problem calm.**（calm 是形容词，不能修饰 approached，应用 calmly）。
5. 边界：一词多性很常见，如 record 可名可动、last 可形可动；副词也可修饰整个句子。不要只看词形，要看空位。
6. 高考变式：十一选十给 11 词选 10；语法填空给提示词变词性；翻译里选词块。三者的共同动作都是“先定成分，再定词性”。
7. 跨点拓展：它和完形填空共享“上下文复现”判断；和语法填空共享“句子成分”判断。先把句子骨架划出来，再谈词义。""",
    },
    {
        "id": "g_familiar_new_meaning",
        "cat": "词汇",
        "q": "词汇题里熟词僻义怎么预判？",
        "variants": ["遇到认识的词但讲不通怎么办？", "高考英语熟词僻义怎么判断？"],
        "a": """1. 本质：熟词僻义 = **常见词在特定搭配里取了不常见的义项**。判断顺序不是“背冷门义”，而是“常见义讲不通 → 看搭配 → 换义项”。
2. 为什么：高考喜欢用“认识但讲不通”的词制造障碍。比如 address 常见“地址”，但在 **address the problem** 里是“处理”；land 常见“土地”，在 **land a job** 里是“获得”；company 常见“公司”，在 **keep sb. company** 里是“陪伴”。
3. 结构：①代入常见义 → ②句子逻辑不通 → ③看搭配（动词+名词、介词短语）→ ④看词性是否变化 → ⑤换义项再代回。
4. 正反例：正确 **The government is trying to address the housing problem.**（处理）；**He landed a well-paid job.**（获得）。错误 **He addressed the letter to me.** 这里 address 是“写地址/寄给”，不是“处理”，要靠 to 判断。
5. 边界：不要过度引申。先看是不是固定搭配，再看是不是词性变化；实在讲不通，再用上下文褒贬和逻辑救。
6. 高考变式：十一选十考 address 的动词义；完形考 land 的“获得”；阅读考 company 的“陪伴”。三处都靠搭配定。
7. 跨点拓展：它和构词法猜词共享“词根+语境”判断；和一词多义共享“核心义→引申义”的路径。先抓核心义，再顺搭配走。""",
    },
    {
        "id": "g_the_more",
        "cat": "翻译",
        "q": "翻译里“越……越……”怎么处理？",
        "variants": ["“越努力越幸运”怎么译？", "the more the more 句型怎么用？"],
        "a": """1. 本质：**the + 比较级，the + 比较级**。前一个是条件从句，后一个是主句，意思是“越……就越……”。
2. 为什么：这是英语里表“比例/条件”的固定框。两个比较级必须成对出现，而且都要带 the。**The more you practice, the better you will be.** 若写成 More you practice, better you will be，两个 the 都丢了，框架不成立。
3. 结构：①找两个变量 → ②各写 the + 比较级 → ③从句在前、主句在后 → ④主语太长可倒装 → ⑤检查比较级是否重复加 more。
4. 正反例：正确 **The harder he works, the more progress he makes.** / **The more carefully you plan, the fewer mistakes you will make.** 错误 **The more you practice, the more better you will be.**（better 已是比较级，不能再加 more）；**Harder you work, the more progress you make.**（缺 the）。
5. 边界：比较级本身是 -er 时不能再加 more；the 不能省；如果主句主语过长，可倒装：**The more we study, the more we learn.** 一般不必倒装。
6. 高考变式：翻译“你越努力，进步越大” → **The harder you work, the more progress you will make.**；语法填空 **The more you read, the ______ (good) your writing will be.**（better）；十一选十选比较级。
7. 跨点拓展：它和比较级、条件状语从句共享“条件→结果”逻辑；也和“倍数表达”一起考“比较级的修饰”。先定两个变量，再套框架。""",
    },
    {
        "id": "g_no_subject",
        "cat": "翻译",
        "q": "无主句翻译怎么补主语？",
        "variants": ["中文没有主语的句子怎么译成英文？", "“据说”“必须”这类无主句怎么翻？"],
        "a": """1. 本质：中文可以靠语境省主语，英文除祈使句外**必须有主语**。补主语不是随便加，而是判断动作的**执行者**和**交际意图**。
2. 为什么：英语句子的骨架是“主语+谓语”，没有主语句子立不住。中文“下雨了”“禁止吸烟”“据说他病了”都没有主语，但英文要分别补 it、被动、it is said。
3. 结构：①判断执行者 → ②泛指用 we/you/one → ③自然现象用 it → ④存在用 there be → ⑤不知道执行者用被动 → ⑥据说/据报道用 It is said/reported that...
4. 正反例：正确 **It is said that he is ill.** / **Smoking is not allowed here.** / **We should protect the environment.** 错误 **Is said that he is ill.**（缺主语）；**禁止吸烟 → No smoking here.** 作为标语可以，但在完整句翻译里要用被动或情态动词。
5. 边界：祈使句可以无主语：**Close the door, please.** 谚语可用 one：**One should keep one's word.** 不要所有无主句都加 we，语气会太主观。
6. 高考变式：翻译“据说这座桥建于 1990 年” → **It is said that the bridge was built in 1990.**；翻译“必须采取有效措施” → **Effective measures must be taken.**；语法填空考 It is said that 的主语从句。
7. 跨点拓展：它和被动语态共享“不知道/不必说执行者”的判断；和形式主语 it 共享“真正主语后置”。先定执行者，再定句式。""",
    },
    {
        "id": "g_world_famous",
        "cat": "翻译",
        "q": "四字格“举世闻名”怎么译才不中式？",
        "variants": ["“举世闻名”怎么翻译？", "四字格翻译一定要逐字译吗？"],
        "a": """1. 本质：四字格先**拆义**，再选英文**词块**，不是逐字对译。“举世闻名” = 全世界都知道 → **world-famous / known throughout the world**。
2. 为什么：逐字译成 famous in the whole world 语法没错，但搭配平淡、不地道；高考翻译评分看“词块准确、搭配自然”。**The city is world-famous for its gardens.** 比 famous in the whole world 更像英语。
3. 结构：①拆成核心义（谁+怎么样）→ ②选形容词/动词短语 → ③检查介词搭配 → ④看主语是人/物/地点 → ⑤避免中式副词堆砌。
4. 正反例：正确 **The bridge is world-famous for its design.** / **The scientist is known throughout the world.** 错误 **The bridge is famous in the whole world for its design.**（可懂但不地道）；**The bridge is world famous for design.**（缺 its，特指弱）。
5. 边界：有些四字格必须意译，如“因地制宜” → **adapt to local conditions**；“举世闻名”可直译词块，但不要加 the whole world 这种啰嗦表达。
6. 高考变式：翻译“这座城市以园林举世闻名” → **The city is world-famous for its gardens.**；翻译“长城闻名中外” → **The Great Wall is known throughout the world.**；作文里也可用 world-famous 提升表达。
7. 跨点拓展：它和“词块搭配”共享“动词/形容词+介词”的判断；和作文高级表达共享“用具体词块代替空泛形容词”。先拆义，再选块。""",
    },
    {
        "id": "g_essay_opening",
        "cat": "英语作文",
        "q": "指导性写作开头怎么 3 句入题？",
        "variants": ["作文开头怎么写才不模板？", "英语作文第一段怎么快速入题？"],
        "a": """1. 本质：开头三句 = **现象/背景 → 聚焦问题 → 亮明立场**。不是三句废话，而是三句递进。
2. 为什么：阅卷老师 10 秒定档，第一段必须让他看到“你读懂了题、你有观点”。堆模板（With the development of society...）会立刻被判空泛。**Nowadays phones are common on campus. But they often distract students. In my view, schools should limit their use in class, not ban them outright.** 三句各有任务。
3. 结构：①现象句（具体到题目场景）→ ②问题/争议句（but/however）→ ③观点句（In my view / I believe）。三句之内不要展开例子。
4. 正反例：正确 **Many students bring phones to school. This has caused problems in class. I think schools should set clear rules instead of banning phones.** 错误 **With the development of society, phones are very important. We should use them properly.**（空泛、无立场、无题目场景）。
5. 边界：书信开头要先表明身份/目的：**I'm writing to apply for...**；图表作文要先描述趋势，再亮观点；不要所有题都套现象句。
6. 高考变式：建议信开头 **I'm writing to suggest that...**；申请信 **I'm writing to apply for the position...**；议论文 **When it comes to..., opinions vary.**
7. 跨点拓展：它和 PEEL 主体段共享“观点句”判断；和结尾段共享“回扣题目”。开头立论，主体支撑，结尾回扣。""",
    },
    {
        "id": "g_peel",
        "cat": "英语作文",
        "q": "议论文主体段怎么用 PEEL 结构？",
        "variants": ["英语作文主体段怎么写得有逻辑？", "PEEL 结构是什么，怎么用？"],
        "a": """1. 本质：PEEL = **Point 观点 → Evidence 证据 → Explain 解释 → Link 回扣**。一段只解决一个观点。
2. 为什么：内容分看“观点+支撑”。只给观点是空泛，只堆例子是流水账。**Regular exercise improves academic performance. A survey of 200 students found that those who exercised 30 minutes a day scored higher in tests. This is because exercise increases blood flow to the brain. Therefore, schools should encourage daily exercise.** 四步齐全。
3. 结构：①主题句（一句话观点）→ ②例子/数据（1-2 句）→ ③解释因果（2 句）→ ④回扣题目（1 句）。例子不要超过两句，解释要占一半。
4. 正反例：正确 **Reading broadens our horizons. For example, novels set in other countries help us understand different cultures. This is because we see the world through others' eyes. So reading should be part of our daily life.** 错误 **Reading is good. I like reading. Reading is very important.**（无证据、无解释、原地打转）。
5. 边界：一段一个观点；例子要具体到人/事/数据，不要“many people think”；回扣不要重复主题句原话，要换词。
6. 高考变式：建议信主体段 **First, ... For example, ... This is because ... Therefore, ...**；议论文让步段 **Admittedly, ... However, ...**；图表作文 **The chart shows... This is mainly because...**
7. 跨点拓展：它和开头段共享“观点句”判断；和概要写作共享“主旨+支撑”的压缩逻辑。先立观点，再给证据，再解释。""",
    },
    {
        "id": "g_summary_topic",
        "cat": "概要",
        "q": "概要写作怎么找主旨句？",
        "variants": ["概要写作第一步做什么？", "怎么快速找到文章的主旨？"],
        "a": """1. 本质：主旨句 = **全文反复出现的对象 + 作者对它的核心判断**。不是第一句话，也不是某个例子。
2. 为什么：概要考“压缩”，不是“摘抄”。先找主题词（高频名词），再找作者态度（转折/结论），才能用一句话锁住全文。**The passage discusses how online learning affects students. While it offers flexibility, it may reduce face-to-face interaction.** 对象是 online learning，判断是“有利有弊”。
3. 结构：①读首末段 → ②圈高频名词 → ③找转折词 however/but/yet → ④找结论词 therefore/in conclusion → ⑤用“对象+判断”写一句话。
4. 正反例：正确 **The passage explains why bees are important to agriculture.** 错误 **The passage talks about bees. Bees live in hives. Bees make honey.**（这是细节罗列，不是主旨）。
5. 边界：实验报告的主旨是“研究目的+结论”，不是方法细节；说明文的主旨是“说明对象+特征”；议论文的主旨是“论点+态度”。
6. 高考变式：概要开头 **The passage mainly discusses...**；概要主体按“要点 1/2/3”压缩；概要结尾 **In conclusion, ...** 不要加自己的观点。
7. 跨点拓展：它和阅读主旨题共享“主题词+态度”判断；和 PEEL 共享“观点+支撑”的结构。先锁对象，再锁判断。""",
    },
    {
        "id": "g_quick_response",
        "cat": "听说",
        "q": "快速应答怎么抓疑问词？",
        "variants": ["听说测试快速应答有什么技巧？", "听到问题反应不过来怎么办？"],
        "a": """1. 本质：快速应答 = **听疑问词定答法**。what 问内容，where 问地点，when 问时间，who 问人，why 问原因，how 问方式，一般疑问句答 yes/no，选择疑问句选其一。
2. 为什么：考试反应时间只有几秒，逐词听懂不现实。先抓疑问词，再抓时态/人称，就能搭出答句。**Where did you go last weekend?** → 只需答地点：**I went to the park.**
3. 结构：①听第一个疑问词 → ②定句型 → ③抓关键词（时间/地点/人）→ ④用最短完整句回答 → ⑤检查时态一致。
4. 正反例：正确 **How do you go to school? → By bus.** / **Why are you late? → Because I missed the bus.** 错误 **Where did you go? → Yes, I did.**（答非所问）；**When will you come? → I come tomorrow.**（时态不一致，应用 will come）。
5. 边界：反意疑问句按事实答 yes/no：**You didn't finish it, did you? → No, I didn't.** 否定疑问句也按事实：**Don't you like it? → Yes, I do.** 不要被中文习惯带偏。
6. 高考变式：快速应答考 where/when/why/how；情景提问考 How do you...? / What do you think of...?；复述考主旨+细节。
7. 跨点拓展：它和听力对话共享“疑问词定位”技巧；和情景提问共享“疑问句语序”。先抓疑问词，再搭骨架。""",
    },
]


def main():
    out = Path(__file__).with_name("gold_deep.jsonl")
    with out.open("w", encoding="utf-8") as f:
        for d in DATA:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    print(f"wrote {len(DATA)} -> {out}")


if __name__ == "__main__":
    main()
