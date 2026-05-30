"""Web 面板"""

from datetime import datetime
from flask import Flask, render_template, jsonify, request

from core.config import config
from core.database import StateDB

app = Flask(__name__, template_folder="templates", static_folder="static")

db: StateDB = None
task_engine = None


def init_web(db_instance, engine_instance):
    global db, task_engine
    db = db_instance
    task_engine = engine_instance
    return app


@app.route("/")
def index():
    stats = db.get_execution_stats()
    recent_alerts = db.get_alert_history(limit=10)
    recent_execs = db.get_recent_executions(limit=10)
    jobs = task_engine.get_job_status() if task_engine else []
    tasks = config.tasks

    return render_template(
        "index.html",
        stats=stats,
        alerts=recent_alerts,
        executions=recent_execs,
        jobs=jobs,
        tasks=tasks,
        now=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )


@app.route("/api/stats")
def api_stats():
    return jsonify(db.get_execution_stats())


@app.route("/api/alerts")
def api_alerts():
    task_id = request.args.get("task_id")
    limit = int(request.args.get("limit", 50))
    return jsonify(db.get_alert_history(task_id=task_id, limit=limit))


@app.route("/api/executions")
def api_executions():
    return jsonify(db.get_recent_executions(limit=50))


@app.route("/api/tasks")
def api_tasks():
    result = []
    for t in config.tasks:
        stats = db.get_execution_stats(t.id)
        result.append({
            "id": t.id,
            "name": t.name,
            "enabled": t.enabled,
            "source_type": t.source_type,
            "url": t.url,
            "interval_minutes": t.interval_minutes,
            "tags": t.tags,
            "stats": stats,
        })
    return jsonify(result)


@app.route("/api/jobs")
def api_jobs():
    if task_engine:
        return jsonify(task_engine.get_job_status())
    return jsonify([])
