"""
任务调度引擎
APScheduler 定时跑，抓取 -> 分析 -> 告警
"""

import time
from typing import Optional, Callable

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from core.config import config, TaskConfig
from core.database import StateDB
from core.fetcher import DataFetcher
from core.agent import SentinelAgent, AnalysisResult
from core.logger import get_logger

log = get_logger("scheduler")


class TaskEngine:

    def __init__(self, db: StateDB, fetcher: DataFetcher, agent: SentinelAgent):
        self.db = db
        self.fetcher = fetcher
        self.agent = agent
        self.scheduler = BackgroundScheduler(
            misfire_grace_time=config.settings.scheduler.misfire_grace_time,
            coalesce=config.settings.scheduler.coalesce,
        )
        self._notify_callbacks: list[Callable] = []

    def register_notify_callback(self, callback: Callable):
        self._notify_callbacks.append(callback)
        log.info(f"注册通知回调: {callback.__name__}")

    def execute_task(self, task: TaskConfig) -> Optional[AnalysisResult]:
        """跑一个完整的监控任务：抓取 -> 分析 -> 告警"""
        t0 = time.time()
        log.info(f"执行任务: [{task.id}] {task.name}")

        # 抓数据
        content = self.fetcher.fetch(
            source_type=task.source_type,
            url=task.url,
            method=task.method,
            headers=task.headers,
            body=task.body,
        )
        if content.startswith("Error"):
            ms = int((time.time() - t0) * 1000)
            self.db.log_execution(task.id, "fetch_failed", duration_ms=ms, error_message=content)
            log.warning(f"抓取失败 [{task.id}]: {content}")
            return None

        # LLM 分析
        try:
            result = self.agent.analyze(task.rule, content)
        except Exception as e:
            ms = int((time.time() - t0) * 1000)
            self.db.log_execution(task.id, "error", duration_ms=ms, error_message=str(e))
            log.error(f"分析异常 [{task.id}]: {e}")
            return None

        ms = int((time.time() - t0) * 1000)
        log.info(f"分析结果 [{task.id}]: triggered={result.is_triggered}, "
                 f"confidence={result.confidence:.2f}, data={result.extracted_data[:50]}")

        # 告警判断
        if result.is_triggered:
            if not self.db.is_already_alerted(task.id, result.extracted_data):
                alert_id = self.db.save_alert(
                    task_id=task.id,
                    task_name=task.name,
                    extracted_data=result.extracted_data,
                    reason=result.reason,
                    notify_channels=task.notify_channels,
                )
                self._send_notifications(task, result, alert_id)
                log.warning(f"[告警] [{task.id}] {task.name} | {result.reason}")
            else:
                log.info(f"重复内容，跳过 [{task.id}]")

        self.db.log_execution(task.id, "success", triggered=result.is_triggered, duration_ms=ms)
        return result

    def _send_notifications(self, task, result, alert_id):
        for cb in self._notify_callbacks:
            try:
                cb(task, result)
                self.db.mark_notified(alert_id)
            except Exception as e:
                log.error(f"通知失败 ({cb.__name__}): {e}")

    def add_task(self, task: TaskConfig):
        job_id = f"sentinel_{task.id}"
        self.scheduler.add_job(
            func=self.execute_task,
            trigger=IntervalTrigger(minutes=task.interval_minutes),
            args=[task],
            id=job_id,
            name=task.name,
            replace_existing=True,
        )
        log.info(f"添加任务: [{task.id}] 每 {task.interval_minutes} 分钟")

    def remove_task(self, task_id: str) -> bool:
        try:
            self.scheduler.remove_job(f"sentinel_{task_id}")
            log.info(f"移除任务: [{task_id}]")
            return True
        except Exception:
            return False

    def load_all_tasks(self) -> int:
        tasks = config.get_enabled_tasks()
        for task in tasks:
            self.add_task(task)
        log.info(f"加载了 {len(tasks)} 个任务")
        return len(tasks)

    def start(self):
        self.scheduler.start()
        log.info("调度引擎启动")

    def shutdown(self):
        self.scheduler.shutdown(wait=False)

    def get_job_status(self) -> list[dict]:
        jobs = []
        for job in self.scheduler.get_jobs():
            nr = job.next_run_time
            jobs.append({
                "job_id": job.id,
                "name": job.name,
                "next_run": nr.strftime("%Y-%m-%d %H:%M:%S") if nr else "未调度",
                "pending": nr is None,
            })
        return jobs
