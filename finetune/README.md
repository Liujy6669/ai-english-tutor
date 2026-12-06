# 可选进阶：把「陆老师」的口吻 LoRA 进 4B

> 先说结论：**日常提分不需要微调**。资料库 + 检索 + 出题 + 批改已经在“用你的资料上课”。
> 微调改变的是**说话方式**（更像某本讲义、更简洁、固定题型套路），它灌不进可靠的事实——事实仍然靠检索。

## 这台机器的现实

- RTX 5060 Laptop 8GB + 16GB 内存
- 4B 全参微调：不可能
- 4B QLoRA（4bit，seq 1024，r=16）：**勉强可行**，约 6~7GB 显存，300 条样本跑 3~6 小时
- 建议：先跑 100 条、200 步看效果，别一上来通宵

## 三步

### 1. 造数据（需要私教服务已启动）

```bat
cd /d "D:\AI工程文件\学习\AI英语私教\finetune"
..\.venv\Scripts\python.exe make_sft.py --n 200
```

它会从 `kb/chunks.jsonl` 里随机抽知识点，让本地模型以“陆老师”的口吻生成「讲解 / 出题 / 批改」三类对话，写到 `sft.jsonl`。
想只保留某一科：`--cat 语法`。

### 2. 装训练环境（一次性，约 6GB）

```bat
py -3.10 -m venv .venv-train
.venv-train\Scripts\python.exe -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple torch --index-url https://download.pytorch.org/whl/cu128
.venv-train\Scripts\python.exe -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple unsloth trl datasets peft accelerate
```

### 3. 训练

```bat
.venv-train\Scripts\python.exe train_lora.py
```

产出 `lora_out/`（safetensors）。想给 llama.cpp 用，需要转 GGUF：

```bat
git clone https://github.com/ggml-org/llama.cpp
python llama.cpp\convert_lora_to_gguf.py lora_out --outtype f16 --outfile lora.gguf
```

然后启动模型时加一行：

```
--lora lora.gguf
```

## 什么时候值得做

- 你发现它讲课“太像 AI”，想要更接近某本讲义的节奏
- 你想让它固定输出某种模板（比如每次作文批改都是“总分—逐段—升格”）
- 你有大量自己写的范文/批注，想让它模仿你的写法

## 什么时候别做

- 想让它“记住”单词表、语法点 → 用资料库，微调会忘、会编
- 只有 50 条数据 → 不如改系统提示词
- 明天就春考 → 去刷题，别折腾训练
