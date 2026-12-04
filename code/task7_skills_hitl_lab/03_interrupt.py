"""实验 3：不使用 LLM，直接验证 interrupt、节点重放和状态分支。"""
import argparse
from typing import TypedDict
from uuid import uuid4

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


class State(TypedDict):
    approved: bool
    status: str


def run(approved: bool):
    log = []  # 仅用于观察节点重放；不会被 Checkpointer 保存。

    def review(state: State):
        log.append("review_enter")  # 教学日志，可重放；不要在此发送邮件等。
        answer = interrupt({"question": "是否发布报告？"})
        return {"approved": answer is True}

    def publish(state: State):
        # 独立执行节点；仍需检查条件，实际系统还应有幂等键。
        if state["approved"] is not True:
            raise RuntimeError("未审批，不允许发布")
        log.append("publish")
        return {"status": "simulated_published"}

    def reject(state: State):
        return {"status": "rejected"}

    def route(state: State):
        return "publish" if state["approved"] else "reject"

    builder = StateGraph(State)
    builder.add_node("review", review)
    builder.add_node("publish", publish)
    builder.add_node("reject", reject)
    builder.add_edge(START, "review")
    builder.add_conditional_edges("review", route, {"publish": "publish", "reject": "reject"})
    builder.add_edge("publish", END)
    builder.add_edge("reject", END)
    graph = builder.compile(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": uuid4().hex}}
    result = graph.invoke({"approved": False, "status": "draft"}, config=config, version="v2")
    assert len(result.interrupts) == 1 and log == ["review_enter"]
    print("暂停负载：", result.interrupts[0].value)
    print("暂停节点：", graph.get_state(config).next)
    result = graph.invoke(Command(resume=approved), config=config, version="v2")
    expected = ["review_enter", "review_enter"] + (["publish"] if approved else [])
    assert not result.interrupts and log == expected
    assert result.value["status"] == ("simulated_published" if approved else "rejected")
    print("恢复日志：", log, "最终状态：", result.value)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        run(True)
        run(False)
    else:
        # 审批选择在首次中断之后收集才是真实交互；本实验先指定恢复值，专注验证重放。
        run(False)
        print("默认演示拒绝分支；--self-test 同时验证批准与拒绝分支。")
