"""Tests for LLM Client - LLM 客户端单元测试"""
import pytest
from unittest.mock import patch, MagicMock
from src.llm.base import LLMClient
from src.llm.openai_client import OpenAIClient
from src.llm.claude_client import ClaudeClient
from src.llm_factory import create_llm_client, detect_available_provider
from src.models import CritiqueResult, CritiqueItem, CritiqueSummary


class TestOpenAIClient:
    """OpenAI 客户端测试"""

    def test_init(self):
        """测试初始化"""
        client = OpenAIClient(
            model_name="gpt-4o",
            api_key="sk-test-key",
        )
        assert client.model_name == "gpt-4o"
        assert client.api_key == "sk-test-key"
        assert client.provider_name == "openai"

    def test_init_defaults(self):
        """测试默认参数"""
        client = OpenAIClient()
        assert client.model_name == "gpt-4o"
        assert client.provider_name == "openai"

    def test_supported_dimensions(self):
        """测试支持的维度"""
        client = OpenAIClient()
        dims = client.supported_dimensions
        assert "diagnosis_evidence" in dims
        assert "medication_match" in dims
        assert len(dims) == 8

    def test_health_check_no_client(self):
        """测试无客户端时的健康检查"""
        client = OpenAIClient(api_key="fake-key")
        with patch.object(client, "_get_client", return_value=None):
            assert client.health_check() is False

    def test_health_check_success(self):
        """测试健康检查成功"""
        client = OpenAIClient(api_key="sk-test-key")
        mock_client = MagicMock()
        mock_client.models.list.return_value = MagicMock()
        with patch("openai.OpenAI", return_value=mock_client):
            client._client = mock_client
            assert client.health_check() is True

    def test_emit_critique_stub(self):
        """测试降级响应"""
        client = OpenAIClient(api_key="fake-key")
        client._client = None  # 强制使用 stub
        result = client.emit_critique("测试病历文本", ["diagnosis_evidence"])
        assert "summary" in result
        assert "critiques" in result
        assert result["summary"]["total_critiques"] == 0

    def test_stub_response_contains_error_flag(self):
        """测试降级响应包含错误标志"""
        client = OpenAIClient(api_key="fake-key")
        client._client = None
        result = client.emit_critique("测试病历文本")
        assert "error" in result["summary"]
        assert "stub response" in result["summary"]["error"].lower()


class TestClaudeClient:
    """Claude 客户端测试"""

    def test_init(self):
        """测试初始化"""
        client = ClaudeClient(
            model_name="claude-sonnet-4-20250514",
            api_key="sk-ant-test-key",
        )
        assert client.model_name == "claude-sonnet-4-20250514"
        assert client.api_key == "sk-ant-test-key"
        assert client.provider_name == "anthropic"

    def test_init_defaults(self):
        """测试默认参数"""
        client = ClaudeClient()
        assert client.model_name == "claude-sonnet-4-20250514"
        assert client.provider_name == "anthropic"

    def test_supported_dimensions(self):
        """测试支持的维度"""
        client = ClaudeClient()
        dims = client.supported_dimensions
        assert "diagnosis_evidence" in dims
        assert "informed_consent" in dims
        assert len(dims) == 8

    def test_health_check_no_client(self):
        """测试无客户端时的健康检查"""
        client = ClaudeClient(api_key="fake-key")
        with patch.object(client, "_get_client", return_value=None):
            assert client.health_check() is False

    def test_health_check_success(self):
        """测试健康检查成功"""
        client = ClaudeClient(api_key="sk-ant-test-key")
        mock_client = MagicMock()
        with patch("anthropic.Anthropic", return_value=mock_client):
            client._client = mock_client
            assert client.health_check() is True


class TestLLMFactory:
    """LLM 工厂函数测试"""

    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "sk-ant-test-key"})
    def test_create_from_env_anthropic(self):
        """测试从环境变量创建 Anthropic 客户端"""
        client = create_llm_client()
        assert isinstance(client, ClaudeClient)
        assert client.provider_name == "anthropic"

    @patch.dict("os.environ", {"OPENAI_API_KEY": "sk-test-key"})
    def test_create_from_env_openai(self):
        """测试从环境变量创建 OpenAI 客户端"""
        client = create_llm_client(provider="openai")
        assert isinstance(client, OpenAIClient)
        assert client.provider_name == "openai"

    def test_create_with_explicit_provider(self):
        """测试显式指定 provider"""
        client = create_llm_client(provider="openai", api_key="sk-test-key")
        assert isinstance(client, OpenAIClient)

        client = create_llm_client(provider="anthropic", api_key="sk-ant-test")
        assert isinstance(client, ClaudeClient)

    def test_create_unsupported_provider(self):
        """测试不支持的 provider"""
        with pytest.raises(ValueError) as exc_info:
            create_llm_client(provider="unknown")
        assert "Unsupported" in str(exc_info.value)


class TestCritiqueResult:
    """CritiqueResult 数据模型测试"""

    def test_from_dict(self):
        """测试从字典创建"""
        data = {
            "summary": {
                "total_critiques": 3,
                "high_risk": 1,
                "medium_risk": 1,
                "low_risk": 1,
                "dimensions_covered": ["diagnosis_evidence", "medication_match"]
            },
            "critiques": [
                {
                    "dimension": "diagnosis_evidence",
                    "risk_level": "high",
                    "quote": "患者诉头痛",
                    "location": "入院记录",
                    "suggestion": "补充神经内科检查",
                    "confidence": 0.9
                }
            ]
        }
        result = CritiqueResult.from_dict(data)
        assert result.summary.total_critiques == 3
        assert result.summary.high_risk == 1
        assert len(result.critiques) == 1
        assert result.critiques[0].dimension == "diagnosis_evidence"

    def test_to_dict(self):
        """测试转换为字典"""
        result = CritiqueResult(
            summary=CritiqueSummary(
                total_critiques=2,
                high_risk=1,
                medium_risk=1,
                low_risk=0,
                dimensions_covered=["diagnosis_evidence"]
            ),
            critiques=[
                CritiqueItem(
                    dimension="diagnosis_evidence",
                    risk_level="high",
                    quote="测试引用",
                    location="病程记录",
                    suggestion="建议内容",
                    confidence=0.85
                )
            ]
        )
        d = result.to_dict()
        assert d["summary"]["total_critiques"] == 2
        assert len(d["critiques"]) == 1

    def test_to_json(self):
        """测试转换为 JSON"""
        result = CritiqueResult(
            summary=CritiqueSummary(total_critiques=0),
            critiques=[]
        )
        json_str = result.to_json()
        assert "total_critiques" in json_str
        assert isinstance(json_str, str)


class TestCritiqueItem:
    """CritiqueItem 数据模型测试"""

    def test_from_dict(self):
        """测试从字典创建"""
        data = {
            "dimension": "medication_match",
            "risk_level": "medium",
            "quote": "用药记录不完整",
            "location": "临时医嘱",
            "suggestion": "补充完整用药时间",
            "confidence": 0.75
        }
        item = CritiqueItem.from_dict(data)
        assert item.dimension == "medication_match"
        assert item.risk_level == "medium"
        assert item.confidence == 0.75

    def test_to_dict(self):
        """测试转换为字典"""
        item = CritiqueItem(
            dimension="time_compliance",
            risk_level="low",
            quote="格式不规范",
            location="病历首页",
            suggestion="按规范格式填写",
            confidence=0.6
        )
        d = item.to_dict()
        assert d["dimension"] == "time_compliance"
        assert d["risk_level"] == "low"
