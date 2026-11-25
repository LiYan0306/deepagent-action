"""独立进程验收：不调用模型，直接读取 SQLite 中的真实 Agent State。"""
import json  # 读取上次成功调研的路径与线程信息
from langgraph.checkpoint.sqlite import SqliteSaver  # 重开上一次使用的数据库
from common import ROOT, RESULTS, append_record, config_for, require


def main():
    pointer = RESULTS / "latest_success.json"
    require(pointer.is_file(), "尚无成功调研记录，请先运行 05_multimodal_research.py")
    meta = json.loads(pointer.read_text(encoding="utf-8"))
    db = ROOT / meta["checkpoint"]
    require(db.is_file(), "检查点数据库不存在")
    with SqliteSaver.from_conn_string(str(db)) as saver:
        saved = saver.get_tuple(config_for(meta["thread_id"]))  # 直接读取已保存 checkpoint，无需构建模型
        require(saved is not None, "未找到该 thread_id 的 checkpoint")
        state = saved.checkpoint["channel_values"]  # LangGraph 底层保存的 State 通道
        todos = state.get("todos", [])
        messages = state.get("messages", [])
        require(bool(todos) and all(t["status"] == "completed" for t in todos), "恢复的任务清单不完整")
        require(bool(messages), "未恢复消息历史")
    require((ROOT / meta["report"]).is_file(), "磁盘报告不存在")
    require((ROOT / meta["sources"]).is_file(), "原始来源不存在")
    print("恢复线程：", meta["thread_id"])
    print("恢复 todos：", todos)
    print("恢复消息数：", len(messages))
    append_record("06 SQLite Checkpointer", [f"新进程读取线程 {meta['thread_id']}",
                  f"恢复 {len(todos)} 项任务、{len(messages)} 条消息", "磁盘报告与原始来源仍存在"])


if __name__ == "__main__":
    main()
