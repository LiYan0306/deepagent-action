"""公共层：模型配置、演示消息、审批客户端。业务与交互分离。"""
import json
import os
from pathlib import Path
from uuid import uuid4

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.types import Command

ROOT = Path(__file__).resolve().parent


class ScriptedModel(BaseChatModel):
    """可预测的教学模型，不进行真实推理；真实 Agent/Tool/Middleware 仍执行。

    每次模型调用取下一条预设 AIMessage，便于隔离验证框架机制。
    不要把该模型用于生产，也不要将其测试等同于验证真实模型的技能选择。
    """

    replies: list[AIMessage]
    cursor: int = 0

    @property
    def _llm_type(self) -> str:
        return "teaching-scripted"

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        # 真实模型会将工具 schema 发送给提供商；脚本模型只回放指定请求。
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if self.cursor >= len(self.replies):
            raise RuntimeError("模型调用超出预设序列，请检查执行路径")
        reply = self.replies[self.cursor].model_copy(deep=True)
        self.cursor += 1
        return ChatResult(generations=[ChatGeneration(message=reply)])


def make_model(live: bool, replies: list[AIMessage]):
    if not live:
        return ScriptedModel(replies=replies)
    from dotenv import load_dotenv
    from langchain_openai import ChatOpenAI

    load_dotenv(ROOT / ".env")
    name = os.getenv("MODEL_NAME")
    url = os.getenv("OPENAI_API_BASE") or os.getenv("OPENAI_BASE_URL")
    key = os.getenv("OPENAI_API_KEY")
    if not all((name, url, key)) or key == "replace-me":
        raise SystemExit("请先配置 .env 中的 MODEL_NAME、OPENAI_API_BASE、OPENAI_API_KEY")
    return ChatOpenAI(model=name, base_url=url, api_key=key, temperature=0,
                      timeout=60, max_retries=2)


def call(name: str, **args) -> AIMessage:
    """构造 LLM 的工具请求；这里只生成消息，尚未执行工具。"""
    return batch((name, args))


def batch(*calls) -> AIMessage:
    return AIMessage(content="", tool_calls=[
        {"name": name, "args": args, "id": f"call_{uuid4().hex}"}
        for name, args in calls
    ])


def new_config():
    return {"configurable": {"thread_id": uuid4().hex}, "recursion_limit": 50}


def start(agent, prompt, config, **state):
    return agent.invoke({"messages": [{"role": "user", "content": prompt}], **state},
                        config=config, version="v2")


def tool_results(result):
    return [m for m in result.value["messages"] if isinstance(m, ToolMessage)]


def require(condition, message):
    """验收使用显式异常，避免 python -O 跳过 assert。"""
    if not condition:
        raise AssertionError(message)


def ask_decision(action, allowed):
    """CLI 是应用层，不把阻塞 input 放在图节点内。EOF/Ctrl-C 退出，不默认批准。"""
    print("\n待审工具:", action["name"])
    args = action.get("arguments", action.get("args", {}))
    print("实际参数:", json.dumps(args, ensure_ascii=False, indent=2))
    while True:
        choice = input(f"决策 {allowed}：").strip().lower()
        if choice not in allowed:
            print("该决策不允许")
            continue
        if choice == "approve":
            return {"type": choice}
        if choice in {"reject", "respond"}:
            text = input("拒绝原因 / 人工答案：").strip()
            if not text and choice == "respond":
                print("答案不能为空")
                continue
            return {"type": choice, "message": text or "用户拒绝，不要重试。"}
        if choice == "edit":
            # 只允许修改已有工具的 recipient，不能任意换工具或注入其他参数。
            if "recipient" not in args:
                print("本客户端只支持修改收件人")
                continue
            recipient = input("新的收件人（仅 team@example.com 或 review@example.com）：").strip()
            if recipient not in {"team@example.com", "review@example.com"}:
                print("收件人不在演示白名单")
                continue
            return {"type": choice, "edited_action": {
                "name": action["name"], "args": {**args, "recipient": recipient}}}


def resume_reviews(agent, result, config, chooser=ask_decision, *, limit=10):
    """仅处理标准工具 HITL；不同业务 interrupt payload 需要单独处理器。"""
    rounds = 0
    while result.interrupts:
        if rounds >= limit:
            raise RuntimeError("超过审批轮数上限，停止恢复（不自动放行）")
        rounds += 1
        resume_map = {}
        # 一个 interrupt 内可能有多个 action；独立 interrupt 按 ID 匹配。
        for intr in result.interrupts:
            payload = intr.value
            if not isinstance(payload, dict) or not {"action_requests", "review_configs"} <= payload.keys():
                raise ValueError("无法处理非标准工具审批负载")
            configs = {c["action_name"]: c["allowed_decisions"] for c in payload["review_configs"]}
            decisions = []
            for action in payload["action_requests"]:
                allowed = configs[action["name"]]
                decision = chooser(action, allowed)
                if decision.get("type") not in allowed:
                    raise ValueError("非法审批决策")
                if decision["type"] == "edit":
                    if decision["edited_action"]["name"] != action["name"]:
                        raise ValueError("禁止替换工具名称")
                decisions.append(decision)
            resume_map[intr.id] = {"decisions": decisions}
        result = agent.invoke(Command(resume=resume_map), config=config, version="v2")
    return result
