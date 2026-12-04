# Human-in-the-Loop — 核心知识、使用方法与注意事项

> 学习基准：Datawhale 第 9 章；目标接口版本：Deep Agents 0.7.15、LangChain 1.4.3、LangGraph 1.2.13。代码片段中的 `model`、业务工具等需要预先定义；可直接运行的练习见配套工程。

## 1. 核心概念与原理

**HITL 是在工作流执行过程中引入人工决策的中断、保存、决策、恢复机制。** 低风险任务自动执行，高风险任务审批，禁止的操作通过硬权限拒绝。

```text
LLM 生成 AIMessage（包含 tool_calls）
    ↓
HumanInTheLoopMiddleware（after_model）检查调用
    ├── 无需审批 → 执行 Tool
    └── 需要审批 → interrupt() → Checkpointer 保存运行状态
                          ↓
                  外部应用接收审批数据
                          ↓
                  人工提交 Command(resume=...)
                          ↓
                  恢复节点，处理决策
                          ↓
                  ToolMessage → LLM 继续推理
```

| 层次 | 组件 | 作用 |
| --- | --- | --- |
| Deep Agents | `interrupt_on` | 配置工具审批策略 |
| LangChain | `HumanInTheLoopMiddleware` | 识别审批对象、处理决策 |
| LangGraph | `interrupt()`、`Command` | 实现实际暂停和恢复 |
| 持久化 | Checkpointer + `thread_id` | 定位原运行状态 |
| 应用层 | CLI / Web / API | 展示审批、鉴权、校验与提交 |

LLM 生成 Tool Call 不等于执行 Python 函数。审批介入这两个阶段之间。内置中间件位于独立的 `after_model` 节点，恢复时通常不必重跑前一个模型节点；`PatchToolCallsMiddleware` 可修复不完整的工具调用消息历史。

## 2. 常规使用：interrupt_on

```python
from deepagents import create_deep_agent
from langgraph.checkpoint.memory import MemorySaver

agent = create_deep_agent(
    model=model,
    tools=[search_papers, send_report, ask_user],
    interrupt_on={
        "search_papers": False,
        "send_report": {"allowed_decisions": ["approve", "edit", "reject"]},
        "ask_user": {"allowed_decisions": ["respond"]},
    },
    checkpointer=MemorySaver(),
)
```

| 配置 | 含义 |
| --- | --- |
| `True` | 中断，允许该版本默认决策（四种） |
| `False` | 不通过此策略中断 |
| `{"allowed_decisions": [...]}` | 限制允许的决策 |
| 未配置工具 | 此策略不拦截；其他权限仍可能拦截 |

### 四种决策

| 决策 | 是否执行工具 | 语义 |
| --- | --- | --- |
| approve | 是 | 原参数执行 |
| edit | 是 | 修改后的完整参数执行 |
| reject | 否 | 返回拒绝反馈给模型 |
| respond | 否 | 人工提供成功的合成工具结果 |

```python
approve = {"type": "approve"}
edit = {
    "type": "edit",
    "edited_action": {
        "name": "send_report",
        "args": {"recipient": "team@example.com", "report": "完整报告"},
    },
}
reject = {"type": "reject", "message": "未通过审核，不要重试。"}
respond = {"type": "respond", "message": "使用 COCO 2017 数据集。"}
```

`edit` 应保留未变更参数，谨慎限制工具名称和允许修改的字段；实际工具仍需验证输入。`reject` 拒绝本次调用，不意味着整个 Agent 终止或以后永久禁止。`respond` 适合 `ask_user` 之类的占位工具，不应代替对发信、删除等副作用工具的拒绝。

## 3. 中断与恢复

```python
from uuid import uuid4
from langgraph.types import Command

config = {"configurable": {"thread_id": str(uuid4())}}
result = agent.invoke(
    {"messages": [{"role": "user", "content": "生成并发送调研报告"}]},
    config=config, version="v2",
)

if result.interrupts:
    intr = result.interrupts[0]
    payload = intr.value
    print(payload["action_requests"])
    print(payload["review_configs"])
    # 仅适用于恰好一个待审批动作；这里模拟人工选择
    if len(result.interrupts) == 1 and len(payload["action_requests"]) == 1:
        result = agent.invoke(
            Command(resume={"decisions": [{"type": "approve"}]}),
            config=config, version="v2",
        )
```

真实应用不应自动批准；应该先展示实际参数、校验选择。可能发生多轮中断，必须循环处理至完成或显式退出。`action_requests` 中的参数通常叫 `arguments`（兼容入口可能叫 `args`），而 `edited_action` 使用 `args`。

| 结果接口 | 默认 `invoke()` | `version="v2"` |
| --- | --- | --- |
| 暂停信息 | `result.get("__interrupt__")` | `result.interrupts` |
| 消息 | `result["messages"]` | `result.value["messages"]` |

批量审批：同一 Interrupt 内 `decisions` 数量、顺序与 `action_requests` 完全对应；多个独立 Interrupt 使用 ID 映射：

```python
Command(resume={
    interrupt_id_a: {"decisions": [{"type": "approve"}]},
    interrupt_id_b: {"decisions": [{"type": "reject", "message": "禁止发布"}]},
})
```

真实 ID 取自 `intr.id`，以上两个变量仅示意。不要只处理第一条中断，或把多个独立中断误当成一个工具列表。

## 4. Checkpointer、thread_id 与恢复原理

Checkpointer 保存图状态和执行恢复信息（消息、state 字段、后续节点与中断等）；不保存 Python 调用栈、全局变量、外部 GPU 作业或任意外部文件。

| Checkpointer | 特性 |
| --- | --- |
| MemorySaver | 进程内，适合学习测试 |
| SQLite Saver | 本地磁盘，适合单机持久化 |
| Postgres Saver | 可用于多进程服务化部署 |

恢复需要同一 `thread_id`、原有 Checkpoint、兼容的工作流定义和正确身份。线程 ID 不是认证凭证。状态调试：

```python
snapshot = agent.get_state(config)
print(snapshot.values)       # 图状态
print(snapshot.next)         # 后续节点
print(snapshot.interrupts)   # 当前中断
```

## 5. 底层 LangGraph interrupt()

```python
from langgraph.types import interrupt

def approval_node(state):
    print("进入节点")
    approved = interrupt({"question": "是否发布报告？"})
    return {"approved": approved is True}
```

首次运行触发特殊中断，运行时保存状态；外部 `Command(resume=True)` 后，节点从开头重新执行，对应的 `interrupt()` 返回 `True`。因此 `print` 会执行两次。**恢复的是图节点逻辑，不是从 Python 代码原暂停行接着跑。**

`interrupt_on` 用于标准工具审批；直接 `interrupt()` 可由开发者定义任意业务负载与恢复值，适用于阶段确认、输入收集、最终报告审核。

| 机制 | 主要用途 |
| --- | --- |
| `interrupt(payload)` | 动态业务中断，`Command(resume=value)` 恢复 |
| `input()` | 普通进程阻塞输入，不支持工作流持久化恢复 |
| `interrupt_before/after` | 静态节点断点，主要调试，通常 `invoke(None, ...)` 继续 |

自定义 Middleware 可在 `before_agent`（任务启动）、`after_model`（候选结果审核）等 Node-style Hook 内调用 `interrupt()`；复杂审批流程推荐独立 StateGraph 节点，便于明确执行边界。审稿时应防止候选草稿已经通过流式接口泄露给非审批者。

## 6. 进阶策略

### 条件审批 when

```python
from langchain.agents.middleware import ToolCallRequest

def needs_review(request: ToolCallRequest) -> bool:
    minutes = request.tool_call["args"].get("duration_minutes")
    return type(minutes) is not int or minutes <= 0 or minutes > 30

interrupt_on = {
    "run_experiment": {
        "allowed_decisions": ["approve", "reject"],
        "when": needs_review,
    }
}
```

`True` 中断，`False` 放行。条件谓词需稳定、无副作用，工具内部独立校验参数（例如实验时长上限）。按风险判定，不要在谓词中执行敏感操作。该接口在教程中要求 LangChain >= 1.3.3。

### 文件系统与子 Agent

```python
from deepagents import FilesystemPermission

permissions = [
    FilesystemPermission(operations=["write"], paths=["/reports/final/**"], mode="interrupt"),
    FilesystemPermission(operations=["write"], paths=["/secrets/**"], mode="deny"),
]
```

`allow`、`deny`、`interrupt` 用于路径和操作范围的控制，审批模式需要 Checkpointer；不要把只禁止写入理解为禁止读取。自定义同步子 Agent 应单独明确 `interrupt_on`；其子图中断可传播至父图。CompiledSubAgent 自己定义审批节点；独立 AsyncSubAgent 需按其服务器线程生命周期处理，不能假定与同步子图完全一致。

## 7. 必须遵守的开发规则

1. 不要用宽泛的 `try/except` 吞掉 `interrupt()` 的控制流异常。
2. 节点恢复会重放：中断前避免写数据库、发信、启动 GPU 作业等外部副作用；拆分审批与执行节点。
3. 同节点多个中断保持稳定顺序；复杂分支拆成独立节点；负载使用可序列化数据。
4. 外部操作即便放在审批后也可能因重试或故障重复发生；通过幂等键、唯一约束、事务及外部系统支持减少重复，不依赖 Checkpointer 实现 exactly-once。
5. 拒绝不等于回滚。审批应该发生在操作之前，权限校验在真正执行边界进行。
6. 限制 Tool 能力、Backend 和 Docker/OS 权限。不能通过提示词或 HITL 替代真正的隔离；谨慎启用 shell、解释器 PTC 和文件桥接等其他执行路径。
7. 服务端校验审批人身份、thread_id、interrupt_id、有效期、完整参数与决策类型，串行化或去重同一中断的审批，记录审计日志。恢复前重新验证业务状态、权限、资源限额。
8. 验收必须检查真实执行日志、工具结果和状态，不以 LLM 文字回复作为副作用发生的证明。

## 8. 论文调研流水线推荐配置

| 任务 | 策略 |
| --- | --- |
| 搜索、阅读、提取论文信息 | 自动执行 |
| 生成草稿与复现检查 | 自动执行 |
| 运行未知仓库代码 | 审批 + 独立沙箱 |
| 高成本 GPU 实验 | 条件审批 + 强制资源上限 |
| 发布报告、覆盖正式文件 | 审批 |
| 删除历史数据 | 审批 + 权限约束 |
| 修改宿主机配置 | 默认禁止 |

核心原则：**自动化与审批不是对立关系；模型负责提出方案，人类批准关键决策，程序与权限系统负责强制执行边界。**

配套工程：`02_hitl.py`（四种决策、条件及批量审批），`03_interrupt.py`（底层中断重放），`04_integration.py`（Skill 与 HITL 协作）。

## 参考

- [Datawhale 第 9 章](https://datawhalechina.github.io/deepagents-in-action/chapters/ch09-human-in-the-loop/)
- [Deep Agents HITL](https://docs.langchain.com/oss/python/deepagents/human-in-the-loop)
- [LangChain HITL](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)
- [LangGraph Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [Interpreters 安全边界](https://docs.langchain.com/oss/python/deepagents/interpreters)
