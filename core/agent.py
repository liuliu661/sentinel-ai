"""
LLM 分析代理
用 LangChain 调 GPT 做结构化分析
"""

import os
from dotenv import load_dotenv

from pydantic import BaseModel, Field

try:
    from langchain_openai import ChatOpenAI
    from langchain.prompts import ChatPromptTemplate
except ImportError:
    ChatOpenAI = None

from core.config import config
from core.logger import get_logger

load_dotenv()
log = get_logger("agent")


class AnalysisResult(BaseModel):
    """LLM 返回的分析结果"""
    is_triggered: bool = Field(description="是否触发告警")
    reason: str = Field(description="判断理由")
    extracted_data: str = Field(description="提取到的关键数据")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class SentinelAgent:

    def __init__(self):
        if ChatOpenAI is None:
            raise ImportError("需要安装 langchain 和 langchain-openai")

        llm_cfg = config.settings.llm
        self.llm = ChatOpenAI(
            model=llm_cfg.model,
            temperature=llm_cfg.temperature,
            max_tokens=llm_cfg.max_tokens,
            timeout=llm_cfg.timeout,
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            openai_api_base=os.getenv("OPENAI_API_BASE"),
        ).with_structured_output(AnalysisResult)

    def analyze(self, rule: str, context: str) -> AnalysisResult:
        prompt = ChatPromptTemplate.from_messages([
            ("system",
             "你是数据监控分析专家。根据用户规则分析文本上下文，返回结构化JSON。\n"
             "注意：\n"
             "1. 只有明确满足条件才设 is_triggered=true\n"
             "2. extracted_data 要从页面实际提取\n"
             "3. reason 说清楚判断依据\n"
             "4. confidence 反映把握程度"),
            ("user", "【规则】{rule}\n【内容】{context}\n请分析。"),
        ])
        chain = prompt | self.llm
        return chain.invoke({"rule": rule, "context": context})
