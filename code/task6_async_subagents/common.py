"""统一模型配置：兼容前几章已知的 OpenAI 兼容环境变量。"""
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env", override=False)


def first(*names: str) -> str:
    return next((os.environ[n].strip() for n in names if os.environ.get(n, "").strip()), "")


def build_model() -> ChatOpenAI:
    # 如果旧 common.py 有经过验证的构造逻辑，可直接替换本函数。
    # 显式要求 base_url，避免缺少配置时意外访问公网默认 OpenAI 服务。
    base = first("OPENAI_API_BASE", "OPENAI_BASE_URL")
    key = first("OPENAI_API_KEY")
    name = first("AGENTSEEK_MODEL_NAME", "AGENTSEEK_MODEL", "OPENAI_MODEL_NAME", "OPENAI_MODEL", "MODEL_NAME")
    missing = [label for label, value in [("OPENAI_API_BASE / OPENAI_BASE_URL", base), ("OPENAI_API_KEY", key), ("MODEL_NAME 或已有模型名变量", name)] if not value]
    if missing:
        raise RuntimeError("缺少模型配置: " + ", ".join(missing) + "；检查本目录 .env")
    if name.startswith("openai:"):
        name = name.removeprefix("openai:")
    return ChatOpenAI(model=name, base_url=base, api_key=key, temperature=0, timeout=120, max_retries=1)


if __name__ == "__main__":
    from langchain_core.tools import tool

    @tool
    def echo(text: str) -> str:
        """Echo the given text without modification."""
        return text

    model = build_model()
    result = model.bind_tools([echo], tool_choice="echo").invoke("Call echo with text 'task6-ok'.")
    print("tool_calls:", result.tool_calls)
    if not any(call.get("name") == "echo" and call.get("args", {}).get("text") == "task6-ok" for call in result.tool_calls):
        raise SystemExit("工具调用未通过：请检查模型和网关的 tool calling 支持。")
    print("模型工具调用测试通过")
