# Sentinel-AI 智能哨兵

基于 LLM 的自动化巡检预警系统。用自然语言定义监控规则，让 AI 去"看"网页/接口，判断是否需要告警。

## 为什么做这个

传统监控脚本靠正则或 XPath 匹配，网页一改就废了。Sentinel-AI 用大模型做语义理解，像人一样读页面内容，灵活很多。

## 功能

- 自然语言定义监控规则，不用写正则
- 支持网页、REST API、RSS 三种数据源
- 多通道告警：控制台 / 邮件 / 企业微信 / Webhook
- SQLite 本地存储，告警自动去重（相同内容不重复通知）
- YAML 配置任务，支持热重载
- Flask Web 面板查看任务状态和告警历史
- CLI 命令行工具管理任务
- 请求失败自动重试（指数退避）

## 项目结构

```
├── main.py              # 启动入口
├── cli.py               # 命令行工具
├── config/
│   ├── settings.yaml    # 全局配置
│   └── tasks.yaml       # 监控任务定义
├── core/
│   ├── config.py        # 配置加载
│   ├── logger.py        # 日志
│   ├── database.py      # 数据库
│   ├── fetcher.py       # 数据抓取
│   ├── agent.py         # LLM 分析
│   └── scheduler.py     # 任务调度
├── channels/
│   └── notifier.py      # 通知通道
└── web/
    ├── dashboard.py     # Web 路由
    └── templates/       # 前端页面
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 API Key

```bash
cp .env.example .env
# 编辑 .env，填入 OPENAI_API_KEY
```

### 3. 配置任务

编辑 `config/tasks.yaml`，添加你的监控任务：

```yaml
tasks:
  - id: my_task
    name: "我的监控"
    enabled: true
    source_type: webpage
    url: "https://target-site.com"
    interval_minutes: 30
    rule: "检查页面是否出现了新的公告"
    notify_channels:
      - console
```

### 4. 启动

```bash
python main.py
```

启动后访问 `http://localhost:5000` 查看 Web 面板。

### CLI 用法

```bash
python cli.py tasks              # 查看任务列表
python cli.py alerts             # 查看告警历史
python cli.py stats              # 执行统计
python cli.py trigger <task_id>  # 手动跑一次
python cli.py cleanup --days 30  # 清理旧数据
python cli.py reload             # 重载配置
```

## 配置说明

### 全局设置 (settings.yaml)

- `llm.model` - 用的模型，默认 gpt-4o
- `llm.temperature` - 温度，越低越稳定，默认 0.1
- `fetcher.timeout` - 请求超时秒数
- `fetcher.max_retries` - 重试次数
- `fetcher.max_content_length` - 抓取内容截断长度
- `logging.level` - 日志级别 (DEBUG/INFO/WARNING/ERROR)
- `web.port` - Web 面板端口

### 任务字段 (tasks.yaml)

- `id` - 唯一标识
- `source_type` - 数据源类型：webpage / api / rss
- `url` - 目标地址
- `interval_minutes` - 执行间隔（分钟）
- `rule` - 自然语言监控规则
- `notify_channels` - 通知方式列表
- `enabled` - 是否启用

## 通知通道

| 通道 | 需要配置 | 说明 |
|------|----------|------|
| console | 无 | 控制台输出 |
| email | SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, ALERT_EMAIL_TO | 邮件 |
| wecom | WECOM_WEBHOOK_URL | 企业微信机器人 |
| webhook | WEBHOOK_URL | POST JSON 到任意地址 |

## 技术栈

- LangChain + OpenAI API (LLM 分析)
- APScheduler (定时调度)
- Flask (Web 面板)
- SQLite (本地存储)
- BeautifulSoup / feedparser (数据解析)
- Pydantic (配置校验 + 结构化输出)
- tenacity (请求重试)
