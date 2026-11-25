"""实验 04：模拟暂时性工具异常，观察 Retry 与调用次数限制。"""
from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, ToolRetryMiddleware, ToolCallLimitMiddleware
from langgraph.checkpoint.memory import InMemorySaver

from common import append_record, build_model, config_for, invoke, model_retry, require, require_tool, tool_calls


def main():
    attempts = 0  # 仅用于单个教学任务的计数器

    def flaky_lookup() -> str:
        """查询教学样例，首次执行模拟超时，后续成功。"""
        nonlocal attempts  # 修改外层函数的局部变量
        attempts += 1
        print("Python 工具实际执行次数：", attempts)
        if attempts == 1:
            raise TimeoutError("模拟首次调用超时")  # 异常交给中间件，不吞掉异常
        return "RETRY_SUCCESS：教学资料读取成功。"

    agent = create_agent(
        model=build_model(), tools=[flaky_lookup], checkpointer=InMemorySaver(),
        middleware=[
            ModelCallLimitMiddleware(run_limit=5, exit_behavior="error"),  # 模型循环预算
            ToolCallLimitMiddleware(run_limit=1, exit_behavior="error"),  # 逻辑工具调用预算（外层）
            ToolRetryMiddleware(
                tools=["flaky_lookup"], max_retries=2, retry_on=(TimeoutError,),
                initial_delay=0.1, jitter=False, on_failure="error",  # 教学使用短等待
            ),
            model_retry(),  # 真正的模型异常重试配置；本实验不人为制造模型故障
        ],
    )
    _, recent = invoke(agent, "只调用一次 flaky_lookup，得到工具结果后简短回复。", config_for("task4-retry"))
    require_tool(recent, "flaky_lookup")
    require(len(tool_calls(recent, "flaky_lookup")) == 1, "模型发起的工具调用不止一次")
    require(attempts == 2, "未观察到一次逻辑调用内部的两次实际执行")
    append_record("04 Reliability", ["1 次逻辑工具调用，2 次 Python 实际执行", "工具重试通过；模型重试和超限分支仅配置，未主动触发"])


if __name__ == "__main__":
    main()
