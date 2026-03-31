"""Server Launch Script - Web 服务启动脚本

使用方法:
    python -m src.web.server
    uvicorn src.web.app:app --reload
    uvicorn src.web.app:app --host 0.0.0.0 --port 8000 --reload
"""

import logging
import os
import sys

import uvicorn

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def get_config() -> dict:
    """获取服务器配置"""
    return {
        "host": os.getenv("WEB_HOST", "127.0.0.1"),
        "port": int(os.getenv("WEB_PORT", "8000")),
        "reload": os.getenv("WEB_RELOAD", "false").lower() == "true",
        "log_level": os.getenv("LOG_LEVEL", "info"),
        "workers": int(os.getenv("WEB_WORKERS", "1")),
    }


def main():
    """主函数 - 启动 Web 服务"""
    config = get_config()

    logger.info("=" * 50)
    logger.info("病历自我防御预检器 - Web 服务")
    logger.info("=" * 50)
    logger.info(f"Host: {config['host']}")
    logger.info(f"Port: {config['port']}")
    logger.info(f"Reload: {config['reload']}")
    logger.info(f"Workers: {config['workers']}")
    logger.info("API 文档: http://127.0.0.1:{}/docs".format(config["port"]))
    logger.info("=" * 50)

    uvicorn.run(
        "src.web.app:app",
        host=config["host"],
        port=config["port"],
        reload=config["reload"],
        log_level=config["log_level"],
        workers=config["workers"] if not config["reload"] else 1,
    )


if __name__ == "__main__":
    main()
