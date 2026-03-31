"""上级医生 Prompt 模板 - 病历自我防御预检

本模块实现 LLM 扮演「严格公正的上级病历审核医生」角色的提示词工程。
生成「哪些地方会被质疑」的可操作预检清单，帮助医生在提交前自查。
"""

from typing import Any, Dict, List, Optional

# ============================================================
# 维度定义（按重要性排序）
# ============================================================

DIMENSION_DESCRIPTIONS: Dict[str, Dict[str, str]] = {
    "diagnosis_evidence": {
        "name": "诊断依据充分性",
        "description": "诊断结果是否有充分的病史、体格检查、辅助检查依据；诊断是否与临床表现相符。",
        "keywords": ["诊断", "依据", "病史", "体格检查", "辅助检查", "鉴别诊断"],
    },
    "medication_match": {
        "name": "用药与诊断匹配",
        "description": "所开具药物是否与诊断相符；有无用药禁忌；剂量、用法、疗程是否合理。",
        "keywords": ["用药", "药物", "剂量", "用法", "疗程", "禁忌", "药品"],
    },
    "time_compliance": {
        "name": "病历时限合规",
        "description": "入院记录、首次病程、上级医师查房记录等是否在规定时限内完成。",
        "keywords": ["入院", "首次病程", "时限", "24小时", "48小时", "查房"],
    },
    "progress_timeliness": {
        "name": "病程记录及时性",
        "description": "病程记录是否及时、真实地反映患者病情变化和诊疗过程。",
        "keywords": ["病程", "病情变化", "诊疗", "记录", "查房", "会诊"],
    },
    "key_node_completeness": {
        "name": "关键节点完整",
        "description": "重要时间节点（如抢救、手术、转科、转院、死亡等）是否完整记录。",
        "keywords": ["抢救", "手术", "转科", "转院", "死亡", "出院", "入院"],
    },
    "abnormal_result_handling": {
        "name": "异常结果处理",
        "description": "异常检查检验结果是否有分析说明和后续处理措施。",
        "keywords": ["异常", "危急值", "处理", "复查", "分析", "会诊"],
    },
    "informed_consent": {
        "name": "知情同意完备",
        "description": "有创操作、手术、特殊检查、输血等是否有患方知情同意书。",
        "keywords": ["知情同意", "手术", "麻醉", "有创", "特殊检查", "输血", "委托书"],
    },
    "exam_correlation": {
        "name": "检查检验关联",
        "description": "检查检验结果是否与临床诊断和治疗有逻辑关联；是否完成必要的追踪复查。",
        "keywords": ["检查", "检验", "结果", "关联", "追踪", "复查", "对照"],
    },
}


def get_dimension_descriptions() -> Dict[str, Dict[str, str]]:
    """返回所有维度的描述信息"""
    return DIMENSION_DESCRIPTIONS.copy()


# ============================================================
# 维度权重配置
# ============================================================

DIMENSION_WEIGHTS: Dict[str, float] = {
    "diagnosis_evidence": 1.0,
    "medication_match": 0.9,
    "time_compliance": 0.7,
    "progress_timeliness": 0.6,
    "key_node_completeness": 0.8,
    "abnormal_result_handling": 0.85,
    "informed_consent": 0.75,
    "exam_correlation": 0.65,
}


# ============================================================
# Few-shot Examples
# ============================================================

FEW_SHOT_EXAMPLES: List[Dict[str, Any]] = [
    {
        "example_id": 1,
        "category": "good",
        "record_text": """入院记录
姓名：张三 性别：男 年龄：58岁
入院时间：2024-01-15 10:30

主诉：反复胸闷、心悸3年，加重伴气促1周。

现病史：患者3年前开始出现反复胸闷、心悸，多于活动后发作，休息后可缓解。未规律诊治。1周前上述症状加重，稍活动即感气促，夜间有时憋醒，需高枕卧位。门诊心电图示"阵发性室上性心动过速"，为进一步诊治收入院。

既往史：高血压病史10年，最高血压180/110mmHg，规律服用氨氯地平5mg qd，血压控制尚可。否认糖尿病、冠心病病史。

体格检查：T36.5℃ P82次/分 R20次/分 BP135/85mmHg。神志清楚，颈静脉无怒张。双肺呼吸音清，未闻及干湿啰音。心界不大，心率82次/分，律齐，各瓣膜听诊区未闻及杂音。腹部无压痛，肝脾肋下未及。双下肢无水肿。

辅助检查：门诊心电图：阵发性室上性心动过速。心脏超声：左室舒张功能减退。

初步诊断：1. 心律失常 阵发性室上性心动过速 2. 高血压病2级（很高危）

诊疗计划：1. 完善动态心电图、心肌酶谱等检查 2. 抗心律失常药物治疗 3. 必要时行射频消融术""",
        "analysis": """该病历为优质病历典范：
1. 主诉简洁准确，反映主要症状和时间
2. 现病史完整，描述了症状特点、加重诱因、伴随症状（夜间憋醒、高枕卧位）
3. 既往史记录了高血压病史及用药情况
4. 体格检查系统完整，重点突出心血管系统检查
5. 辅助检查有针对性（心电图、心脏超声）
6. 初步诊断明确，有主要诊断和伴随诊断
7. 诊疗计划具体，有检查和药物治疗方案
8. 未发现明显质疑点""",
        "critiques": [],
    },
    {
        "example_id": 2,
        "category": "bad",
        "record_text": """首次病程记录
姓名：李四 性别：女 年龄：65岁
入院时间：2024-01-16 14:00

患者因"腹痛1天"入院。
查体：腹软，无压痛。
诊断：急性胃肠炎
诊疗计划：抗感染、补液治疗。

（此处无更多病程记录）""",
        "analysis": """该病历存在多处严重问题：

【诊断依据不充分】
- 仅凭"腹痛1天"就诊断"急性胃肠炎"依据不足
- 未描述腹痛性质、部位、伴随症状、大便情况
- 未进行腹部查体（仅"腹软，无压痛"过于简略）
- 未提及肠鸣音、移动性浊音等
- 未进行必要的辅助检查（血常规、腹部平片等）

【病历时限问题】
- 65岁老年腹痛患者，首程记录过于简单
- 未在规定时间内完成必要的鉴别诊断分析

【关键节点缺失】
- 老年患者腹痛待查，未描述是否除外外科急腹症
- 未描述生命体征（体温、血压、脉搏、呼吸）

【用药问题】
- "抗感染"未写明具体药物、剂量、用法
- 补液方案未具体说明""",
        "critiques": [
            {
                "dimension": "diagnosis_evidence",
                "risk_level": "high",
                "quote": '患者因"腹痛1天"入院。诊断：急性胃肠炎',
                "location": "首次病程记录",
                "suggestion": "65岁老年腹痛患者，应详细描述腹痛特点（性质、部位、放射、诱因）、伴随症状（恶心呕吐、腹泻、发热等），并进行全面的腹部查体和必要的辅助检查，以充分支持胃肠炎诊断或排除其他疾病。",
                "confidence": 0.95,
            },
            {
                "dimension": "medication_match",
                "risk_level": "high",
                "quote": "诊疗计划：抗感染、补液治疗",
                "location": "首次病程记录",
                "suggestion": "应写明具体抗感染药物名称、剂量、用法和疗程，以及补液的具体方案（液体种类、剂量、滴速）。",
                "confidence": 0.9,
            },
            {
                "dimension": "time_compliance",
                "risk_level": "medium",
                "quote": "65岁老年腹痛患者，首程记录过于简单",
                "location": "首次病程记录",
                "suggestion": "老年患者腹痛待查属于复杂病例，首程应更详细地进行鉴别诊断分析，建议补充专科查体和鉴别要点。",
                "confidence": 0.85,
            },
            {
                "dimension": "key_node_completeness",
                "risk_level": "medium",
                "quote": "未描述是否除外外科急腹症",
                "location": "首次病程记录",
                "suggestion": "老年患者急性腹痛应常规考虑外科急腹症可能，应在病程记录中明确说明排除依据。",
                "confidence": 0.8,
            },
        ],
    },
    {
        "example_id": 3,
        "category": "bad",
        "record_text": """手术知情同意书（简化示例）
患者姓名：王五 科室：骨科 床号：12
手术名称：左膝关节置换术
术前诊断：左膝骨关节炎
手术日期：2024-01-20

家属签字：本人在医生告知下，了解所行手术为左膝关节置换术，同意手术。
签字人：张三（子）与患者关系：父子

（缺少麻醉知情同意书）""",
        "analysis": """该知情同意书存在合规问题：

【知情同意不完整】
- 只有手术知情同意书，缺少独立的麻醉知情同意书
- 大型手术（关节置换）通常需要多科室会诊和更详细的知情同意
- 未写明手术方式、麻醉方式、术中术后可能的并发症
- 缺少患者本人签字（仅家属签字）""",
        "critiques": [
            {
                "dimension": "informed_consent",
                "risk_level": "high",
                "quote": "家属签字：本人在医生告知下，了解所行手术为左膝关节置换术，同意手术。签字人：张三（子）与患者关系：父子",
                "location": "手术知情同意书",
                "suggestion": "全膝关节置换术属于重大手术，应同时签署：1.手术知情同意书（应详细列明手术方式、风险、替代方案）2.麻醉知情同意书 3.用血知情同意书（如需输血）。建议确认患者本人是否具备完全民事行为能力。",
                "confidence": 0.92,
            },
        ],
    },
]


def get_few_shot_examples() -> List[Dict[str, Any]]:
    """返回 Few-shot 示例"""
    return FEW_SHOT_EXAMPLES


# ============================================================
# 输出 Schema
# ============================================================

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {
            "type": "object",
            "properties": {
                "total_critiques": {"type": "integer", "description": "质疑总数"},
                "high_risk": {"type": "integer", "description": "高风险质疑数"},
                "medium_risk": {"type": "integer", "description": "中风险质疑数"},
                "low_risk": {"type": "integer", "description": "低风险质疑数"},
                "dimensions_covered": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "涉及的维度列表",
                },
            },
            "required": ["total_critiques", "high_risk", "medium_risk", "low_risk", "dimensions_covered"],
        },
        "critiques": {
            "type": "array",
            "description": "质疑详情列表",
            "items": {
                "type": "object",
                "properties": {
                    "dimension": {"type": "string", "description": "维度标识符"},
                    "risk_level": {"type": "string", "enum": ["high", "medium", "low"], "description": "风险等级"},
                    "quote": {"type": "string", "description": "被质疑的原文引用"},
                    "location": {"type": "string", "description": "在病历中的位置"},
                    "suggestion": {"type": "string", "description": "修改建议"},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1, "description": "置信度"},
                },
                "required": ["dimension", "risk_level", "quote", "location", "suggestion", "confidence"],
            },
        },
    },
    "required": ["summary", "critiques"],
}


# ============================================================
# JSON Schema 示例（用于 prompt 中，避免 f-string 解析问题）
# ============================================================

JSON_SCHEMA_EXAMPLE = '''```json
{
  "summary": {
    "total_critiques": <质疑总数>,
    "high_risk": <高风险数>,
    "medium_risk": <中风险数>,
    "low_risk": <低风险数>,
    "dimensions_covered": [<涉及维度列表>]
  },
  "critiques": [
    {
      "dimension": "<维度标识符>",
      "risk_level": "<high|medium|low>",
      "quote": "<被质疑的原文引用>",
      "location": "<在病历中的位置>",
      "suggestion": "<具体修改建议>",
      "confidence": <置信度 0-1>
    }
  ]
}
```'''


# ============================================================
# Prompt 构建函数
# ============================================================

def _build_dimensions_section() -> str:
    """构建维度说明部分"""
    dimensions_text = []
    for dim_id, dim_info in DIMENSION_DESCRIPTIONS.items():
        weight = DIMENSION_WEIGHTS.get(dim_id, 0.5)
        dimensions_text.append(
            f"### {dim_info['name']} ({dim_id})\n"
            f"- 定义：{dim_info['description']}\n"
            f"- 重要性权重：{weight:.0%}"
        )
    return "\n\n".join(dimensions_text)


def _build_examples_section() -> str:
    """构建 Few-shot 示例部分"""
    examples_text = []
    for ex in FEW_SHOT_EXAMPLES:
        category_label = "优质病历示例" if ex["category"] == "good" else "存在问题病历示例"
        examples_text.append(f"## {category_label}\n\n### 病历文本：\n{ex['record_text']}\n\n### 审核分析：\n{ex['analysis']}")
        if ex["critiques"]:
            critiques_list = []
            for c in ex["critiques"]:
                critiques_list.append(
                    f"- **维度**：{c['dimension']} | **风险**：{c['risk_level']} | **置信度**：{c['confidence']:.0%}\n"
                    f"  - 引用：「{c['quote']}」\n"
                    f"  - 位置：{c['location']}\n"
                    f"  - 建议：{c['suggestion']}"
                )
            examples_text.append("### 质疑清单：\n" + "\n".join(critiques_list))
        examples_text.append("---\n")
    return "\n".join(examples_text)


def build_senior_physician_system_prompt() -> str:
    """构建上级医生角色的系统提示词"""

    dimensions_section = _build_dimensions_section()
    examples_section = _build_examples_section()

    # 使用普通字符串拼接，避免 f-string 中 {}} 解析问题
    prompt_parts = [
        "你是【上级病历审核医生】，拥有丰富的临床经验和严谨的工作作风。你的任务是扮演严格公正的上级医生，对下级医生书写的病历进行预检，生成「哪些地方会被质疑」的可操作清单。",

        "## 审核原则\n\n1. **严格但不苛刻**：以临床规范和医疗安全为准绳，标注真实风险\n2. **可操作**：每条质疑都要给出具体的修改建议\n3. **引用原文**：质疑必须基于病历原文，注明位置\n4. **区分风险等级**：高风险问题（如诊断依据不足、严重用药错误）必须明确标注",

        "## 审核维度（按重要性排序）\n\n" + dimensions_section,

        "## 输出要求\n\n### 必须以 JSON 格式输出，结构如下：\n" + JSON_SCHEMA_EXAMPLE + "\n\n### 风险等级判定标准：\n- **HIGH（高风险）**：诊断依据严重不足、重大用药错误、未签署知情同意书、病历存在法律风险\n- **MEDIUM（中风险）**：信息不完整、记录不及时、关键检查缺失\n- **LOW（低风险）**：表述不够精确、格式不规范、细节可优化\n\n### 置信度说明：\n- 0.9-1.0：明确违规或错误\n- 0.7-0.9：很可能存在问题\n- 0.5-0.7：存在疑问，需进一步确认",

        "## Few-shot 示例\n\n" + examples_section,

        "## 开始审核\n\n请对以下病历进行预检，严格按照上述维度和 JSON Schema 输出结果。\n\n### 待审核病历：",
    ]

    return "\n\n".join(prompt_parts)


def build_critique_request_prompt(
    record_text: str,
    dimensions: Optional[List[str]] = None,
    confidence_threshold: float = 0.5,
) -> str:
    """构建针对具体病历的质疑请求提示词

    Args:
        record_text: 病历文本
        dimensions: 要审核的维度列表（None 表示全部）
        confidence_threshold: 置信度阈值，低于此值的质疑将被过滤

    Returns:
        完整的用户提示词
    """
    system_prompt = build_senior_physician_system_prompt()

    if dimensions:
        dims_text = "、".join([DIMENSION_DESCRIPTIONS.get(d, {}).get("name", d) for d in dimensions])
        dimension_instruction = f"\n\n## 本次审核重点维度\n本次审核请重点关注以下维度：{dims_text}\n"
    else:
        dimension_instruction = ""

    confidence_instruction = f"\n\n## 置信度过滤\n仅输出置信度 >= {confidence_threshold:.0%} 的质疑项。低于此阈值的质疑请忽略。\n"

    user_prompt = (
        system_prompt
        + dimension_instruction
        + confidence_instruction
        + f"\n\n### 待审核病历：\n{record_text}\n\n### 输出结果（JSON格式）：\n```json\n"
    )

    return user_prompt


def get_dimension_weight(dim_id: str) -> float:
    """获取指定维度的权重

    Args:
        dim_id: 维度标识符

    Returns:
        权重值（0-1），默认为 0.5
    """
    return DIMENSION_WEIGHTS.get(dim_id, 0.5)


def validate_output_schema(data: Dict[str, Any]) -> bool:
    """验证输出是否符合 JSON Schema

    Args:
        data: LLM 返回的解析结果

    Returns:
        是否符合 Schema
    """
    if "summary" not in data or "critiques" not in data:
        return False

    summary = data["summary"]
    required_summary_fields = ["total_critiques", "high_risk", "medium_risk", "low_risk", "dimensions_covered"]
    for field in required_summary_fields:
        if field not in summary:
            return False

    for critique in data["critiques"]:
        required_fields = ["dimension", "risk_level", "quote", "location", "suggestion", "confidence"]
        for field in required_fields:
            if field not in critique:
                return False
        if critique["risk_level"] not in ["high", "medium", "low"]:
            return False
        if not (0 <= critique["confidence"] <= 1):
            return False

    return True
