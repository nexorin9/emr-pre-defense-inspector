"""Tests for senior physician prompt module"""
import pytest
from src.prompts.senior_physician_prompt import (
    build_senior_physician_system_prompt,
    build_critique_request_prompt,
    get_dimension_descriptions,
    get_few_shot_examples,
    get_dimension_weight,
    validate_output_schema,
    DIMENSION_DESCRIPTIONS,
    DIMENSION_WEIGHTS,
    OUTPUT_SCHEMA,
)


class TestDimensionDescriptions:
    """Test dimension descriptions"""

    def test_get_dimension_descriptions_returns_dict(self):
        """Test that get_dimension_descriptions returns a dictionary"""
        result = get_dimension_descriptions()
        assert isinstance(result, dict)
        assert len(result) == 8

    def test_all_dimensions_have_required_fields(self):
        """Test all dimensions have name, description, keywords"""
        for dim_id, dim_info in DIMENSION_DESCRIPTIONS.items():
            assert "name" in dim_info
            assert "description" in dim_info
            assert "keywords" in dim_info
            assert isinstance(dim_info["keywords"], list)

    def test_dimension_ids_are_valid(self):
        """Test all dimension IDs are defined in the enum"""
        expected_dimensions = {
            "diagnosis_evidence",
            "medication_match",
            "time_compliance",
            "progress_timeliness",
            "key_node_completeness",
            "abnormal_result_handling",
            "informed_consent",
            "exam_correlation",
        }
        assert set(DIMENSION_DESCRIPTIONS.keys()) == expected_dimensions


class TestDimensionWeights:
    """Test dimension weights"""

    def test_all_dimensions_have_weights(self):
        """Test all dimensions have weights"""
        for dim_id in DIMENSION_DESCRIPTIONS:
            assert dim_id in DIMENSION_WEIGHTS

    def test_weights_are_in_valid_range(self):
        """Test weights are between 0 and 1"""
        for weight in DIMENSION_WEIGHTS.values():
            assert 0 <= weight <= 1

    def test_diagnosis_has_highest_weight(self):
        """Test diagnosis_evidence has the highest weight"""
        assert DIMENSION_WEIGHTS["diagnosis_evidence"] == 1.0
        # It should be >= all other weights
        for dim_id, weight in DIMENSION_WEIGHTS.items():
            if dim_id != "diagnosis_evidence":
                assert DIMENSION_WEIGHTS["diagnosis_evidence"] >= weight

    def test_get_dimension_weight(self):
        """Test get_dimension_weight function"""
        assert get_dimension_weight("diagnosis_evidence") == 1.0
        assert get_dimension_weight("medication_match") == 0.9
        assert get_dimension_weight("nonexistent") == 0.5  # default


class TestFewShotExamples:
    """Test few-shot examples"""

    def test_get_few_shot_examples_returns_list(self):
        """Test get_few_shot_examples returns a list"""
        result = get_few_shot_examples()
        assert isinstance(result, list)
        assert len(result) >= 2

    def test_examples_have_required_fields(self):
        """Test examples have required fields"""
        for example in get_few_shot_examples():
            assert "example_id" in example
            assert "category" in example
            assert "record_text" in example
            assert "analysis" in example
            assert "critiques" in example

    def test_examples_have_valid_categories(self):
        """Test examples have valid categories"""
        for example in get_few_shot_examples():
            assert example["category"] in ["good", "bad"]

    def test_bad_examples_have_critiques(self):
        """Test that bad examples have critiques"""
        for example in get_few_shot_examples():
            if example["category"] == "bad":
                assert len(example["critiques"]) > 0

    def test_good_examples_have_empty_critiques(self):
        """Test that good examples have empty critiques"""
        for example in get_few_shot_examples():
            if example["category"] == "good":
                assert len(example["critiques"]) == 0

    def test_critiques_have_required_fields(self):
        """Test critiques have required fields"""
        for example in get_few_shot_examples():
            for critique in example["critiques"]:
                assert "dimension" in critique
                assert "risk_level" in critique
                assert "quote" in critique
                assert "location" in critique
                assert "suggestion" in critique
                assert "confidence" in critique


class TestOutputSchema:
    """Test output schema"""

    def test_output_schema_exists(self):
        """Test OUTPUT_SCHEMA is defined"""
        assert OUTPUT_SCHEMA is not None
        assert isinstance(OUTPUT_SCHEMA, dict)

    def test_output_schema_has_required_fields(self):
        """Test output schema has required top-level fields"""
        assert "type" in OUTPUT_SCHEMA
        assert "properties" in OUTPUT_SCHEMA
        assert "required" in OUTPUT_SCHEMA
        assert "summary" in OUTPUT_SCHEMA["properties"]
        assert "critiques" in OUTPUT_SCHEMA["properties"]

    def test_summary_fields(self):
        """Test summary object has required fields"""
        summary_props = OUTPUT_SCHEMA["properties"]["summary"]["properties"]
        assert "total_critiques" in summary_props
        assert "high_risk" in summary_props
        assert "medium_risk" in summary_props
        assert "low_risk" in summary_props
        assert "dimensions_covered" in summary_props

    def test_critique_fields(self):
        """Test critique item has required fields"""
        critique_props = OUTPUT_SCHEMA["properties"]["critiques"]["items"]["properties"]
        assert "dimension" in critique_props
        assert "risk_level" in critique_props
        assert "quote" in critique_props
        assert "location" in critique_props
        assert "suggestion" in critique_props
        assert "confidence" in critique_props


class TestPromptGeneration:
    """Test prompt generation functions"""

    def test_build_system_prompt_returns_string(self):
        """Test build_senior_physician_system_prompt returns a string"""
        result = build_senior_physician_system_prompt()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_system_prompt_contains_dimensions(self):
        """Test system prompt contains all dimensions"""
        prompt = build_senior_physician_system_prompt()
        for dim_id, dim_info in DIMENSION_DESCRIPTIONS.items():
            assert dim_info["name"] in prompt
            assert dim_id in prompt

    def test_system_prompt_contains_output_format(self):
        """Test system prompt contains JSON output format"""
        prompt = build_senior_physician_system_prompt()
        assert "JSON" in prompt
        assert "summary" in prompt
        assert "critiques" in prompt

    def test_system_prompt_contains_risk_levels(self):
        """Test system prompt defines risk levels"""
        prompt = build_senior_physician_system_prompt()
        assert "HIGH" in prompt
        assert "MEDIUM" in prompt
        assert "LOW" in prompt

    def test_system_prompt_contains_few_shot_examples(self):
        """Test system prompt contains few-shot examples"""
        prompt = build_senior_physician_system_prompt()
        assert "优质病历示例" in prompt or "good" in prompt.lower()
        assert "存在问题病历示例" in prompt or "bad" in prompt.lower()

    def test_build_critique_request_prompt(self):
        """Test build_critique_request_prompt function"""
        record_text = "这是测试病历文本"
        result = build_critique_request_prompt(record_text)
        assert isinstance(result, str)
        assert record_text in result

    def test_build_critique_request_prompt_with_dimensions(self):
        """Test build_critique_request_prompt with specific dimensions"""
        record_text = "这是测试病历文本"
        dimensions = ["diagnosis_evidence", "medication_match"]
        result = build_critique_request_prompt(record_text, dimensions=dimensions)
        assert "诊断依据充分性" in result
        assert "用药与诊断匹配" in result

    def test_build_critique_request_prompt_with_confidence_threshold(self):
        """Test build_critique_request_prompt with confidence threshold"""
        record_text = "这是测试病历文本"
        threshold = 0.7
        result = build_critique_request_prompt(record_text, confidence_threshold=threshold)
        assert "70%" in result or "0.7" in result


class TestValidateOutputSchema:
    """Test output schema validation"""

    def test_validate_valid_output(self):
        """Test validation of valid output"""
        valid_data = {
            "summary": {
                "total_critiques": 2,
                "high_risk": 1,
                "medium_risk": 1,
                "low_risk": 0,
                "dimensions_covered": ["diagnosis_evidence", "medication_match"],
            },
            "critiques": [
                {
                    "dimension": "diagnosis_evidence",
                    "risk_level": "high",
                    "quote": "诊断：急性胃肠炎",
                    "location": "首次病程",
                    "suggestion": "补充诊断依据",
                    "confidence": 0.9,
                },
                {
                    "dimension": "medication_match",
                    "risk_level": "medium",
                    "quote": "抗感染治疗",
                    "location": "诊疗计划",
                    "suggestion": "明确药物名称",
                    "confidence": 0.8,
                },
            ],
        }
        assert validate_output_schema(valid_data) is True

    def test_validate_missing_summary(self):
        """Test validation fails when summary is missing"""
        invalid_data = {
            "critiques": [],
        }
        assert validate_output_schema(invalid_data) is False

    def test_validate_missing_critiques(self):
        """Test validation fails when critiques is missing"""
        invalid_data = {
            "summary": {
                "total_critiques": 0,
                "high_risk": 0,
                "medium_risk": 0,
                "low_risk": 0,
                "dimensions_covered": [],
            },
        }
        assert validate_output_schema(invalid_data) is False

    def test_validate_invalid_risk_level(self):
        """Test validation fails with invalid risk level"""
        invalid_data = {
            "summary": {
                "total_critiques": 1,
                "high_risk": 0,
                "medium_risk": 0,
                "low_risk": 0,
                "dimensions_covered": [],
            },
            "critiques": [
                {
                    "dimension": "diagnosis_evidence",
                    "risk_level": "invalid",
                    "quote": "test",
                    "location": "test",
                    "suggestion": "test",
                    "confidence": 0.5,
                },
            ],
        }
        assert validate_output_schema(invalid_data) is False

    def test_validate_invalid_confidence(self):
        """Test validation fails with out-of-range confidence"""
        invalid_data = {
            "summary": {
                "total_critiques": 1,
                "high_risk": 0,
                "medium_risk": 0,
                "low_risk": 0,
                "dimensions_covered": [],
            },
            "critiques": [
                {
                    "dimension": "diagnosis_evidence",
                    "risk_level": "high",
                    "quote": "test",
                    "location": "test",
                    "suggestion": "test",
                    "confidence": 1.5,  # Invalid: > 1
                },
            ],
        }
        assert validate_output_schema(invalid_data) is False

    def test_validate_missing_critique_fields(self):
        """Test validation fails when critique is missing required fields"""
        invalid_data = {
            "summary": {
                "total_critiques": 1,
                "high_risk": 0,
                "medium_risk": 0,
                "low_risk": 0,
                "dimensions_covered": [],
            },
            "critiques": [
                {
                    "dimension": "diagnosis_evidence",
                    # Missing other fields
                },
            ],
        }
        assert validate_output_schema(invalid_data) is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
