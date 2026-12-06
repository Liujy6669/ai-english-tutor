# 刘老师 · AI 英语私教 REST API

Base URL：`http://127.0.0.1:8765`  
交互式文档：`http://127.0.0.1:8765/docs`

软件默认只启动本地内部 API 服务，不会启动 `llama-server`，也不会打开浏览器；桌面界面通过这个服务调用模型。请先启动模型 API，或在桌面版右上角“设置”中配置：

```json
{
  "llm_base": "http://127.0.0.1:8080",
  "llm_api_key": "",
  "llm_model": ""
}
```

远程 OpenAI-compatible 服务示例：

```json
{
  "llm_base": "https://api.example.com/v1",
  "llm_api_key": "sk-...",
  "llm_model": "模型名"
}
```

> `llm_base` 只写到版本前缀（通常到 `/v1`），程序会自动拼接 `/v1/chat/completions`；如果服务地址本身没有 `/v1`，按服务商文档调整。

## 配置接口

桌面版设置面板使用这三个接口；保存后立即生效，无需重启。

### 读取配置

```http
GET /api/config
```

```json
{
  "llm_base": "http://127.0.0.1:8080",
  "llm_api_key": "",
  "llm_model": "",
  "app_port": 8765
}
```

### 保存配置

```http
POST /api/config
Content-Type: application/json
```

请求体只需要传要修改的字段：

```json
{
  "llm_base": "https://api.example.com/v1",
  "llm_api_key": "sk-...",
  "llm_model": "gpt-4o-mini"
}
```

返回 `{"ok": true, "config": {...}, "restart_required": false, "saved_port": 8765}`。Key 和模型名传空字符串表示清空；`llm_base` 不能为空。`app_port` 可以在请求体里一起传（1024–65535），但当前运行中的服务不会换端口，`restart_required: true` 表示需要重启软件；`saved_port` 是已经写进配置文件的端口。

### 测试连接（不保存）

```http
POST /api/config/test
Content-Type: application/json
```

请求体同保存接口，返回：

```json
{"ok": true, "model": "刘老师-4B-Deep", "detail": "连接成功"}
```

失败时返回 `ok: false` 和 `detail`，不会写入配置。

## 健康检查

轻量检查（不访问模型，启动时使用）：

```http
GET /api/ping
```

```json
{"ok": true, "teacher": "刘老师", "kb": 5138, "port": 8765}
```

完整检查（会访问模型 API）：

```http
GET /api/health
```

返回：

```json
{
  "llm": true,
  "model": "刘老师-4B-Deep",
  "ctx": 24576,
  "kb": 5138,
  "api": "http://127.0.0.1:8080",
  "teacher": "刘老师"
}
```

`llm:false` 表示当前模型 API 不可达；网页仍能打开，出题可用，聊天和翻译批改会报错。

## 翻译训练

### 题库统计

```http
GET /api/translab/stats
```

```json
{"count": 35, "max_score": 5}
```

### 抽题

```http
GET /api/translab/question?exclude=t001,t002
```

`exclude` 是逗号分隔的已抽题 id，可省略。返回：

```json
{
  "id": "t001",
  "zh": "面对网店的挑战，这家百年老店多措并举，最终转危为机，再创辉煌。",
  "points": ["Faced with... 作状语", "take various measures", "turn the crisis into an opportunity", "recreate its former glory"],
  "hint": "先确定主干：这家老店多措并举、转危为机；前半句用 faced with 作状语。",
  "topic": "四字格 · 商业",
  "difficulty": "中等",
  "source": "上海高考翻译训练题库",
  "max_score": 5
}
```

**不调用模型**，因此响应很快。

### 批改

```http
POST /api/translab/grade
Content-Type: application/json
```

请求：

```json
{
  "id": "t001",
  "answer": "Faced with the challenge of online shops, this old shop took many measures and turned the crisis into an opportunity."
}
```

返回：

```json
{
  "id": "t001",
  "zh": "面对网店的挑战，这家百年老店多措并举，最终转危为机，再创辉煌。",
  "student": "Faced with the challenge of online shops, this old shop took many measures and turned the crisis into an opportunity.",
  "score": 3.5,
  "max_score": 5,
  "level": "良好",
  "corrected": "Faced with the challenge of online shops, this century-old shop took various measures and finally turned the crisis into an opportunity, recreating its former glory.",
  "reference": "Faced with the challenge of online shops, this century-old shop took various measures and finally turned the crisis into an opportunity, recreating its former glory.",
  "points": ["Faced with... 作状语", "take various measures", "turn the crisis into an opportunity", "recreate its former glory"],
  "changes": ["把 this old shop 改为 this century-old shop；原因：更准确地表达“百年老店”"],
  "errors": ["漏译“再创辉煌”"],
  "comment": "主干正确，补上“再创辉煌”并注意 century-old 的搭配即可。",
  "model": "刘老师-4B-Deep"
}
```

- `score` 为 0–5 分，支持一位小数。
- `corrected` 是模型在你原译文基础上的修改版。
- `changes` / `errors` 是字符串数组，可能为空。
- 批改需要模型 API；不可达时返回 `503`。

## 其他可用接口

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/api/chat` | SSE 流式聊天，带 RAG 资料引用 |
| POST | `/api/quiz` | 生成语法/阅读/翻译等题目 JSON |
| POST | `/api/vision` | 上传图片批改作文/识题 |
| GET | `/api/library` | 知识库统计 |
| GET | `/api/words/stats` | 抽词库统计 |
| GET | `/api/words/draw` | 抽词 |
| GET | `/api/dictation/next` | 默写题 |
| GET | `/api/rare/stats` | 熟词僻义统计 |
| GET | `/api/rare/question` | 熟词僻义抽查/默写题 |

## curl 示例

```bash
curl http://127.0.0.1:8765/api/translab/question

curl -X POST http://127.0.0.1:8765/api/translab/grade \
  -H "Content-Type: application/json" \
  -d "{\"id\":\"t001\",\"answer\":\"Faced with the challenge of online shops, this old shop took many measures and turned the crisis into an opportunity.\"}"
```

Windows CMD 中把行尾 `\` 换成 `^`，或直接用 PowerShell 的 `Invoke-RestMethod`。
