"""实验 02：同一逻辑路径写入两种后端，比较存储位置与线程隔离。"""  # 模块文档字符串：对比两种后端在存储位置与线程隔离上的差异

from deepagents import create_deep_agent  # 导入 create_deep_agent，用于创建深度 Agent
from deepagents.backends import FilesystemBackend, StateBackend  # 导入磁盘后端与 State 后端
from langgraph.checkpoint.memory import InMemorySaver  # 导入内存检查点

from common import WORKSPACE, append_record, build_model, invoke_tool  # 导入公共常量与函数

virtual_path = "/notes/backend_compare.md"  # Agent 看见的逻辑路径
fs_root = WORKSPACE / "filesystem"     # 真正的物理根目录（不包含密钥）
fs_root.mkdir(parents=True, exist_ok=True)  # 创建物理根目录
physical_path = fs_root / "notes" / "backend_compare.md"  # 逻辑路径映射后的真实物理文件路径

model = build_model()  # 构建大模型实例，供两种后端复用

# A：StateBackend。只保存到当前线程 State。
state_agent = create_deep_agent(  # 创建使用 StateBackend 的 Agent
    model=model,  # 复用同一模型
    backend=StateBackend(),  # 使用 State 后端，文件只保存在线程 State 中
    checkpointer=InMemorySaver(),  # 使用内存检查点
)  # 创建结束
state_result, _ = invoke_tool(  # 调用写入工具，忽略返回值中的 recent
    state_agent,  # 目标 Agent
    f"请调用 write_file，把 STATE_ONLY_123 写入 {virtual_path}。",  # 提示词：写入标记内容
    "write_file", thread_id="task3-state-A",  # 期望工具名与线程 ID
)  # 调用结束
state_contains = virtual_path in state_result.get("files", {})  # 判断 State 结果中是否含目标文件
assert state_contains, "State 写入未成功"  # 断言 State 写入成功
assert "STATE_ONLY_123" in str(state_result["files"][virtual_path]), "State 写入内容不正确"  # 断言写入内容正确

# 用一个全新的 thread_id 观察隔离；此时不需要再次调用大模型。
fresh_config = {"configurable": {"thread_id": "task3-state-B"}}  # 构造新线程配置
fresh_files = state_agent.get_state(fresh_config).values.get("files", {})  # 读取新线程的 State 文件字典
assert virtual_path not in fresh_files, "新线程意外继承了旧线程文件"  # 断言新线程无旧文件，验证线程隔离

# B：FilesystemBackend。相同的逻辑路径被映射到 fs_root 下的真实文件。
fs_agent = create_deep_agent(  # 创建使用 FilesystemBackend 的 Agent
    model=model,  # 复用同一模型
    backend=FilesystemBackend(root_dir=str(fs_root), virtual_mode=True),  # 磁盘后端：根目录指向 fs_root，启用虚拟路径模式
    checkpointer=InMemorySaver(),  # 供实验函数追踪当前线程的新增工具消息
)  # 创建结束
invoke_tool(  # 调用写入工具
    fs_agent,  # 目标 Agent
    f"请调用 write_file，把 FS_PERSISTS_456 写入 {virtual_path}。",  # 提示词：写入标记内容
    "write_file", thread_id="task3-filesystem",  # 期望工具名与线程 ID
)  # 调用结束
assert physical_path.is_file(), f"物理文件不存在：{physical_path}"  # 断言真实磁盘文件已生成
assert "FS_PERSISTS_456" in physical_path.read_text(encoding="utf-8")  # 断言磁盘文件内容含校验标记

print(f"State 线程 A 有文件：{state_contains}")  # 打印 State 线程 A 结果
print(f"State 新线程 B 有文件：{virtual_path in fresh_files}")  # 打印新线程 B 结果
print(f"Filesystem 实际路径：{physical_path}")  # 打印真实路径
append_record(  # 追加实验记录
    "实验 02：Backend 对比",  # 章节标题
    [  # 事实列表
        f"- 两种 Backend 使用相同逻辑路径：`{virtual_path}`",  # 事实：相同逻辑路径
        f"- StateBackend 线程 A 中存在：{state_contains}",  # 事实：线程 A 存在
        f"- StateBackend 新线程 B 中存在：{virtual_path in fresh_files}",  # 事实：线程 B 隔离
        f"- FilesystemBackend 真实路径：`{physical_path}`",  # 事实：真实路径
        f"- 真实磁盘文件存在：{physical_path.is_file()}",  # 事实：磁盘文件存在
        "- 重启后再运行 `python 04_verify_restart.py` 验证物理文件保留",  # 提示后续验证步骤
    ],  # 事实列表结束
)  # 记录调用结束
