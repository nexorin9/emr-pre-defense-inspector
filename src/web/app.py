"""FastAPI Application - Web 服务主应用

提供 REST API 接口：
- POST /inspect - 接收病历文本，返回结构化质疑报告
- GET /health - 健康检查
"""

import logging
import os
import time
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ..critique_engine import CritiqueEngine, CritiqueEngineOptions
from ..models import CritiqueResult
from ..formatters import JSONFormatter

logger = logging.getLogger(__name__)

# Rate limiting storage (in-memory, per IP)
# 生产环境建议使用 Redis
rate_limit_storage: Dict[str, List[float]] = defaultdict(list)

# 配置
WEB_RATE_LIMIT = int(os.getenv("WEB_RATE_LIMIT", "30"))  # 每人每分钟最多 N 次
WEB_RATE_WINDOW = 60  # 时间窗口（秒）


def get_client_ip(request: Request) -> str:
    """获取客户端 IP"""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def check_rate_limit(ip: str) -> tuple[bool, int]:
    """
    检查速率限制

    Returns:
        (是否允许, 剩余请求数)
    """
    now = time.time()
    window_start = now - WEB_RATE_WINDOW

    # 清理过期记录
    rate_limit_storage[ip] = [
        t for t in rate_limit_storage[ip] if t > window_start
    ]

    current_count = len(rate_limit_storage[ip])

    if current_count >= WEB_RATE_LIMIT:
        return False, 0

    # 记录本次请求
    rate_limit_storage[ip].append(now)
    return True, WEB_RATE_LIMIT - current_count - 1


# Request/Response Models
class InspectRequest(BaseModel):
    """病历检查请求"""
    text: str = Field(..., min_length=10, max_length=500000, description="病历文本内容")
    dimensions: Optional[List[str]] = Field(None, description="指定质疑维度，默认为全部")
    model: Optional[str] = Field(None, description="指定模型名称")
    engine: Optional[str] = Field("auto", description="引擎类型: auto, llm, rule")
    confidence_threshold: Optional[float] = Field(0.5, ge=0.0, le=1.0, description="置信度阈值")
    output_format: Optional[str] = Field("json", description="输出格式: json, markdown, terminal")


class InspectResponse(BaseModel):
    """病历检查响应"""
    success: bool
    report: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    cached: bool = False
    rate_limit_remaining: int = 0


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    timestamp: str
    version: str = "1.0.0"
    rate_limit: Dict[str, Any]


# FastAPI Application
app = FastAPI(
    title="病历自我防御预检器 API",
    description="输入病历文本，LLM 扮演上级医生角色，生成「哪些地方会被质疑」的可操作预检清单",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境建议限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    """速率限制中间件"""
    # 仅对 /inspect 端点进行限速
    if request.url.path == "/inspect":
        ip = get_client_ip(request)
        allowed, remaining = check_rate_limit(ip)

        if not allowed:
            logger.warning(f"Rate limit exceeded for IP: {ip}")
            return JSONResponse(
                status_code=429,
                content={
                    "success": False,
                    "error": "请求过于频繁，请稍后再试",
                    "rate_limit_remaining": 0,
                },
                headers={
                    "X-RateLimit-Limit": str(WEB_RATE_LIMIT),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(int(time.time()) + WEB_RATE_WINDOW),
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(WEB_RATE_LIMIT)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response

    return await call_next(request)


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """
    健康检查端点

    返回服务状态和版本信息
    """
    return HealthResponse(
        status="healthy",
        timestamp=datetime.now().isoformat(),
        version="1.0.0",
        rate_limit={
            "limit_per_minute": WEB_RATE_LIMIT,
            "window_seconds": WEB_RATE_WINDOW,
        },
    )


@app.post("/inspect", response_model=InspectResponse)
async def inspect_record(request: InspectRequest, req: Request):
    """
    病历预检端点

    接收病历文本，返回结构化质疑报告

    - **text**: 病历文本内容（最小10字符，最大500KB）
    - **dimensions**: 指定质疑维度（可选，默认为全部8个维度）
    - **model**: 指定模型名称（可选）
    - **engine**: 引擎类型 auto/llm/rule（默认auto）
    - **confidence_threshold**: 置信度阈值 0.0-1.0（默认0.5）
    - **output_format**: 输出格式 json/markdown/terminal（默认json）
    """
    start_time = time.time()
    ip = get_client_ip(req)
    _, remaining = check_rate_limit(ip)

    try:
        # 构建引擎选项
        options = CritiqueEngineOptions(
            dimensions=request.dimensions,
            confidence_threshold=request.confidence_threshold,
            engine=request.engine or "auto",
            model_name=request.model,
            enable_cache=True,
        )

        # 创建引擎并生成质疑
        engine = CritiqueEngine(options)
        result = engine.generate_critique(request.text, options)

        # 格式化输出
        if request.output_format == "markdown":
            output = JSONFormatter.format(result)
            # 返回 markdown 格式的报告
            report = {
                "format": "markdown",
                "content": f"```json\n{output}\n```",
                "data": result.to_dict(),
            }
        elif request.output_format == "terminal":
            output = JSONFormatter.format(result)
            report = {
                "format": "terminal",
                "content": output,
                "data": result.to_dict(),
            }
        else:
            # 默认 JSON 格式
            report = {
                "format": "json",
                "data": result.to_dict(),
            }

        elapsed = time.time() - start_time
        logger.info(f"Inspect completed for IP {ip} in {elapsed:.2f}s, remaining: {remaining}")

        return InspectResponse(
            success=True,
            report=report,
            cached=False,
            rate_limit_remaining=remaining,
        )

    except Exception as e:
        logger.error(f"Inspect failed for IP {ip}: {str(e)}")
        return InspectResponse(
            success=False,
            error=str(e),
            cached=False,
            rate_limit_remaining=remaining,
        )


@app.get("/")
async def root():
    """根路径 - 返回服务信息"""
    return {
        "service": "病历自我防御预检器",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
    }


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """HTTP 异常处理器"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": exc.detail,
            "rate_limit_remaining": 0,
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """通用异常处理器"""
    logger.error(f"Unhandled exception: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "服务器内部错误，请稍后重试",
            "rate_limit_remaining": 0,
        },
    )
