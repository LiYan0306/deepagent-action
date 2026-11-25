"""实验 03：观察 Deep Agents 摘要卸载与 Todo 状态的协同。"""
from uuid import uuid4  # 每次运行使用独立工作区，避免旧文件假阳性

from deepagents.backends import FilesystemBackend
from deepagents.middleware import FilesystemMiddleware, SummarizationMiddleware
from langchain.agents import create_agent  # 手动组装，便于明确控制摘要触发条件
from langchain.agents.middleware import TodoListMiddleware
from langgraph.checkpoint.memory import InMemorySaver

from common import WORKSPACE, append_record, build_model, config_for, invoke, require, require_tool


def main():
    folder = WORKSPACE / f"context-{uuid4().hex[:8]}"  # 独立真实磁盘目录
    folder.mkdir()
    backend = FilesystemBackend(root_dir=str(folder), virtual_mode=True)  # 两个中间件共享后端
    model = build_model()
    agent = create_agent(
        model=model, tools=[], checkpointer=InMemorySaver(),
        middleware=[
            TodoListMiddleware(),  # 独立 todos 状态
            FilesystemMiddleware(backend=backend),  # 支持按路径读回被卸载的历史
            SummarizationMiddleware(
                model=model, backend=backend,  # 使用同一个模型与文件后端
                trigger=("messages", 8),  # 教学阈值：按消息数，避免依赖自定义模型 token profile
                keep=("messages", 3),  # 尽量保留最近三条，实际还要满足工具消息配对
            ),
        ],
    )
    config = config_for("task4-context")
    result, recent = invoke(agent, "HISTORY_MARKER_TASK4_8472。调用 write_todos 建立两项 pending 任务："
                            "检索论文、撰写报告。不要执行。", config)
    require_tool(recent, "write_todos")
    todos = result.get("todos", [])  # 保存初始清单用于后续比较
    require(len(todos) == 2 and all(t["status"] == "pending" for t in todos), "初始 todos 不正确")

    # 制造若干真实对话轮次，让消息数达到摘要阈值；不要修改任务清单。
    for i in range(4):
        result, _ = invoke(agent, f"教学对话第 {i + 1} 轮：简述视觉编码器的作用，一句话。"
                           "不要调用工具，不要修改已有任务清单。", config)

    # Deep Agents 摘要不是简单删除 State 消息。检查真实历史落盘，而不是仅比较消息数量。
    history_files = [p for p in folder.rglob("*") if p.is_file()
                     and "HISTORY_MARKER_TASK4_8472" in p.read_text(encoding="utf-8", errors="replace")]
    require(bool(history_files), "未找到包含早期历史标记的卸载文件，请检查摘要是否触发")
    require(result.get("todos") == todos, "摘要前后任务清单发生变化")
    print("State 中的消息数量：", len(result["messages"]))  # 不能等同于模型实际输入长度
    print("历史卸载文件：", history_files)
    print("保留的任务清单：", result["todos"])
    append_record("03 Context", [f"历史卸载文件：{history_files[0]}", "原始历史标记存在；todos 未改变"])


if __name__ == "__main__":
    main()
