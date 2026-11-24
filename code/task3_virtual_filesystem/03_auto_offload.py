"""实验 03：制造较大的自定义工具输出，观察 FilesystemMiddleware 自动卸载。"""  # 模块文档字符串：验证大工具结果被中间件自动卸载到磁盘

import re  # 导入正则模块，用于解析卸载通知中的虚拟路径
from pathlib import Path  # 导入 Path，用于路径校验与解析

from deepagents.backends import FilesystemBackend  # 导入磁盘后端
from deepagents.middleware import FilesystemMiddleware  # 导入文件系统中间件，负责自动卸载过大的工具结果
from langchain.agents import create_agent  # 导入 create_agent，用于手动组装 Agent
from langchain_core.messages import ToolMessage  # 导入 ToolMessage，用于识别工具消息
from langchain_core.tools import tool  # 导入 tool 装饰器，用于把函数注册为可调用工具

from common import WORKSPACE, append_record, build_model  # 导入公共常量与函数

OFFLOAD_ROOT = WORKSPACE / "offload"  # 卸载文件存放的根目录
OFFLOAD_ROOT.mkdir(parents=True, exist_ok=True)  # 创建卸载根目录
THRESHOLD = 800  # 教学阈值：默认 20,000 tokens，本实验故意调低以省 API 成本


@tool  # 用 @tool 装饰器把函数注册为 Agent 可调用的工具
def generate_large_report() -> str:  # 定义生成大报告的工具函数，返回字符串
    """Generate a large deterministic research log for testing tool-result offloading."""  # 工具描述：供模型理解工具用途
    # 模型只获取工具调用描述；长文本在本地工具内产生，不占工具调用的 prompt。
    return "\n".join(  # 用换行拼接 300 行文本并返回
        f"line-{i:04d} CONTEXT_ENGINEERING 论文调研记录："  # 每行前缀：补零的行号与关键词
        + "检索、筛选、归档、总结；" * 8  # 每行重复 8 次短语，制造较大输出
        for i in range(300)  # 生成 300 行
    )  # 拼接与返回结束


# 为了准确控制卸载阈值，直接用 create_agent 手动挂载同一个文件系统中间件。
# create_deep_agent 本身也会挂载此中间件；这里避免重复注册工具。
agent = create_agent(  # 手动创建 Agent 以精确控制中间件配置
    model=build_model(),  # 传入大模型
    tools=[generate_large_report],  # 注册自定义的大报告生成工具
    middleware=[  # 中间件列表
        FilesystemMiddleware(  # 挂载文件系统中间件，负责大结果卸载
            backend=FilesystemBackend(root_dir=str(OFFLOAD_ROOT), virtual_mode=True),  # 后端指向卸载目录，启用虚拟路径模式
            tool_token_limit_before_evict=THRESHOLD,  # 设置触发卸载的 token 阈值
        ),  # 中间件配置结束
    ],  # 中间件列表结束
)  # Agent 创建结束

result = agent.invoke(  # 发起一次 Agent 调用
    {"messages": [{"role": "user", "content": (  # 用户消息：要求先调用工具
        "请务必先调用 generate_large_report 获取日志。"  # 提示词：先调用报告工具
        "如果工具结果提示已卸载，请不要一次性读取整个文件，"  # 提示词：不要整体读取
        "仅根据预览解释卸载发生了什么。"  # 提示词：仅根据预览解释
    )}]},  # 用户消息结束
    config={"recursion_limit": 16},  # 递归上限设为 16
)  # 调用结束
messages = [m for m in result["messages"] if isinstance(m, ToolMessage)]  # 筛出所有工具消息
report_msgs = [m for m in messages if m.name == "generate_large_report"]  # 筛出报告工具的消息
assert report_msgs, "模型没有调用 generate_large_report；请检查模型 tool-calling 能力"  # 断言确实调用了报告工具

# 验证工具消息确实被替换，不只根据 Agent 的回答推测。
content = report_msgs[-1].content  # 取最后一条报告工具消息的内容
assert isinstance(content, str)  # 断言内容是字符串
match = re.search(r"at this path: (/\S+)", content)  # 正则提取卸载通知中的虚拟路径
assert "Tool result too large" in content and match, (  # 断言内容含卸载提示且能提取到路径
    "未观察到卸载通知；请检查中间件、工具输出与阈值"  # 断言失败提示
)  # 断言结束
virtual_path = match.group(1)  # 提取到的虚拟路径
physical_path = (OFFLOAD_ROOT / virtual_path.lstrip("/")).resolve()  # 由虚拟路径映射出真实磁盘路径
assert physical_path.is_relative_to(OFFLOAD_ROOT.resolve())  # 断言真实路径仍在卸载根目录内，防路径越界
assert physical_path.is_file(), f"卸载文件不存在：{physical_path}"  # 断言卸载文件真实存在
file_content = physical_path.read_text(encoding="utf-8")  # 读取完整卸载文件内容
assert "line-0000" in file_content and "line-0299" in file_content  # 断言首尾行都在，说明完整保存

print(f"工具原始输出长度：{len(file_content)} 字符")  # 打印完整文件字符数
print(f"卸载后 ToolMessage 长度：{len(content)} 字符")  # 打印替换后消息字符数
print(f"虚拟文件路径：{virtual_path}")  # 打印逻辑引用路径
print(f"真实文件位置：{physical_path}")  # 打印真实落盘位置
print("卸载后的消息预览：\n", content[:1000])  # 打印消息预览前 1000 字符
append_record(  # 追加实验记录
    "实验 03：大结果自动卸载",  # 章节标题
    [  # 事实列表
        f"- 人为设置卸载阈值：{THRESHOLD} tokens（字符估算）",  # 事实：阈值
        f"- 原始工具结果：{len(file_content)} 字符",  # 事实：原始长度
        f"- 卸载后 ToolMessage：{len(content)} 字符",  # 事实：卸载后长度
        f"- 逻辑引用路径：`{virtual_path}`",  # 事实：逻辑路径
        f"- 真实落盘路径：`{physical_path}`",  # 事实：真实路径
        "- 已验证：前后标记都保存在完整文件中，模型侧接收到引用和预览",  # 事实：完整保存
        "- 需人工截图：LangSmith Trace 中工具执行及后续模型输入",  # 提示：需人工截图
    ],  # 事实列表结束
)  # 记录调用结束
