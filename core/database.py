"""
数据库模块
SQLite 存告警历史和执行记录，做去重
"""

import sqlite3
import hashlib
import datetime
from pathlib import Path
from typing import Optional
from contextlib import contextmanager

from core.logger import get_logger

log = get_logger("db")


class StateDB:

    def __init__(self, db_path: str = "data/sentinel.db"):
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.db_path = db_path
        self._init_tables()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_tables(self):
        with self._connect() as conn:
            c = conn.cursor()
            c.execute('''
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    task_name TEXT DEFAULT '',
                    content_hash TEXT NOT NULL,
                    extracted_data TEXT DEFAULT '',
                    reason TEXT DEFAULT '',
                    notify_channels TEXT DEFAULT '',
                    notified BOOLEAN DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(task_id, content_hash)
                )
            ''')
            c.execute('''
                CREATE TABLE IF NOT EXISTS execution_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    triggered BOOLEAN DEFAULT 0,
                    duration_ms INTEGER DEFAULT 0,
                    error_message TEXT DEFAULT '',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            # 索引，查询快一点
            c.execute('CREATE INDEX IF NOT EXISTS idx_alerts_task ON alerts(task_id, created_at DESC)')
            c.execute('CREATE INDEX IF NOT EXISTS idx_exec_task ON execution_log(task_id, created_at DESC)')

    def is_already_alerted(self, task_id: str, content: str) -> bool:
        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
        with self._connect() as conn:
            # TODO: 这里其实可以加个缓存，避免每次都查库
            c = conn.cursor()
            c.execute(
                "SELECT 1 FROM alerts WHERE task_id = ? AND content_hash = ?",
                (task_id, content_hash),
            )
            return c.fetchone() is not None

    def save_alert(self, task_id, task_name, extracted_data, reason, notify_channels):
        content_hash = hashlib.sha256(extracted_data.encode("utf-8")).hexdigest()
        with self._connect() as conn:
            c = conn.cursor()
            c.execute(
                "INSERT OR IGNORE INTO alerts "
                "(task_id, task_name, content_hash, extracted_data, reason, notify_channels) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (task_id, task_name, content_hash, extracted_data, reason, ",".join(notify_channels)),
            )
            return c.lastrowid

    def mark_notified(self, alert_id: int):
        with self._connect() as conn:
            conn.execute("UPDATE alerts SET notified = 1 WHERE id = ?", (alert_id,))

    def log_execution(self, task_id, status, triggered=False, duration_ms=0, error_message=""):
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO execution_log (task_id, status, triggered, duration_ms, error_message) "
                "VALUES (?, ?, ?, ?, ?)",
                (task_id, status, triggered, duration_ms, error_message),
            )

    def get_alert_history(self, task_id=None, limit=50):
        """查告警历史，task_id 不传就查全部"""
        with self._connect() as conn:
            c = conn.cursor()
            if task_id:
                c.execute(
                    "SELECT * FROM alerts WHERE task_id = ? ORDER BY created_at DESC LIMIT ?",
                    (task_id, limit),
                )
            else:
                c.execute("SELECT * FROM alerts ORDER BY created_at DESC LIMIT ?", (limit,))
            return [dict(row) for row in c.fetchall()]

    def get_execution_stats(self, task_id=None) -> dict:
        """执行统计汇总"""
        with self._connect() as conn:
            c = conn.cursor()
            where = "WHERE task_id = ?" if task_id else ""
            params = (task_id,) if task_id else ()

            c.execute(f"SELECT COUNT(*) as total FROM execution_log {where}", params)
            total = c.fetchone()["total"]

            c.execute(f"SELECT COUNT(*) as ok FROM execution_log {where} {'AND' if where else 'WHERE'} status='success'", params)
            success = c.fetchone()["ok"]

            c.execute(f"SELECT COUNT(*) as t FROM execution_log {where} {'AND' if where else 'WHERE'} triggered=1", params)
            triggered = c.fetchone()["t"]

            alert_where = "WHERE task_id = ?" if task_id else ""
            c.execute(f"SELECT COUNT(*) as a FROM alerts {alert_where}", params)
            alerts = c.fetchone()["a"]

            return {
                "total_executions": total,
                "successful": success,
                "failed": total - success,
                "triggered_count": triggered,
                "total_alerts": alerts,
            }

    def get_recent_executions(self, limit=20):
        with self._connect() as conn:
            c = conn.cursor()
            c.execute("SELECT * FROM execution_log ORDER BY created_at DESC LIMIT ?", (limit,))
            return [dict(row) for row in c.fetchall()]

    def cleanup_old_records(self, days=30) -> int:
        """清理 N 天前的数据"""
        cutoff = datetime.datetime.now() - datetime.timedelta(days=days)
        with self._connect() as conn:
            c = conn.cursor()
            c.execute("DELETE FROM alerts WHERE created_at < ?", (cutoff,))
            c.execute("DELETE FROM execution_log WHERE created_at < ?", (cutoff,))
            return c.rowcount
