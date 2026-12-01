"""不用主 Agent 模型，直接验证 Server 的后台调度与两个 run 的时间重叠。"""
import asyncio
import json
import os
import time
from datetime import datetime

from langgraph_sdk import get_client

URL = os.getenv("AGENT_SERVER_URL", "http://127.0.0.1:2024")


async def main():
    client = get_client(url=URL)
    start = time.monotonic()
    threads = await asyncio.gather(client.threads.create(), client.threads.create())
    ids = [t["thread_id"] for t in threads]
    runs = await asyncio.gather(*[
        client.runs.create(tid, "slow_probe", input={"messages": [{"role": "user", "content": f"SDK-probe-{i}"}]})
        for i, tid in enumerate(ids, 1)
    ])
    print(f"提交两项任务耗时 {time.monotonic()-start:.2f}s（非完成耗时）")
    pairs = list(zip(ids, [r["run_id"] for r in runs]))
    for tid, rid in pairs:
        print("thread_id:", tid, "run_id:", rid)
    results = await asyncio.gather(*[client.runs.join(tid, rid) for tid, rid in pairs])
    print(f"全部返回耗时 {time.monotonic()-start:.2f}s")
    times = []
    for result in results:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        content = result["messages"][-1]["content"]
        fields = dict(line.split("=", 1) for line in content.splitlines() if line.startswith(("START=", "END=")))
        times.append((datetime.fromisoformat(fields["START"]), datetime.fromisoformat(fields["END"])))
    overlap = min(end for _, end in times) > max(begin for begin, _ in times)
    print("两个任务执行区间是否重叠:", overlap)
    if not overlap:
        raise SystemExit("未观察到并发，检查 worker slots 和服务器日志。")


if __name__ == "__main__":
    asyncio.run(main())
