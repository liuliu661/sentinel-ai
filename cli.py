"""
CLI 管理工具
用法: python cli.py [command]
"""

import sys
import click
from core.config import config
from core.database import StateDB
from core.logger import setup_logger

config.load()
cfg = config.settings
setup_logger(
    level=cfg.logging.level,
    log_dir=cfg.logging.log_dir,
    console_output=cfg.logging.console_output,
)
db = StateDB(cfg.database.path)


@click.group()
def cli():
    """Sentinel-AI 命令行工具"""
    pass


@cli.command()
def tasks():
    """查看所有任务"""
    click.echo("\n" + "=" * 60)
    click.echo("任务列表")
    click.echo("=" * 60)
    for t in config.tasks:
        status = "启用" if t.enabled else "禁用"
        click.echo(f"\n  ID:     {t.id}")
        click.echo(f"  名称:   {t.name}")
        click.echo(f"  状态:   {status}")
        click.echo(f"  数据源: {t.source_type}")
        click.echo(f"  URL:    {t.url}")
        click.echo(f"  间隔:   {t.interval_minutes} 分钟")
        click.echo(f"  通道:   {', '.join(t.notify_channels)}")
        click.echo(f"  规则:   {t.rule[:60]}...")
    click.echo(f"\n共 {len(config.tasks)} 个任务\n")


@cli.command()
@click.option("--task-id", "-t", default=None)
@click.option("--limit", "-n", default=20)
def alerts(task_id, limit):
    """查看告警历史"""
    records = db.get_alert_history(task_id=task_id, limit=limit)
    if not records:
        click.echo("暂无告警")
        return
    click.echo(f"\n最近 {limit} 条告警:")
    click.echo("-" * 70)
    for r in records:
        click.echo(f"  [{r['created_at']}] {r['task_name'] or r['task_id']}")
        click.echo(f"    原因: {r['reason']}")
        click.echo(f"    数据: {r['extracted_data'][:60]}")
    click.echo(f"\n共 {len(records)} 条\n")


@cli.command()
def stats():
    """执行统计"""
    data = db.get_execution_stats()
    click.echo(f"\n执行统计:")
    click.echo(f"  总执行: {data['total_executions']}")
    click.echo(f"  成功:   {data['successful']}")
    click.echo(f"  失败:   {data['failed']}")
    click.echo(f"  触发:   {data['triggered_count']}")
    click.echo(f"  告警:   {data['total_alerts']}\n")


@cli.command()
@click.option("--limit", "-n", default=20)
def history(limit):
    """最近执行记录"""
    records = db.get_recent_executions(limit=limit)
    if not records:
        click.echo("暂无记录")
        return
    for r in records:
        icon = "ok" if r["status"] == "success" else "!!"
        trigger = "[触发]" if r["triggered"] else ""
        err = f" | {r['error_message'][:40]}" if r["error_message"] else ""
        click.echo(f"  [{r['created_at']}] {icon} {r['task_id']:<25} {trigger} {r['duration_ms']}ms{err}")


@cli.command()
@click.option("--days", "-d", default=30)
def cleanup(days):
    """清理历史数据"""
    count = db.cleanup_old_records(days=days)
    click.echo(f"已清理 {days} 天前的数据，删除 {count} 条")


@cli.command()
@click.argument("task_id")
def trigger(task_id):
    """手动触发任务"""
    task = config.get_task_by_id(task_id)
    if not task:
        click.echo(f"任务不存在: {task_id}")
        sys.exit(1)

    click.echo(f"手动执行: [{task.id}] {task.name}")
    from core.fetcher import DataFetcher
    from core.agent import SentinelAgent
    from core.scheduler import TaskEngine

    fetcher = DataFetcher()
    agent = SentinelAgent()
    engine = TaskEngine(db, fetcher, agent)
    result = engine.execute_task(task)

    if result:
        click.echo(f"  触发: {'是' if result.is_triggered else '否'}")
        click.echo(f"  原因: {result.reason}")
        click.echo(f"  数据: {result.extracted_data}")
        click.echo(f"  置信度: {result.confidence:.0%}")


@cli.command()
def reload():
    """重载配置"""
    config.reload()
    click.echo(f"配置已重载，{len(config.get_enabled_tasks())} 个启用任务")


if __name__ == "__main__":
    cli()
