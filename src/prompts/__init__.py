"""Prompts - 提示词工程模块"""
from .senior_physician_prompt import (
    build_senior_physician_system_prompt,
    build_critique_request_prompt,
    get_dimension_descriptions,
    get_few_shot_examples,
    OUTPUT_SCHEMA,
)

__all__ = [
    "build_senior_physician_system_prompt",
    "build_critique_request_prompt",
    "get_dimension_descriptions",
    "get_few_shot_examples",
    "OUTPUT_SCHEMA",
]