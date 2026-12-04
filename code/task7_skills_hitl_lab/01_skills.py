"""实验 1：Skill 发现、按需资源读取、三种 Backend、确定性评分。"""
import argparse
from contextlib import ExitStack

from deepagents import FilesystemPermission, create_deep_agent
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import MemorySaver

from common import make_model, new_config, start
from skill_support import PROMPT, prepare_backend, score_reproducibility, skill_replies, verify_skill


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=["state", "disk", "store"], default="state")
    parser.add_argument("--live", action="store_true", help="使用 .env 中的真实模型")
    args = parser.parse_args()
    with ExitStack() as stack:
        backend_kwargs, state = prepare_backend(args.backend, stack)
        agent = create_deep_agent(
            model=make_model(args.live, skill_replies() + [AIMessage(content="演示结束，检查工具日志。")]),
            tools=[score_reproducibility], skills=["/skills/"],
            permissions=[FilesystemPermission(operations=["write"], paths=["/skills/**"], mode="deny")],
            checkpointer=MemorySaver(), **backend_kwargs,
        )
        result = start(agent, PROMPT, new_config(), **state)
        # 真实模型可能漏选 Skill，验收失败时应分析消息，而不是假装成功。
        verify_skill(result)
        print(result.value["messages"][-1].content)


if __name__ == "__main__":
    main()
