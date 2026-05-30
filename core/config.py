"""
配置管理
读 YAML 配置，Pydantic 校验
"""

import yaml
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


class LLMConfig(BaseModel):
    model: str = "gpt-4o"
    temperature: float = 0.1
    max_tokens: int = 1024
    timeout: int = 30


class SchedulerConfig(BaseModel):
    misfire_grace_time: int = 300
    coalesce: bool = True
    max_instances: int = 1


class FetcherConfig(BaseModel):
    timeout: int = 15
    max_retries: int = 3
    retry_delay: int = 2
    max_content_length: int = 5000
    user_agent: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


class LoggingConfig(BaseModel):
    level: str = "INFO"
    log_dir: str = "logs"
    max_bytes: int = 10485760
    backup_count: int = 5
    console_output: bool = True


class WebConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 5000
    debug: bool = False


class DatabaseConfig(BaseModel):
    path: str = "data/sentinel.db"


class Settings(BaseModel):
    llm: LLMConfig = Field(default_factory=LLMConfig)
    scheduler: SchedulerConfig = Field(default_factory=SchedulerConfig)
    fetcher: FetcherConfig = Field(default_factory=FetcherConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    web: WebConfig = Field(default_factory=WebConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)


class TaskConfig(BaseModel):
    id: str
    name: str
    description: str = ""
    enabled: bool = True
    source_type: str = "webpage"
    url: str
    method: str = "GET"
    headers: dict = Field(default_factory=dict)
    body: str = ""
    interval_minutes: int = 30
    rule: str
    notify_channels: list = Field(default_factory=lambda: ["console"])
    tags: list = Field(default_factory=list)


class ConfigManager:
    """单例配置管理器"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._settings = None
            cls._instance._tasks = []
        return cls._instance

    def load(self, config_dir="config"):
        base = Path(config_dir)

        settings_path = base / "settings.yaml"
        if settings_path.exists():
            with open(settings_path, encoding="utf-8") as f:
                raw = yaml.safe_load(f) or {}
            self._settings = Settings(**raw)
        else:
            self._settings = Settings()

        tasks_path = base / "tasks.yaml"
        if tasks_path.exists():
            with open(tasks_path, encoding="utf-8") as f:
                raw = yaml.safe_load(f) or {}
            self._tasks = [TaskConfig(**t) for t in raw.get("tasks", [])]
        else:
            self._tasks = []

    @property
    def settings(self) -> Settings:
        if self._settings is None:
            self.load()
        return self._settings

    @property
    def tasks(self) -> list[TaskConfig]:
        if self._settings is None:
            self.load()
        return self._tasks

    def get_enabled_tasks(self):
        return [t for t in self.tasks if t.enabled]

    def get_task_by_id(self, task_id: str) -> Optional[TaskConfig]:
        for t in self.tasks:
            if t.id == task_id:
                return t
        return None

    def reload(self):
        self._settings = None
        self._tasks = []
        self.load()


config = ConfigManager()
