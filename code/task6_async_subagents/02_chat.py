"""交互式主 Agent 客户端：每次输入启动一个主 Agent run，复用同一 thread。"""
import asyncio
import json
import os
import time

from langgraph_sdk import get_client

URL = os.getenv("AGENT_SERVER_URL", "http://127.0.0.1:2024")


def dump(value):
    return json.dumps(value, ensure_ascii=False, default=str)


async def main():
    client = get_client(url=URL)
    tid = os.getenv("SUPERVISOR_THREAD_ID") or (await client.threads.create())["thread_id"]
    print("主 Agent thread_id:", tid)
    print("输入 /state 查看任务元数据，/quit 退出客户端（不会取消后台任务）。")
    while True:
        try:
            question = (await asyncio.to_thread(input, "\n你 > ")).strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question == "/quit":
            break
        if question == "/state":
            state = await client.threads.get_state(tid)
            values = state.get("values", {})
            print("状态字段:", list(values))
            print("async_tasks:", dump(values.get("async_tasks", {})))
            continue
        if not question:
            continue
        started = time.monotonic()
        try:
            before = await client.threads.get_state(tid)
            old = {m.get("id") for m in before.get("values", {}).get("messages", []) if m.get("id")}
            result = await client.runs.wait(tid, "supervisor", input={"messages": [{"role": "user", "content": question}]})
        except Exception as exc:
            print("调用失败:", type(exc).__name__, str(exc))
            continue
        if not isinstance(result, dict) or "messages" not in result:
            print("非预期响应:", dump(result))
            continue
        messages = result["messages"]
        # 从本轮最后一条用户输入起展示，不依赖历史消息长度（可能被压缩）。
        cutoff = max((i for i, m in enumerate(messages) if m.get("type", m.get("role")) in ("human", "user")), default=-1)
        for m in messages[cutoff+1:]:
            if m.get("id") and m["id"] in old:
                continue
            kind = m.get("type", m.get("role"))
            if m.get("tool_calls"):
                print("[工具调用]", dump(m["tool_calls"]))
            if kind == "tool":
                print("[工具返回]", m.get("name"), dump(m.get("content")))
            elif kind in ("ai", "assistant") and m.get("content"):
                print("主 Agent >", m["content"])
        print(f"本轮主 Agent 耗时 {time.monotonic()-started:.2f}s")


if __name__ == "__main__":
    asyncio.run(main())
