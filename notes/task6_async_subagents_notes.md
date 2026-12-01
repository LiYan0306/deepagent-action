# Task 6：异步子 Agent 核心知识归档

## 一、核心知识点

1. **异步子 Agent**：主 Agent 启动子任务后，无需等待任务完成即可继续处理其他工作，并能管理子任务的生命周期。
2. **Agent Protocol**：规定如何调用 Agent，以及如何启动、查询、更新和取消任务的接口协议。
3. **Agent Server**：负责加载 Agent、执行任务、并发调度及状态管理的服务端。
4. **LangGraph SDK**：用于调用 Agent Server 的客户端工具库。
5. **AsyncSubAgent**：异步子 Agent 的配置声明，通过 `name`、`description`、`graph_id` 等参数引用实际执行任务的 Graph。
6. **ASGI 传输**：不传入 `url`，通过进程内接口调用同部署的子 Agent。
7. **HTTP 传输**：传入 `url`，通过 HTTP 请求调用指定 Agent Server 中的子 Agent。
8. **langgraph.json**：Agent Server 的部署配置文件，用于注册 Graph、声明依赖和指定环境变量文件。
9. **Thread 与 Run**：Thread 表示独立会话及其状态，Run 表示该会话上的一次具体执行。
10. **AsyncSubAgentMiddleware**：在本课程所用版本中，使用 `create_deep_agent()` 传入 `AsyncSubAgent` 时，自动配置异步任务管理中间件及相关工具。
11. **异步不等于并行**：异步子 Agent 的核心价值是非阻塞式任务委派和独立的任务生命周期管理。
12. **开发者无需自行实现底层异步调度机制**，但仍需考虑业务工具自身的阻塞操作和并发安全。

## 二、作为开发者的四个核心步骤

### Step 1：定义实际执行任务的子 Agent

使用 `create_agent()`、`create_deep_agent()` 或 `StateGraph` 定义子任务执行逻辑。

```python
# researcher.py
from deepagents import create_deep_agent

researcher = create_deep_agent(
    model=model,
    tools=[search_papers],
    system_prompt="你负责论文调研",
)
```

### Step 2：定义 AsyncSubAgent 并加入主 Agent

```python
# supervisor.py
from deepagents import AsyncSubAgent, create_deep_agent

subagent = AsyncSubAgent(
    name="researcher",
    description="负责耗时较长的论文调研任务",
    graph_id="researcher",
    # url="http://其他Agent服务地址:2024"
)

supervisor = create_deep_agent(
    model=model,
    subagents=[subagent],
)
```

| 参数 | 作用 |
| --- | --- |
| `name` | 主 Agent 识别子 Agent 的名称 |
| `description` | 告诉主 Agent 何时使用该子 Agent |
| `graph_id` | 指向服务端注册的 Graph |
| `url` | 可选，指定 Agent Server 地址 |

### Step 3：配置 langgraph.json

注册主 Agent 和子 Agent，使 Agent Server 能够加载它们。

```json
{
    "dependencies": ["."],
    "graphs": {
        "supervisor": "./supervisor.py:supervisor",
        "researcher": "./researcher.py:researcher"
    },
    "env": ".env"
}
```

注册格式：

```text
"graph_id": "Python文件路径:Graph对象名称"
```

注意：`AsyncSubAgent` 的 `graph_id` 必须与目标服务端的注册名称对应。

### Step 4：启动服务并调用

启动 Agent Server：

```bash
langgraph dev
```

通过 LangGraph SDK 调用主 Agent：

```python
from langgraph_sdk import get_client

client = get_client(url="http://127.0.0.1:2024")

thread = await client.threads.create()

result = await client.runs.wait(
    thread["thread_id"],
    "supervisor",
    input={
        "messages": [
            {
                "role": "user",
                "content": "启动一个异步论文调研任务"
            }
        ]
    },
)
```

> 以上为核心用法示例，省略了模型、业务工具定义及 `async main()` 等外围代码，并非可直接独立运行的完整程序。`runs.wait()` 等待的是本次主 Agent Run 完成，不代表后台子任务也已完成。

## 三、五个核心异步任务管理工具

以下工具由中间件自动提供，无需开发者手动实现。

| 工具 | 作用 |
| --- | --- |
| `start_async_task` | 启动后台任务 |
| `check_async_task` | 查询任务状态及结果 |
| `list_async_tasks` | 列出已跟踪的异步任务 |
| `update_async_task` | 更新任务指令 |
| `cancel_async_task` | 请求取消任务 |

开发者主要通过合理的 `description` 和 `system_prompt`，引导主 Agent 正确选择子 Agent 和调用管理工具。

## 四、整体运行机制

```text
用户 / LangGraph SDK
        |
        v
Agent Server（承载主 Agent 与子 Agent）
        |
        v
主 Agent（任务规划与委派）
        |
        v
AsyncSubAgentMiddleware（异步任务管理工具）
        |
        v
Agent Server（调度、Thread、Run、状态管理）
        |
        +----------+----------+
        v          v          v
    子 Agent A  子 Agent B  子 Agent C
      独立执行    独立执行    独立执行
```

## 五、最终总结

| 负责方 | 核心职责 |
| --- | --- |
| 开发者 | 设计 Agent、业务工具、任务分工、注册及部署配置 |
| Deep Agents | 提供异步子 Agent 配置、中间件及任务管理工具 |
| LangGraph Agent Server | 实际任务执行、并发调度、会话及状态管理 |

**本章的核心不是学习如何实现异步执行机制，而是学习如何利用框架已经封装好的异步能力，构建合理、高效的多 Agent 协作系统。**
