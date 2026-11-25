"""公共配置：沿用 Task3 的模型连接、线程配置与实验验收方式。"""
import os  # 读取环境变量，不在代码中保存密钥
from datetime import datetime  # 给实验记录添加时间戳
from pathlib import Path  # 统一管理文件路径

from dotenv import load_dotenv  # 加载现有 .env
from langchain.agents.middleware import ModelRetryMiddleware  # 模型异常重试
from openai import APIConnectionError, APIStatusError  # 模型 SDK 异常类型
from langchain_core.messages import AIMessage, ToolMessage  # 区分模型请求和工具响应
from langchain_openai import ChatOpenAI  # OpenAI 兼容模型客户端

ROOT = Path(__file__).resolve().parent  # Task4 根目录
WORKSPACE = ROOT / "workspace"  # Agent 可访问的实验文件目录
RESULTS = ROOT / "results"  # 程序的实验记录、SQLite；不暴露给 Agent
for directory in (WORKSPACE, RESULTS):
    directory.mkdir(parents=True, exist_ok=True)  # 创建目录，不覆盖已有文件

load_dotenv(ROOT.parent / ".env", override=False)  # 复用 research_deepagent/.env
load_dotenv(ROOT / ".env", override=False)  # 本目录补充配置；已存在变量优先


def build_model() -> ChatOpenAI:
    """复用 Task3 的 API 配置，由中间件统一管理显式模型重试。"""
    name = os.getenv("AGENTSEEK_MODEL") or os.getenv("MODEL_NAME") or os.getenv("OPENAI_MODEL")
    base_url = os.getenv("OPENAI_BASE_URL") or os.getenv("OPENAI_API_BASE")
    api_key = os.getenv("OPENAI_API_KEY")
    if not all((name, base_url, api_key)):
        raise RuntimeError("缺少 MODEL_NAME、OPENAI_BASE_URL/OPENAI_API_BASE 或 OPENAI_API_KEY")
    return ChatOpenAI(
        model=name, base_url=base_url, api_key=api_key,  # 兼容原有模型网关
        temperature=0, timeout=90, max_retries=0,  # 避免 SDK 与 Middleware 多层重试叠加
    )


def config_for(thread_id: str, recursion_limit: int = 80) -> dict:
    """线程 ID 决定 checkpoint 的归属；递归限制控制图运行步数。"""
    return {"configurable": {"thread_id": thread_id}, "recursion_limit": recursion_limit}


def require(condition: bool, message: str) -> None:
    """程序级验收；即使用 python -O 也不会跳过。"""
    if not condition:
        raise RuntimeError(message)


def invoke(agent, prompt: str, config: dict):
    """发起调用，只提取本轮新消息；按 ID 而非长度识别，兼容摘要。"""
    old_ids = {m.id for m in agent.get_state(config).values.get("messages", [])}
    result = agent.invoke({"messages": [{"role": "user", "content": prompt}]}, config=config)
    recent = [m for m in result["messages"] if m.id not in old_ids]
    for message in recent:
        if isinstance(message, AIMessage):
            for call in message.tool_calls:  # 打印实际模型工具请求，不打印大段参数
                print(f"[CALL] {call['name']} | {call['id']}")
        elif isinstance(message, ToolMessage):
            print(f"[TOOL] {message.name} | {message.status}")
    print("最终回复：", str(result["messages"][-1].content)[:600])
    return result, recent


def require_tool(messages, name: str) -> None:
    """必须有实际 ToolMessage；仅有模型自述不算通过。"""
    require(any(isinstance(m, ToolMessage) and m.name == name and m.status != "error"
                for m in messages), f"未确认工具 {name} 成功执行")


def tool_calls(messages, name: str) -> list[dict]:
    """提取指定工具的实际调用参数，用于检查子 Agent 类型、文件路径等。"""
    return [c for m in messages if isinstance(m, AIMessage)
            for c in m.tool_calls if c["name"] == name]


def append_record(section: str, lines: list[str]) -> None:
    """追加实际验收事实，不把旧实验记录覆盖掉。"""
    path = RESULTS / "experiment_record.md"
    with path.open("a", encoding="utf-8") as f:
        f.write(f"\n## {section} ({datetime.now().astimezone().isoformat(timespec='seconds')})\n")
        f.write("\n".join(f"- {line}" for line in lines) + "\n")
    print("PASS | 实验记录：", path)


def retry_model_error(error: Exception) -> bool:
    """只重试连接问题和部分暂时性 HTTP 状态；认证错误不重试。"""
    return isinstance(error, APIConnectionError) or (
        isinstance(error, APIStatusError) and error.status_code in {429, 500, 502, 503, 504}
    )


def model_retry():
    """供实验和综合 Agent 复用；SDK 已关闭额外重试。"""
    return ModelRetryMiddleware(max_retries=2, retry_on=retry_model_error, on_failure="error")
