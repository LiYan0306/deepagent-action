"""服务端主 Agent：只声明异步委派目标，不直接 import 子 Agent。"""
from deepagents import AsyncSubAgent, create_deep_agent

from common import build_model

subagents = [
    AsyncSubAgent(name="probe", description="用于长任务模拟、并发、查询、更新、取消的机制实验，不做真实论文分析。", graph_id="slow_probe"),
    AsyncSubAgent(name="researcher", description="读取教学论文样本，分析方法、指标和证据局限。", graph_id="researcher"),
    AsyncSubAgent(name="reviewer", description="读取教学论文样本，审查复现条件、代码权重缺失及风险。", graph_id="reviewer"),
]

graph = create_deep_agent(
    model=build_model(),
    subagents=subagents,
    system_prompt=(
        "你是论文调研流水线的主 Agent。对于异步委派必须调用 start_async_task，不能使用同步 task 替代。"
        "用户要求多个独立任务时，各启动一次，不等待其中任何子任务完成。"
        "启动后回复实际工具返回的任务 ID 和已提交状态，不自动轮询，不声称已完成。"
        "仅在用户要求时查询 check_async_task、列出 list_async_tasks、更新 update_async_task 或取消 cancel_async_task。"
        "任务 ID 必须原样使用；如果不明确，先列出任务。"
        "若用户要求汇总，先查询相关任务；只依据已经取得的真实结果，未完成则如实说明。"
        "普通问题直接回答，不必启动任务。样本是虚构教学数据。使用中文。"
    ),
)
