"""
通知通道
控制台 / 邮件 / 企微 / Webhook
"""

import os
import json
import smtplib
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

from dotenv import load_dotenv
from core.config import TaskConfig
from core.agent import AnalysisResult
from core.logger import get_logger

load_dotenv()
log = get_logger("notifier")


class NotificationManager:

    def __init__(self):
        self.channels = {
            "console": self._console,
            "email": self._email,
            "wecom": self._wecom,
            "webhook": self._webhook,
        }

    def notify(self, task: TaskConfig, result: AnalysisResult):
        for ch in task.notify_channels:
            handler = self.channels.get(ch)
            if not handler:
                log.warning(f"未知通道: {ch}")
                continue
            try:
                handler(task, result)
                log.info(f"通知已发: {ch} [{task.id}]")
            except Exception as e:
                log.error(f"通知失败 [{ch}]: {e}")

    def _console(self, task, result):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        # 直接打到 logger，不用单独 print
        log.warning(
            f"\n{'='*50}\n"
            f"告警 | {ts}\n"
            f"  任务: {task.name} [{task.id}]\n"
            f"  原因: {result.reason}\n"
            f"  数据: {result.extracted_data}\n"
            f"  置信度: {result.confidence:.0%}\n"
            f"{'='*50}"
        )

    def _email(self, task, result):
        host = os.getenv("SMTP_HOST")
        port = int(os.getenv("SMTP_PORT", "465"))
        user = os.getenv("SMTP_USER")
        pwd = os.getenv("SMTP_PASS")
        to = os.getenv("ALERT_EMAIL_TO")

        if not all([host, user, pwd, to]):
            log.warning("邮件配置不完整，跳过")
            return

        msg = MIMEMultipart()
        msg["From"] = user
        msg["To"] = to
        msg["Subject"] = f"[Sentinel] {task.name} 触发告警"

        body = f"""
        <html><body>
        <h3>Sentinel-AI 告警</h3>
        <table border="1" cellpadding="8" cellspacing="0">
            <tr><td><b>任务</b></td><td>{task.name}</td></tr>
            <tr><td><b>原因</b></td><td>{result.reason}</td></tr>
            <tr><td><b>数据</b></td><td>{result.extracted_data}</td></tr>
            <tr><td><b>置信度</b></td><td>{result.confidence:.0%}</td></tr>
            <tr><td><b>URL</b></td><td><a href="{task.url}">{task.url}</a></td></tr>
        </table>
        <p style="color:#888">Sentinel-AI 自动告警</p>
        </body></html>
        """
        msg.attach(MIMEText(body, "html", "utf-8"))

        with smtplib.SMTP_SSL(host, port) as server:
            server.login(user, pwd)
            server.sendmail(user, [to], msg.as_string())

    def _wecom(self, task, result):
        url = os.getenv("WECOM_WEBHOOK_URL")
        if not url:
            log.warning("企微 Webhook 未配置")
            return

        payload = {
            "msgtype": "markdown",
            "markdown": {
                "content": (
                    f"## Sentinel-AI 告警\n"
                    f"> **任务**: {task.name}\n"
                    f"> **原因**: {result.reason}\n"
                    f"> **数据**: {result.extracted_data}\n"
                    f"> **置信度**: {result.confidence:.0%}\n"
                    f"> **URL**: [{task.url}]({task.url})"
                ),
            },
        }
        requests.post(url, json=payload, timeout=10).raise_for_status()

    def _webhook(self, task, result):
        url = os.getenv("WEBHOOK_URL")
        if not url:
            log.warning("Webhook 未配置")
            return

        payload = {
            "event": "alert",
            "task_id": task.id,
            "task_name": task.name,
            "reason": result.reason,
            "extracted_data": result.extracted_data,
            "confidence": result.confidence,
            "url": task.url,
            "timestamp": datetime.now().isoformat(),
        }
        requests.post(url, json=payload, timeout=10).raise_for_status()
