"""第二阶段：真实的模型驱动子 Agent，使用受控的教学数据。"""
import asyncio
import os
from datetime import datetime, timezone

from deepagents import create_deep_agent
from langchain_core.tools import tool

from common import build_model

# 虚构数据，演示论文流水线的工具调用；不是实际论文或实验结果。
PAPERS = {
    "A": "[虚构样本 A] 小目标检测：加入高分辨率特征分支；自报 AP_small 19.0→22.1。未提供随机种子或权重链接。",
    "B": "[虚构样本 B] 小目标检测：使用多尺度训练；自报 AP_small 20.5→23.0。未报告推理延迟，训练集划分未确认。",
}


@tool
async def read_paper(paper_id: str) -> str:
    """Read a simulated paper record by ID ('A' or 'B'). Returns only fixture evidence."""
    print(f"[read_paper START] {datetime.now(timezone.utc).isoformat()} {paper_id}", flush=True)
    await asyncio.sleep(float(os.getenv("WORKER_DELAY_SECONDS", "5")))
    result = PAPERS.get(paper_id.upper(), "不存在该样本；只能读取 A 或 B。")
    print(f"[read_paper END] {datetime.now(timezone.utc).isoformat()} {paper_id}", flush=True)
    return result


researcher = create_deep_agent(
    model=build_model(),
    tools=[read_paper],
    system_prompt=("你负责论文方法调研。必须用 read_paper 读取指定样本，未指定则读取 A 和 B。"
                   "输出方法、报告指标及证据局限。所有样本都是虚构教学数据，不得说是真实论文。"
                   "若收到后续要求，按最新要求修订结果。使用中文。"),
)

reviewer = create_deep_agent(
    model=build_model(),
    tools=[read_paper],
    system_prompt=("你负责论文复现可行性审查。必须用 read_paper 读取指定样本，未指定则读取 A 和 B。"
                   "输出已知信息、缺失项和复现准备清单；不确认的代码、权重和实验条件不得编造。"
                   "样本为虚构教学数据。若收到后续要求，按最新要求修订结果。使用中文。"),
)
