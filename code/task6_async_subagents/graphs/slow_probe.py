"""第一阶段：不使用 LLM 的可控 LangGraph，隔离异步调度问题。"""
import asyncio
import os
from datetime import datetime, timezone

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import END, START, MessagesState, StateGraph


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


async def slow_work(state: MessagesState):
    tasks = [m.content for m in state["messages"] if isinstance(m, HumanMessage)]
    label = str(tasks[-1]) if tasks else "no task"
    delay = float(os.getenv("DEMO_DELAY_SECONDS", "45"))
    started = now()
    print(f"[probe START] {started} {label}", flush=True)
    try:
        await asyncio.sleep(delay)
    except asyncio.CancelledError:
        print(f"[probe CANCEL] {now()} {label}", flush=True)
        raise
    ended = now()
    print(f"[probe END] {ended} {label}", flush=True)
    return {"messages": [AIMessage(content=f"模拟任务完成\n最新指令: {label}\n已提交的用户消息数: {len(tasks)}\nSTART={started}\nEND={ended}")]}


builder = StateGraph(MessagesState)
builder.add_node("slow_work", slow_work)
builder.add_edge(START, "slow_work")
builder.add_edge("slow_work", END)
graph = builder.compile()
