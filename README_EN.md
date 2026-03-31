# EMR Pre-Defense Inspector

## Project Overview

EMR Pre-Defense Inspector (病历自我防御预检器) is a large language model-based medical record quality assistance tool. After inputting medical record text, the system acts as a "senior physician" to generate an actionable pre-inspection checklist of "areas that may be questioned," helping doctors complete self-review and correction before submission.

## Core Features

- **Multi-Dimensional Question Generation**: Comprehensive review across dimensions such as diagnostic evidence sufficiency, medication matching, record timeliness, progress notes, abnormal result handling, informed consent, and examination correlations
- **Structured Report Output**: Supports JSON, Markdown, terminal color output, and HTML visual reports
- **Fallback Rule Engine**: When LLM is unavailable, automatically switches to a local rule engine to generate degraded reports
- **Batch Processing**: Supports batch processing of multiple medical records with summary statistics
- **Result Caching**: Local caching based on medical record text hash with 24-hour TTL to avoid repeated API calls
- **Interactive Mode**: Supports pasting medical record text section by section with real-time streaming display of question results

## Tech Stack

- **Core Framework**: Python 3.10+
- **LLM Interface**: OpenAI GPT-4o / Anthropic Claude 3.5 Sonnet
- **CLI Framework**: Click
- **Terminal Output**: Rich
- **Template Engine**: Jinja2
- **Web Service**: FastAPI + Uvicorn
- **Testing**: Pytest + pytest-asyncio

## Directory Structure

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

## Quick Start

### Installation

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env and fill in the API Key
```

### Sample Data

The project provides 4 de-identified sample medical records in the `data/` directory, covering different departments and common defect scenarios:

| File | Department | Subject | Preset Defect Dimensions |
|------|------------|---------|--------------------------|
| `sample_internal_medicine.txt` | Cardiology | Suspected Coronary Heart Disease | Medication conflict, missing progress notes, insufficient diagnostic evidence |
| `sample_surgery.txt` | General Surgery | Laparoscopic Cholecystectomy | Missing informed consent, missing postoperative records |
| `sample_obstetrics.txt` | Obstetrics | Breech Delivery | Sparse postpartum records, missing neonatal screening |
| `sample_emergency.txt` | Emergency | Acute Pancreatitis Rescue | Abnormal results not reviewed, missing rescue informed consent |

```bash
# List sample data
ls data/

# Test with sample medical record
emr-pre-defense inspect data/sample_internal_medicine.txt

# Batch test all samples
emr-pre-defense batch data/ --pattern "*.txt"

# Use JSON format for batch input
emr-pre-defense inspect --input-json data/sample_records.json
```

> **Disclaimer**: Sample medical records are de-identified simulated data for testing purposes only. Please do not correlate with real cases.

### CLI Usage

```bash
# Single medical record inspection
emr-pre-defense inspect data/sample_internal_medicine.txt

# Specify output format
emr-pre-defense inspect data/sample_internal_medicine.txt --output json

# Specify focus dimensions
emr-pre-defense inspect data/sample_internal_medicine.txt --dimensions 诊断依据充分性,用药与诊断匹配

# Generate HTML report
emr-pre-defense inspect data/sample_internal_medicine.txt --output html

# Interactive mode
emr-pre-defense --interactive

# Batch processing
emr-pre-defense batch data/ --pattern "*.txt"
```

### API Service

```bash
uvicorn src.web.app:app --reload --port 8000
```

```bash
curl -X POST http://localhost:8000/inspect \
  -H "Content-Type: application/json" \
  -d '{"text": "患者男性，65岁，因\"胸闷、胸痛2小时\"入院..."}'
```

## Question Dimension Description

| Dimension | Description |
|-----------|-------------|
| Diagnostic Evidence Sufficiency | Whether the diagnosis has sufficient clinical symptoms, signs, and auxiliary examination support |
| Medication-Diagnosis Matching | Whether medications match the diagnosis and condition |
| Record Timeliness Compliance | Whether admission/discharge records and surgical records are completed within prescribed time limits |
| Progress Note Timeliness | Whether progress notes are timely and continuous |
| Key Node Completeness | Whether important nodes such as examinations, surgeries, and consultations are recorded |
| Abnormal Result Handling | Whether abnormal test/examination results have analysis and handling records |
| Informed Consent Completeness | Whether surgeries, procedures, and special examinations have informed consent forms |
| Examination-Correlation | Whether test/examination results match clinical decisions |

## Output Example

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
      "dimension": "Diagnostic Evidence Sufficiency",
      "risk_level": "high",
      "confidence": 0.92,
      "location": "Admission diagnosis section, paragraph 3",
      "quote": "Patient self-diagnosed as 'coronary heart disease,' but ECG and myocardial enzyme tests were not completed after admission",
      "suggestion": "Recommend supplementing ECG and myocardial enzyme tests to clarify diagnostic evidence"
    }
  ]
}
```

## Configuration

### Environment Variables (.env)

```bash
# LLM API Configuration
OPENAI_API_KEY=sk-xxx        # OpenAI API Key
ANTHROPIC_API_KEY=sk-ant-xxx # Anthropic API Key
MODEL_NAME=gpt-4o            # Default model
API_BASE_URL=https://api.openai.com/v1  # API endpoint

# Web Service Configuration
HOST=0.0.0.0
PORT=8000
```

## Advanced Usage

### Custom Question Dimensions

```bash
# Focus only on specific dimensions
emr-pre-defense inspect input.txt --dimensions 诊断依据,用药与诊断匹配

# Set confidence threshold
emr-pre-defense inspect input.txt --confidence-threshold 0.8

# Combined usage
emr-pre-defense inspect input.txt --dimensions 诊断依据,病程记录 --output json
```

### Custom Prompt

System prompts can be customized via environment variables:

```bash
# Use custom prompt template
export SENIOR_PHYSICIAN_PROMPT="You are a strict medical record review expert..."

emr-pre-defense inspect input.txt
```

Advanced users can edit the prompt template in `src/prompts/senior_physician_prompt.py` to add institution-specific review rules.

### Multi-API Key Management

When shared among teams, it is recommended to manage API keys via `.env` file:

```bash
# Create production environment configuration
cp .env.example .env.prod

# Edit .env.prod with actual Keys
vim .env.prod

# Run with specified configuration
EMR_ENV=.env.prod emr-pre-defense inspect input.txt
```

Supports configuring multiple API keys for round-robin use to reduce single-key rate limiting risk:

```bash
# Configure multiple keys in .env
OPENAI_API_KEY_1=sk-xxx-1
OPENAI_API_KEY_2=sk-xxx-2
ANTHROPIC_API_KEY=sk-ant-xxx

# System will automatically load balance
```

### Using the Fallback Rule Engine

When LLM is unavailable or fast scanning is needed, use the local rule engine:

```bash
# Force use of rule engine (no LLM calls)
emr-pre-defense inspect input.txt --engine rule

# Auto mode: automatically switch to rule engine when LLM is unavailable
emr-pre-defense inspect input.txt --engine auto
```

The rule engine supports the following detection rules:

| Rule Type | Detection Content |
|-----------|-------------------|
| Missing Diagnostic Evidence | Diagnosis does not match examination results |
| Abnormal Medication Dosage | Overdose or配伍禁忌 |
| Progress Note Timeout | No record beyond prescribed time limit |
| Missing Informed Consent | Surgery/procedure without consent form record |

### Clearing Cache

```bash
# Clear all cache
emr-pre-defense clear-cache

# Clear cache older than 7 days
emr-pre-defense clear-cache --older-than 7

# View cache status
emr-pre-defense clear-cache --status
```

### Interactive Mode Tips

```bash
# Start interactive mode
emr-pre-defense --interactive

# In interactive mode:
# - Paste medical record text (auto-analysis when >100 characters)
# - Enter "dims" to view available dimensions
# - Enter "quit" or Ctrl+C to exit
# - Option to save history on exit
```

### Batch Processing Advanced

```bash
# Parallel processing (control concurrency)
emr-pre-defense batch data/ --pattern "*.txt" --parallel 4

# Generate summary report to specified directory
emr-pre-defense batch data/ --pattern "*.txt" --output-dir reports/

# Only show high-risk issues
emr-pre-defense batch data/ --pattern "*.txt" --min-risk high
```

## FAQ

**Q: How to handle LLM hallucination issues?**
A: The system has built-in confidence scoring; questions below the threshold are tagged as "low confidence" for manual review. A fallback rule engine is also provided as an alternative.

**Q: Does it support local models?**
A: Yes, supports configuring local LLM services (e.g., Ollama) via `API_BASE_URL`.

```bash
# Configure to use local Ollama
export API_BASE_URL=http://localhost:11434/v1
export MODEL_NAME=llama3
```

**Q: How to handle limitations of the fallback rule engine?**
A: The rule engine is suitable for fast scanning and offline environments but cannot cover all question dimensions. It is recommended to use the rule engine as a "pre-screening" tool, then use the LLM engine for in-depth analysis when suspected issues are found.

**Q: What to do when cache expires?**
A: Cache expires by default after 24 hours. Use `emr-pre-defense clear-cache` to manually clear, or use `--no-cache` to skip cache and analyze directly.

**Q: How to avoid API rate limiting during batch processing?**
A: Use the `--parallel` parameter to control concurrency (default 2), or configure multiple API Keys for load balancing.

**Q: How to enable authentication in the Web service?**
A: API Key authentication can be added via middleware in `src/web/app.py`, or basic authentication can be configured via Nginx reverse proxy.

## Output Examples

### Terminal Color Output

```
$ emr-pre-defense inspect data/sample_internal_medicine.txt

 Medical Record Self-Defense Pre-Inspection Report
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Risk Distribution
 ● HIGH   ████  2
 ● MEDIUM ████████████  5
 ● LOW    ████  3

 Question Checklist
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 【Diagnostic Evidence Sufficiency】 ⚠️ HIGH  (Confidence: 92%)
   Location: Admission diagnosis section, paragraph 3
   Quote: "Patient self-diagnosed as 'coronary heart disease,' but ECG and myocardial enzyme tests were not completed after admission"
   Suggestion: Recommend supplementing ECG and myocardial enzyme tests to clarify diagnostic evidence

 【Medication-Diagnosis Matching】 ⚠️ MEDIUM  (Confidence: 85%)
   Location: Standing orders section
   Quote: "Using aspirin combined with warfarin for anticoagulation therapy"
   Suggestion: Combination increases bleeding risk, recommend rechecking coagulation function and evaluating medication necessity
```

### HTML Report

HTML reports include interactive charts and can be opened in a browser:

```bash
# Generate HTML report
emr-pre-defense inspect data/sample_internal_medicine.txt --output html -o report.html

# Open to view
start report.html  # Windows
open report.html   # macOS
```

HTML report features:
- Risk distribution pie chart (SVG vector)
- Bar chart of question counts by dimension
- Collapsible question cards
- Original text highlighting
- Responsive design, mobile support
- Dark mode auto-switch

### JSON Output Example

```json
{
  "total_issues": 10,
  "risk_distribution": {
    "high": 2,
    "medium": 5,
    "low": 3
  },
  "dimension_summary": {
    "Diagnostic Evidence Sufficiency": 3,
    "Medication-Diagnosis Matching": 2,
    "Progress Note Timeliness": 2,
    "Abnormal Result Handling": 1,
    "Informed Consent Completeness": 1,
    "Examination-Correlation": 1
  },
  "issues": [
    {
      "dimension": "Diagnostic Evidence Sufficiency",
      "risk_level": "high",
      "confidence": 0.92,
      "location": "Admission diagnosis section, paragraph 3",
      "quote": "Patient self-diagnosed as 'coronary heart disease,' but ECG and myocardial enzyme tests were not completed after admission",
      "suggestion": "Recommend supplementing ECG and myocardial enzyme tests to clarify diagnostic evidence"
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

## Acknowledgments

This project is inspired by the following open source projects and research:

- [OpenAI API](https://platform.openai.com/) - LLM interface support
- [Anthropic Claude](https://www.anthropic.com/) - Claude model support
- [Click](https://click.palletsprojects.com/) - CLI framework
- [Rich](https://github.com/Textualize/rich) - Terminal beautification output
- [FastAPI](https://fastapi.tiangolo.com/) - Web service framework

Medical record quality control concepts reference: "Basic Standards for Medical Record Writing" (2010 Edition), "Regulations on Medical Record Management in Medical Institutions"

## License

MIT License
