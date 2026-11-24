"""实验 01：模型必须实际调用 write_file → read_file → grep。"""  # 模块文档字符串：本实验验证模型真实调用三个文件工具

from deepagents import create_deep_agent  # 导入 create_deep_agent，用于创建内置文件工具的深度 Agent
from deepagents.backends import StateBackend  # 导入 StateBackend，将文件存于内存 State 而非真实磁盘
from langchain_core.messages import ToolMessage  # 导入 ToolMessage，用于识别工具返回消息
from langgraph.checkpoint.memory import InMemorySaver  # 导入 InMemorySaver，进程内保存对话状态

from common import append_record, build_model, invoke_tool  # 从公共模块导入记录、建模、调用检查三个函数


agent = create_deep_agent(  # 创建深度 Agent 实例
    model=build_model(),  # 传入构建好的大模型
    backend=StateBackend(),  # 虚拟路径存于 LangGraph State，而非真实磁盘
    checkpointer=InMemorySaver(),  # 同一进程、同一 thread_id 可跨 invoke 复用 State
)  # Agent 创建结束
thread = "task3-file-tools"  # 定义本实验使用的线程 ID
path = "/notes/task3.md"  # 定义虚拟逻辑路径

steps = [  # 定义需要依次验证的“工具名 + 提示词”步骤列表
    (  # 步骤 1：写入文件
        "write_file",  # 期望调用的工具名
        f"请务必调用 write_file，在 {path} 创建笔记，内容严格为："  # 提示词开头：要求调用写入工具
        "Task3 文件系统实验\nCONTEXT_ENGINEERING=按需检索与分片读取\n"  # 要求写入的正文内容
        "然后简短确认。不要只在聊天中声称已经写入。",  # 提示词结尾：要求真实调用而非口头声称
    ),  # 步骤 1 结束
    ("read_file", f"请务必调用 read_file，读取 {path} 并确认其中的 CONTEXT_ENGINEERING。"),  # 步骤 2：读取并确认关键词
    (  # 步骤 3：搜索关键词
        "grep",  # 期望调用的工具名
        "请务必调用 grep，搜索关键词 CONTEXT_ENGINEERING，"  # 提示词开头：要求调用搜索工具
        "限定在 /notes 路径，output_mode 使用 content，然后报告匹配行。",  # 指定搜索范围与输出模式
    ),  # 步骤 3 结束
]  # 步骤列表结束

for tool_name, prompt in steps:  # 依次遍历每个验证步骤
    result, recent = invoke_tool(agent, prompt, tool_name, thread_id=thread)  # 发起任务并校验工具被成功调用
    if tool_name in {"read_file", "grep"}:  # 对读取与搜索步骤额外校验返回内容
        # 必须在工具的真实返回值中出现关键词，不接受模型口头声称“已读取”。
        responses = [m for m in recent if isinstance(m, ToolMessage) and m.name == tool_name]  # 筛出目标工具本次返回的消息
        assert any("CONTEXT_ENGINEERING" in str(m.content) for m in responses), (  # 断言返回内容含关键词
            f"{tool_name} 未返回预期内容"  # 断言失败时的提示信息
        )  # 断言结束
    print("最终回复：", str(result["messages"][-1].content)[:300])  # 打印模型最终回复的前 300 字符

# 最终在程序层检查 State，避免仅凭大模型自述判断实验成功。
files = result.get("files", {})  # 从结果中取出文件字典，默认空字典
assert path in files, f"State 中未找到 {path}；实际 keys={list(files)}"  # 断言 State 中存在目标文件
assert "CONTEXT_ENGINEERING" in str(files[path]), "State 文件内容不正确"  # 断言文件内容含关键词
print("State 文件列表：", list(files))  # 打印 State 中所有文件路径
append_record(  # 追加本次实验记录
    "实验 01：StateBackend 文件工具",  # 记录章节标题
    [  # 记录的事实列表
        "- 已确认工具调用：write_file、read_file、grep",  # 事实：三个工具均被调用
        f"- Agent 逻辑路径：`{path}`",  # 事实：逻辑路径
        f"- State 中存在：`{path in files}`",  # 事实：State 中是否存在
        "- 保存位置：LangGraph Agent State，不是操作系统的 /notes/task3.md",  # 事实：存储位置说明
    ],  # 事实列表结束
)  # 记录调用结束
