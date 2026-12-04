"""实验 4：Skill 指导复现检查，Tool 算分，HITL 审批发布。"""
import argparse
from contextlib import ExitStack

from deepagents import FilesystemPermission, create_deep_agent
from langchain.tools import tool
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import MemorySaver

from common import call, make_model, new_config, require, resume_reviews, start
from skill_support import PROMPT, prepare_backend, score_reproducibility, skill_replies, verify_skill


def run(live=False, test_decision=None):
    log = []

    @tool
    def publish_report(report: str) -> str:
        """模拟发布最终复现记录；只记内存日志，不会真实发布。"""
        if not report.strip() or len(report) > 5000:
            raise ValueError("报告为空或超出长度限制")
        log.append(report)
        return "模拟发布成功（仅内存日志）"

    with ExitStack() as stack:
        backend_kwargs, state = prepare_backend("state", stack)
        replies = skill_replies() + [
            call("publish_report", report="代码、依赖已确认；权重、输入输出未确认。2/4，未证明复现成功。"),
            AIMessage(content="演示结束，以发布工具日志为准。"),
        ]
        agent = create_deep_agent(
            model=make_model(live, replies),
            tools=[score_reproducibility, publish_report], skills=["/skills/"],
            permissions=[FilesystemPermission(operations=["write"], paths=["/skills/**"], mode="deny")],
            interrupt_on={"publish_report": {"allowed_decisions": ["approve", "reject"]}},
            system_prompt="按照适用 Skill 完成任务；发布被拒绝后不要重试。",
            checkpointer=MemorySaver(), **backend_kwargs,
        )
        config = new_config()
        result = start(agent, PROMPT + "生成后调用 publish_report 提交发布。", config, **state)
        require(bool(result.interrupts), "未触发发布审批，请检查模型是否调用了 publish_report")
        require(not log, "发布在审批前执行")
        verify_skill(result)
        print("[验收] 报告已进入待审批状态，发布日志为空")
        if test_decision is None:
            result = resume_reviews(agent, result, config)
        else:
            result = resume_reviews(agent, result, config, lambda a, allowed: test_decision)
        print("最终发布次数：", len(log), "发布记录：", log)
        print(result.value["messages"][-1].content)
        return len(log)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        if args.live:
            parser.error("--self-test 仅用于脚本模型")
        require(run(test_decision={"type": "reject", "message": "报告待补充证据"}) == 0, "拒绝发布失败")
        require(run(test_decision={"type": "approve"}) == 1, "批准发布失败")
        print("[验收] Skills + HITL 协作的两个分支通过")
    else:
        run(args.live)
