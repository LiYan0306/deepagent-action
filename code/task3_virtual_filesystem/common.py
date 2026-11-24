"""Task3 公共配置：集中管理模型连接、结果记录与 Agent 工具调用检查。"""  # 模块文档字符串：说明本模块统一负责模型连接、结果记录与工具调用检查

import os  # 导入 os，用于读取环境变量
from datetime import datetime  # 导入 datetime，用于给实验记录打时间戳
from pathlib import Path  # 导入 Path，用于跨平台处理文件路径

from dotenv import load_dotenv  # 导入 load_dotenv，用于加载 .env 环境变量
from langchain_core.messages import ToolMessage  # 导入 ToolMessage，用于识别工具返回消息
from langchain_openai import ChatOpenAI  # 导入 ChatOpenAI，作为 OpenAI 兼容的大模型客户端

ROOT = Path(__file__).resolve().parent  # 项目根目录：当前文件的绝对父目录
WORKSPACE = ROOT / "workspace"  # 工作区目录，存放实验产生的真实文件
RESULTS = ROOT / "results"  # 结果目录，存放实验记录文件
for directory in (WORKSPACE, RESULTS):  # 遍历需要预先创建的两个目录
    directory.mkdir(parents=True, exist_ok=True)  # 递归创建目录；已存在则静默跳过

# 先读取项目已有 .env，避免把真实 API Key 复制进本实验文件夹。
# 已经 export 的变量优先（override=False）。
load_dotenv(ROOT.parent / ".env", override=False)  # 加载父目录 .env，不覆盖已有环境变量
load_dotenv(ROOT / ".env", override=False)  # 加载本目录 .env，不覆盖已有环境变量


def build_model() -> ChatOpenAI:  # 定义构建大模型实例的函数，返回类型为 ChatOpenAI
    """复用第 2 章的 OpenAI 兼容 API；缺少配置时明确报错。"""  # 函数文档字符串
    name = (os.getenv("AGENTSEEK_MODEL") or os.getenv("MODEL_NAME") or os.getenv("OPENAI_MODEL"))  # 依次尝试多个环境变量获取模型名，取第一个非空值
    base_url = os.getenv("OPENAI_BASE_URL") or os.getenv("OPENAI_API_BASE")  # 获取 OpenAI 兼容 API 地址，兼容两种变量名
    api_key = os.getenv("OPENAI_API_KEY")  # 获取 API Key
    missing = [key for key, val in {  # 构造配置键值对并过滤出值为空的项，生成缺失列表
        "MODEL_NAME": name,  # 缺失检查项：模型名
        "OPENAI_BASE_URL 或 OPENAI_API_BASE": base_url,  # 缺失检查项：API 地址
        "OPENAI_API_KEY": api_key,  # 缺失检查项：API Key
    }.items() if not val]  # 仅保留值为空的项
    if missing:  # 若存在缺失配置
        raise RuntimeError(  # 抛出运行时异常
            "缺少模型配置：" + "、".join(missing)  # 拼接并列出所有缺失项
            + "。请设置环境变量，或把这些变量加入项目根目录 .env。"  # 给出修复提示
        )  # 异常抛出结束
    # temperature=0 降低随机性，但模型是否按指令调用工具仍需实际验证。
    return ChatOpenAI(  # 构造并返回 ChatOpenAI 客户端
        model=name, base_url=base_url, api_key=api_key,  # 传入模型名、API 地址与密钥
        temperature=0, timeout=90, max_retries=2,  # 温度 0 降低随机性；超时 90 秒；最多重试 2 次
    )  # 客户端构造结束


def invoke_tool(agent, prompt: str, expected: str, *, thread_id: str):  # 定义工具调用检查函数：发起任务并校验指定工具被成功调用
    """发起一次 Agent 任务，并检查新产生的 ToolMessage，禁止假阳性。"""  # 函数文档字符串
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 18}  # 组装 LangGraph 配置：指定线程 ID 与递归上限
    old_count = len(agent.get_state(config).values.get("messages", []))  # 记录调用前的历史消息数量
    result = agent.invoke({"messages": [{"role": "user", "content": prompt}]}, config=config)  # 发起一次 Agent 调用，传入用户消息
    recent = result["messages"][old_count:]  # 截取本次调用新增的消息
    tools = [m for m in recent if isinstance(m, ToolMessage)]  # 过滤出本次新增的工具消息
    names = [m.name for m in tools]  # 提取这些工具消息对应的工具名列表
    print(f"请求调用 {expected} | 实际工具: {names}")  # 打印期望工具名与实际调用工具名对比
    if not any(m.name == expected and m.status != "error" for m in tools):  # 判断是否存在与期望一致且非错误状态的工具调用
        raise AssertionError(f"未确认成功调用 {expected}，请检查模型 tool-calling 能力和 Trace")  # 无成功调用则抛出断言错误
    return result, recent  # 返回完整结果与本次新增消息


def append_record(section: str, lines: list[str]) -> None:  # 定义实验记录追加函数，返回值为 None
    """保存简短实验事实；每次运行追加，避免覆盖先前验收证据。"""  # 函数文档字符串
    path = RESULTS / "experiment_record.md"  # 拼接实验记录文件的完整路径
    with path.open("a", encoding="utf-8") as handle:  # 以追加模式打开记录文件，使用 UTF-8 编码
        handle.write(f"\n## {section} ({datetime.now().astimezone().isoformat(timespec='seconds')})\n")  # 写入带本地时间戳的章节标题
        handle.write("\n".join(lines) + "\n")  # 将事实行用换行拼接后写入
    print(f"实验记录：{path}")  # 打印记录文件位置
