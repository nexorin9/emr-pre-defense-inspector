# 病历自我防御预检器

## 项目概述

病历自我防御预检器（EMR Pre-Defense Inspector）是一款基于大语言模型的病历质量辅助工具。输入病历文本后，系统扮演「上级医生」角色，生成「哪些地方可能被质疑」的可操作预检清单，帮助医生在提交前完成自查整改。

## 核心功能

- **多维度质疑生成**：从诊断依据充分性、用药匹配、病历时限、病程记录、异常结果处理、知情同意、检查关联等维度全面审查
- **结构化报告输出**：支持 JSON、Markdown、Terminal 彩色输出、HTML 可视化报告
- **降级规则引擎**：当 LLM 不可用时，自动切换到本地规则引擎生成降级版报告
- **Batch 批处理**：支持批量处理多份病历，生成汇总统计报告
- **结果缓存**：基于病历文本 hash 的本地缓存，24 小时 TTL，避免重复 API 调用
- **交互式模式**：支持逐段粘贴病历文本，实时流式显示质疑结果

## 技术栈

- **核心框架**：Python 3.10+
- **LLM 接口**：OpenAI GPT-4o / Anthropic Claude 3.5 Sonnet
- **CLI 框架**：Click
- **终端输出**：Rich
- **模板引擎**：Jinja2
- **Web 服务**：FastAPI + Uvicorn
- **测试**：Pytest + pytest-asyncio

## 目录结构

```
emr-pre-defense-inspector/
├── .gitignore
├── README.md
├── buymeacoffee.png
├── requirements.txt
├── pyproject.toml
├── .env.example
├── data/
│   ├── sample_internal_medicine.txt
│   ├── sample_surgery.txt
│   ├── sample_obstetrics.txt
│   └── sample_emergency.txt
├── templates/
│   └── report.html
└── src/
    ├── __init__.py
    ├── config.py
    ├── models.py
    ├── llm/
    │   ├── __init__.py
    │   ├── base.py
    │   ├── openai_client.py
    │   └── claude_client.py
    ├── prompts/
    │   └── senior_physician_prompt.py
    ├── critique_engine.py
    ├── formatters/
    │   ├── __init__.py
    │   ├── json_formatter.py
    │   ├── markdown_formatter.py
    │   ├── terminal_formatter.py
    │   └── html_formatter.py
    ├── rules/
    │   ├── __init__.py
    │   ├── keyword_engine.py
    │   └── pattern_engine.py
    ├── cache.py
    ├── cli.py
    ├── cli_interactive.py
    └── web/
        ├── __init__.py
        ├── app.py
        └── server.py
```

## 快速开始

### 安装

```bash
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env 填入 API Key
```

### 样例数据

项目在 `data/` 目录提供了 4 个脱敏样例病历，覆盖不同科室和常见缺陷场景：

| 文件 | 科室 | 主题 | 预设缺陷维度 |
|------|------|------|-------------|
| `sample_internal_medicine.txt` | 心内科 | 冠心病待查 | 用药冲突、病程缺失、诊断依据不足 |
| `sample_surgery.txt` | 普外科 | 腹腔镜胆囊切除 | 知情同意缺失、术后记录缺失 |
| `sample_obstetrics.txt` | 产科 | 臀位分娩 | 产后记录稀疏、新生儿筛查缺失 |
| `sample_emergency.txt` | 急诊科 | 急性胰腺炎抢救 | 异常结果未复查、抢救知情缺失 |

```bash
# 查看样例数据列表
ls data/

# 使用样例病历测试
emr-pre-defense inspect data/sample_internal_medicine.txt

# 批量测试所有样例
emr-pre-defense batch data/ --pattern "*.txt"

# 使用 JSON 格式批量输入
emr-pre-defense inspect --input-json data/sample_records.json
```

> **免责声明**：样例病历为脱敏模拟数据，仅供测试使用，请勿与真实病例对号入座。

### CLI 使用

```bash
# 单份病历检查
emr-pre-defense inspect data/sample_internal_medicine.txt

# 指定输出格式
emr-pre-defense inspect data/sample_internal_medicine.txt --output json

# 指定关注维度
emr-pre-defense inspect data/sample_internal_medicine.txt --dimensions 诊断依据,用药与诊断匹配

# 生成 HTML 报告
emr-pre-defense inspect data/sample_internal_medicine.txt --output html

# 交互式模式
emr-pre-defense --interactive

# 批处理
emr-pre-defense batch data/ --pattern "*.txt"
```

### API 服务

```bash
uvicorn src.web.app:app --reload --port 8000
```

```bash
curl -X POST http://localhost:8000/inspect \
  -H "Content-Type: application/json" \
  -d '{"text": "患者男性，65岁，因\"胸闷、胸痛2小时\"入院..."}'
```

## 质疑维度说明

| 维度 | 说明 |
|------|------|
| 诊断依据充分性 | 诊断是否有足够的临床症状、体征、辅助检查支持 |
| 用药与诊断匹配 | 所用药物是否与诊断及病情相符 |
| 病历时限合规 | 入出院记录、手术记录等是否在规定时限内完成 |
| 病程记录及时性 | 病程记录是否及时、连续 |
| 关键节点完整 | 重要检查、手术、会诊等节点是否有记录 |
| 异常结果处理 | 异常检验检查结果是否有分析处理记录 |
| 知情同意完备 | 手术、操作、特殊检查等是否有知情同意书 |
| 检查检验关联 | 检验检查结果与临床决策是否相符 |

## 输出示例

```json
{
  "total_issues": 5,
  "risk_distribution": {
    "high": 1,
    "medium": 2,
    "low": 2
  },
  "issues": [
    {
      "dimension": "诊断依据充分性",
      "risk_level": "high",
      "confidence": 0.92,
      "location": "入院诊断部分，第3段",
      "quote": "患者自行诊断为\"冠心病\"，但入院后未完成心电图、心肌酶谱等基本检查",
      "suggestion": "建议补充心电图、心肌酶谱等检查明确诊断依据"
    }
  ]
}
```

## 配置说明

### 环境变量 (.env)

```bash
# LLM API 配置
OPENAI_API_KEY=sk-xxx        # OpenAI API Key
ANTHROPIC_API_KEY=sk-ant-xxx # Anthropic API Key
MODEL_NAME=gpt-4o            # 默认模型
API_BASE_URL=https://api.openai.com/v1  # API 地址

# Web 服务配置
HOST=0.0.0.0
PORT=8000
```

## 高级用法

### 自定义质疑维度

```bash
# 只关注特定维度
emr-pre-defense inspect input.txt --dimensions 诊断依据,用药与诊断匹配

# 设置置信度阈值
emr-pre-defense inspect input.txt --confidence-threshold 0.8

# 组合使用
emr-pre-defense inspect input.txt --dimensions 诊断依据,病程记录 --output json
```

### 自定义 Prompt

可以通过环境变量自定义系统提示词：

```bash
# 使用自定义提示词模板
export SENIOR_PHYSICIAN_PROMPT="你是一位严厉的病历审核专家..."

emr-pre-defense inspect input.txt
```

高级用户可以编辑 `src/prompts/senior_physician_prompt.py` 中的提示词模板，添加机构特定的审核规则。

### 多 API Key 管理

当团队共享使用时，推荐使用 `.env` 文件管理 API Key：

```bash
# 创建生产环境配置
cp .env.example .env.prod

# 编辑 .env.prod 填入实际 Key
vim .env.prod

# 使用指定配置运行
EMR_ENV=.env.prod emr-pre-defense inspect input.txt
```

支持配置多个 API Key 轮流使用，降低单 Key 限流风险：

```bash
# .env 中配置多个 Key
OPENAI_API_KEY_1=sk-xxx-1
OPENAI_API_KEY_2=sk-xxx-2
ANTHROPIC_API_KEY=sk-ant-xxx

# 系统会自动负载均衡
```

### 使用降级规则引擎

当 LLM 不可用或需要快速扫描时，使用本地规则引擎：

```bash
# 强制使用规则引擎（不调用 LLM）
emr-pre-defense inspect input.txt --engine rule

# 自动模式：LLM 不可用时自动切换到规则引擎
emr-pre-defense inspect input.txt --engine auto
```

规则引擎支持以下检测规则：

| 规则类型 | 检测内容 |
|----------|----------|
| 诊断依据缺失 | 诊断与检查结果不匹配 |
| 用药剂量异常 | 超剂量或配伍禁忌 |
| 病程超时 | 超过规定时限未记录 |
| 知情同意缺失 | 手术/操作无同意书记录 |

### 清除缓存

```bash
# 清除所有缓存
emr-pre-defense clear-cache

# 清除超过7天的缓存
emr-pre-defense clear-cache --older-than 7

# 查看缓存状态
emr-pre-defense clear-cache --status
```

### 交互式模式技巧

```bash
# 启动交互式模式
emr-pre-defense --interactive

# 在交互模式中：
# - 粘贴病历文本（超过100字自动分析）
# - 输入 "dims" 查看可用维度
# - 输入 "quit" 或 Ctrl+C 退出
# - 退出时可选择保存历史记录
```

### 批量处理进阶

```bash
# 并行处理（控制并发数）
emr-pre-defense batch data/ --pattern "*.txt" --parallel 4

# 生成汇总报告到指定目录
emr-pre-defense batch data/ --pattern "*.txt" --output-dir reports/

# 只显示高风险问题
emr-pre-defense batch data/ --pattern "*.txt" --min-risk high
```

## 常见问题

**Q: LLM 幻觉问题如何处理？**
A: 系统内置置信度评分，低于阈值的质疑会被标记为「低置信度」供人工复核。同时提供降级规则引擎作为备选。

**Q: 是否支持本地模型？**
A: 支持通过 `API_BASE_URL` 配置对接本地 LLM 服务（如 Ollama）。

```bash
# 配置使用本地 Ollama
export API_BASE_URL=http://localhost:11434/v1
export MODEL_NAME=llama3
```

**Q: 如何处理降级规则引擎的局限性？**
A: 规则引擎适合快速扫描和离线环境，但不能覆盖所有质疑维度。建议将规则引擎作为「初筛」工具，发现疑似问题后再用 LLM 引擎进行深入分析。

**Q: 缓存失效后如何处理？**
A: 缓存默认 24 小时失效。可以用 `emr-pre-defense clear-cache` 手动清除，或通过 `--no-cache` 选项跳过缓存直接分析。

**Q: 批量处理时如何避免 API 限流？**
A: 使用 `--parallel` 参数控制并发数（默认 2），或配置多个 API Key 实现负载均衡。

**Q: 如何在 Web 服务中启用认证？**
A: 可以在 `src/web/app.py` 中添加中间件实现 API Key 认证，或通过 Nginx 反向代理配置基础认证。

## 输出示例

### Terminal 彩色输出

```
$ emr-pre-defense inspect data/sample_internal_medicine.txt

 病历自我防御预检报告
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 风险分布
 ● HIGH   ████  2
 ● MEDIUM ████████████  5
 ● LOW    ████  3

 质疑清单
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 【诊断依据充分性】 ⚠️ HIGH  (置信度: 92%)
   位置: 入院诊断部分，第3段
   原文: "患者自行诊断为'冠心病'，但入院后未完成心电图、心肌酶谱等基本检查"
   建议: 建议补充心电图、心肌酶谱等检查明确诊断依据

 【用药与诊断匹配】 ⚠️ MEDIUM  (置信度: 85%)
   位置: 长期医嘱部分
   原文: "使用阿司匹林联合华法林抗凝治疗"
   建议: 两药联用增加出血风险，建议复核凝血功能并评估用药必要性
```

### HTML 报告

HTML 报告包含交互式图表，可在浏览器中打开：

```bash
# 生成 HTML 报告
emr-pre-defense inspect data/sample_internal_medicine.txt --output html -o report.html

# 打开查看
start report.html  # Windows
open report.html   # macOS
```

HTML 报告特点：
- 风险分布饼图（SVG 矢量图）
- 各维度质疑数量条形图
- 可折叠质疑卡片
- 原文高亮标注
- 响应式设计，支持移动端
- 暗黑模式自动切换

### JSON 输出示例

```json
{
  "total_issues": 10,
  "risk_distribution": {
    "high": 2,
    "medium": 5,
    "low": 3
  },
  "dimension_summary": {
    "诊断依据充分性": 3,
    "用药与诊断匹配": 2,
    "病程记录及时性": 2,
    "异常结果处理": 1,
    "知情同意完备": 1,
    "检查检验关联": 1
  },
  "issues": [
    {
      "dimension": "诊断依据充分性",
      "risk_level": "high",
      "confidence": 0.92,
      "location": "入院诊断部分，第3段",
      "quote": "患者自行诊断为'冠心病'，但入院后未完成心电图、心肌酶谱等基本检查",
      "suggestion": "建议补充心电图、心肌酶谱等检查明确诊断依据"
    }
  ],
  "metadata": {
    "model": "gpt-4o",
    "engine": "llm",
    "cache_hit": false,
    "processing_time_ms": 1234
  }
}
```

## 致谢

本项目受以下开源项目和研究启发：

- [OpenAI API](https://platform.openai.com/) - LLM 接口支持
- [Anthropic Claude](https://www.anthropic.com/) - Claude 模型支持
- [Click](https://click.palletsprojects.com/) - CLI 框架
- [Rich](https://github.com/Textualize/rich) - 终端美化输出
- [FastAPI](https://fastapi.tiangolo.com/) - Web 服务框架

病历质控理念参考：《病历书写基本规范》（2010年版）、《医疗机构病历管理规定》

## 许可证

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
