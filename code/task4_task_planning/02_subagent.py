"""实验 02：主 Agent 委派任务，子 Agent 使用自己独有的工具。"""
from deepagents import create_deep_agent
from langgraph.checkpoint.memory import InMemorySaver

from common import append_record, build_model, config_for, invoke, require, require_tool, tool_calls


def main():
    calls = []  # 记录真实 Python 工具执行，而不是依赖模型自述

    def read_example() -> str:
        """读取一条教学用多模态模型资料（非真实最新论文）。"""
        calls.append("read_example")  # 只有该函数真的执行才会留下记录
        return "教学样例：视觉编码器提取图像特征，语言模型基于视觉特征生成文本。"

    model = build_model()  # 主、子 Agent 复用模型服务；不代表共用消息上下文
    reviewer = {
        "name": "paper-reviewer",  # task 工具中的 subagent_type
        "description": "阅读多模态模型资料并提炼核心方法。",  # 帮助主 Agent 选择
        "system_prompt": "必须调用 read_example 获取资料。只依据资料总结，不虚构实验指标。",
        "model": model,  # 可以独立指定其他兼容模型
        "tools": [read_example],  # 此业务工具仅注册在指定子 Agent 上
    }
    agent = create_deep_agent(
        model=model, subagents=[reviewer],  # 自动提供 task 委派工具
        checkpointer=InMemorySaver(),
    )
    _, recent = invoke(agent, "必须使用 task 委派给 paper-reviewer，让其调用 read_example，"
                       "总结样例中的视觉与语言模块分工，然后汇总。", config_for("task4-subagent"))
    require_tool(recent, "task")  # 检查主 Agent 确实调用委派工具
    require(any(c["args"].get("subagent_type") == "paper-reviewer" for c in tool_calls(recent, "task")),
            "没有委派给指定子 Agent")
    require(bool(calls), "子 Agent 没有真正读取资料")
    print("子 Agent 独有工具执行次数：", len(calls))
    append_record("02 SubAgent", ["task 委派给 paper-reviewer", f"子 Agent 独有工具真实执行 {len(calls)} 次"])


if __name__ == "__main__":
    main()
