"""实验 01：任务清单是 State，不是模型聊天中的普通文本。"""
from deepagents import create_deep_agent  # 自动组装 Deep Agents Harness
from langchain.agents.middleware import TodoListMiddleware  # 显式添加规划能力
from langgraph.checkpoint.memory import InMemorySaver  # 同一进程跨 invoke 保存状态

from common import append_record, build_model, config_for, invoke, require, require_tool


def main():
    agent = create_deep_agent(
        model=build_model(),  # 复用 Task3 的模型连接方式
        middleware=[TodoListMiddleware()],  # v0.7 需显式启用 write_todos
        checkpointer=InMemorySaver(),  # 保存 todos 等 Agent State
    )
    config = config_for("task4-todo")  # 两次调用复用同一个线程

    # 第一轮只规划，不执行；避免把规划与真实业务效果混为一谈。
    result, recent = invoke(agent, "调用 write_todos 制定恰好三项多模态模型调研计划："
                            "检索论文、分析方法、生成报告。全部设为 pending，暂不执行。", config)
    require_tool(recent, "write_todos")  # 确认真正调用工具
    before = result.get("todos", [])  # 任务清单是独立的状态字段
    require(len(before) == 3 and all(t["status"] == "pending" for t in before), "初始计划不符合要求")
    print("初始计划：", before)

    # 第二轮仅演示状态更新；不代表真的检索了论文。
    result, recent = invoke(agent, "仅进行状态演练，不执行真实检索。调用 write_todos，"
                            "保留原三项内容，将第一项设为 in_progress，其他保持 pending。", config)
    require_tool(recent, "write_todos")
    after = result.get("todos", [])
    require([t["content"] for t in after] == [t["content"] for t in before], "原计划内容被改变")
    require([t["status"] for t in after] == ["in_progress", "pending", "pending"], "状态更新不符合要求")
    print("更新计划：", after)
    append_record("01 TodoList", ["两次 write_todos 均有真实工具响应", "同一线程保留计划；状态演练通过（非真实调研）"])


if __name__ == "__main__":
    main()  # 直接运行脚本才发起模型请求
