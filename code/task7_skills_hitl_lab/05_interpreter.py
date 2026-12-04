"""选做：实际 QuickJS 解释器。需要可用模型和可选 QuickJS 依赖。"""
from deepagents import create_deep_agent
from langchain_quickjs import CodeInterpreterMiddleware
from langgraph.checkpoint.memory import MemorySaver
from common import make_model, new_config, start, require, tool_results

if __name__ == "__main__":
    # 仅内存计算；不开放 PTC、文件桥接或 shell，避免绕开审批边界。
    agent = create_deep_agent(model=make_model(True, []),
                              middleware=[CodeInterpreterMiddleware(mode="call")],
                              checkpointer=MemorySaver())
    result = start(agent, "请调用 eval 工具，用 JavaScript 对 [1,2,3] 求和，不要直接心算。", new_config())
    messages = [m for m in tool_results(result) if m.name == "eval"]
    require(bool(messages), "模型没有调用解释器")
    print("真实解释器结果（应包含 6）：", [m.content for m in messages])
