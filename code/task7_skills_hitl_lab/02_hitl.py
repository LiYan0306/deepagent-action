"""实验 2：四种决策、条件审批、批量审批。默认脚本模型，交互需人工选择。"""
import argparse

from deepagents import create_deep_agent
from langchain.agents.middleware import ToolCallRequest
from langchain.tools import tool
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import MemorySaver

from common import batch, call, make_model, new_config, require, resume_reviews, start, tool_results


def make_tools(log):
    # 所有副作用都模拟在内存列表；日志是本进程验收依据，不是生产审计。
    @tool
    def send_report(recipient: str, report: str) -> str:
        """模拟发送调研报告，收件人限 team@example.com 或 review@example.com。"""
        if recipient not in {"team@example.com", "review@example.com"} or not report.strip():
            raise ValueError("收件人或报告不符合演示规则")
        log.append(("send_report", recipient))
        return f"模拟发送成功：{recipient}（未发送真实邮件）"

    @tool
    def ask_user(question: str) -> str:
        """向人类收集信息；只能通过 respond 返回，函数体不应执行。"""
        raise RuntimeError("ask_user 应被人工 respond 代替")

    @tool
    def run_experiment(duration_minutes: int) -> str:
        """模拟运行 GPU 实验，时长必须为 1–120 分钟。"""
        if type(duration_minutes) is not int or not 1 <= duration_minutes <= 120:
            raise ValueError("实验时长超出硬限制")
        log.append(("run_experiment", duration_minutes))
        return f"模拟实验 {duration_minutes} 分钟（未启动 GPU）"

    return [send_report, ask_user, run_experiment]


def needs_review(request: ToolCallRequest) -> bool:
    # 无副作用谓词。即使批准，实际工具仍需检查 120 分钟硬上限。
    minutes = request.tool_call["args"].get("duration_minutes")
    return type(minutes) is not int or minutes <= 0 or minutes > 30


POLICY = {
    "send_report": {"allowed_decisions": ["approve", "edit", "reject"]},
    "ask_user": {"allowed_decisions": ["respond"]},
    "run_experiment": {"allowed_decisions": ["approve", "reject"], "when": needs_review},
}


def run_case(case, live=False, decision=None):
    log = []
    mail = dict(recipient="team@example.com", report="示例论文调研报告")
    cases = {
        "mail": (call("send_report", **mail), "调用 send_report 模拟发送报告给 team@example.com。"),
        "ask": (call("ask_user", question="使用哪个数据集？"), "调用 ask_user 询问使用哪个数据集。"),
        "short": (call("run_experiment", duration_minutes=10), "调用 run_experiment 模拟运行10分钟。"),
        "long": (call("run_experiment", duration_minutes=60), "调用 run_experiment 模拟运行60分钟。"),
        "batch": (batch(("send_report", mail), ("run_experiment", {"duration_minutes": 60})),
                  "在同一轮请求发送报告和运行60分钟实验。"),
    }
    request, prompt = cases[case]
    agent = create_deep_agent(model=make_model(live, [request, AIMessage(content="演示结束，以工具日志为准。")]),
                              tools=make_tools(log), interrupt_on=POLICY,
                              system_prompt="教学助手。按用户要求调用工具一次；拒绝后不重试。",
                              checkpointer=MemorySaver())
    config = new_config()
    result = start(agent, prompt, config)
    print("暂停前真实日志：", log)
    if not live:
        require(bool(result.interrupts) == (case != "short"), "中断条件与预期不符")
        if case != "short":
            require(not log, "敏感工具在批准前执行了")
        if case == "batch":
            require(len(result.interrupts) == 1 and len(result.interrupts[0].value["action_requests"]) == 2,
                    "未出现预期的单中断双动作批次")
    # --self-test 使用显式测试决策；普通运行通过用户交互获得决策。
    if decision is None:
        result = resume_reviews(agent, result, config)
    else:
        result = resume_reviews(agent, result, config, lambda action, allowed: decision(action))
    print("完成后真实日志：", log)
    print("工具结果：", [m.content for m in tool_results(result)])
    return log, result


def self_test():
    approve = lambda _: {"type": "approve"}
    reject = lambda _: {"type": "reject", "message": "测试拒绝，不重试"}
    def edit(action):
        args = action.get("arguments", action.get("args", {}))
        return {"type": "edit", "edited_action": {"name": action["name"],
                                                  "args": {**args, "recipient": "review@example.com"}}}
    require(run_case("mail", decision=approve)[0] == [("send_report", "team@example.com")], "approve 失败")
    require(run_case("mail", decision=edit)[0] == [("send_report", "review@example.com")], "edit 失败")
    require(run_case("mail", decision=reject)[0] == [], "reject 失败")
    log, result = run_case("ask", decision=lambda _: {"type": "respond", "message": "COCO 2017"})
    require(not log and any("COCO 2017" in str(m.content) for m in tool_results(result)), "respond 失败")
    require(run_case("short", decision=reject)[0] == [("run_experiment", 10)], "when 放行失败")
    require(run_case("long", decision=reject)[0] == [], "when 拦截失败")
    require(run_case("long", decision=approve)[0] == [("run_experiment", 60)], "长实验批准失败")
    require(run_case("batch", decision=lambda a: approve(a) if a["name"] == "send_report" else reject(a))[0]
            == [("send_report", "team@example.com")], "批量审批失败")
    print("[验收] 8 个 HITL 场景全部通过")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=["mail", "ask", "short", "long", "batch"], default="mail")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        if args.live:
            parser.error("--self-test 仅支持可预测的脚本模型")
        self_test()
    else:
        run_case(args.case, args.live)
