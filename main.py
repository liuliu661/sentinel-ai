"""
Sentinel-AI 主入口
启动调度器 + Web 面板
"""

import sys
import signal
import threading

from core.config import config
from core.database import StateDB
from core.fetcher import DataFetcher
from core.agent import SentinelAgent
from core.scheduler import TaskEngine
from core.logger import setup_logger, get_logger
from channels.notifier import NotificationManager
from web.dashboard import init_web, app


def main():
    config.load()
    cfg = config.settings

    # 日志初始化
    setup_logger(
        level=cfg.logging.level,
        log_dir=cfg.logging.log_dir,
        max_bytes=cfg.logging.max_bytes,
        backup_count=cfg.logging.backup_count,
        console_output=cfg.logging.console_output,
    )
    log = get_logger("main")
    log.info("Sentinel-AI 启动中...")

    # 核心模块
    db = StateDB(cfg.database.path)
    fetcher = DataFetcher()

    try:
        agent = SentinelAgent()
    except ImportError as e:
        log.error(f"LLM 初始化失败: {e}")
        log.error("请检查 langchain 和 OPENAI_API_KEY 配置")
        sys.exit(1)

    engine = TaskEngine(db, fetcher, agent)

    # 通知
    notifier = NotificationManager()
    engine.register_notify_callback(notifier.notify)

    # 加载任务
    task_count = engine.load_all_tasks()
    if task_count == 0:
        log.warning("没有启用的任务，请检查 config/tasks.yaml")

    engine.start()

    # Web 面板放后台线程
    web_app = init_web(db, engine)
    web_cfg = cfg.web

    def run_web():
        log.info(f"Web 面板: http://{web_cfg.host}:{web_cfg.port}")
        web_app.run(host=web_cfg.host, port=web_cfg.port, debug=False, use_reloader=False)

    web_thread = threading.Thread(target=run_web, daemon=True)
    web_thread.start()

    # 优雅退出
    def shutdown(signum, frame):
        log.info("收到停止信号，正在关闭...")
        engine.shutdown()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    log.info("Ctrl+C 停止系统")
    try:
        signal.pause()
    except AttributeError:
        # Windows 没有 signal.pause
        import time
        while True:
            time.sleep(1)


if __name__ == "__main__":
    main()
