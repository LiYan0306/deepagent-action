# **Task4：任务规划与中间件核心知识点**

1\. **Agent Middleware（中间件）**：通过 Hook 介入 Agent 的运行生命周期，实现任务规划、上下文管理、异常重试和运行控制等能力。

2\. **TodoListMiddleware（任务规划）**：通过 `write_todos` 工具维护 State 中的 `todos` 字段，实现任务拆解和进度追踪，但不强制执行顺序，也不保证任务真正完成。

3\. **SubAgent（子 Agent）**：通过 `subagents` 注册具有独立 Prompt、模型调用循环和工具配置的子 Agent，实现专业化分工与上下文隔离，主 Agent 通过 `task` 工具进行任务委派。

4\. **Tools 与 SubAgent 的选择**：能够通过明确程序逻辑完成的操作优先使用 Tool，需要自主决策、动态规划或独立上下文的复杂任务可以交给 SubAgent，判断依据不是程序复杂度，而是任务的自主性需求。

5\. **Context Engineering（上下文工程）**：通过文件卸载、按需读取、历史摘要和子 Agent 上下文隔离，控制模型实际接收的信息量，提高长程任务执行能力。

6\. **SummarizationMiddleware（摘要中间件）**：达到 `trigger` 阈值后压缩历史消息并根据 `keep` 保留近期信息，Deep Agents 还支持将被压缩的历史卸载至 Backend。

7\. **Retry 与 Fallback（容错机制）**：`ToolRetryMiddleware` 和 `ModelRetryMiddleware` 分别处理工具与模型的异常重试，`ModelFallbackMiddleware` 则在模型调用失败时尝试备用模型，同时需要注意重复执行的副作用及重试机制叠加。

8\. **CallLimit（调用限制）**：通过 `ToolCallLimitMiddleware` 和 `ModelCallLimitMiddleware` 限制工具与模型调用次数，其中 `run_limit` 控制单次运行预算，`thread_limit` 控制同一线程的累计预算。

9\. **Memory 与 Skills（专业知识）**：Memory 通过 `AGENTS.md` 提供长期工作规范，Skills 通过按需读取 `SKILL.md` 提供特定任务的专业知识与执行指导。

10\. `agent.invoke()`**（执行任务）**：启动 Agent 的模型、工具和中间件执行循环，默认返回运行结束后的输出状态字典，而不仅仅是模型的最终回复。

11\. `agent.get_state(config)`**（状态查询）**：不调用模型和工具，直接读取指定线程已保存的 `StateSnapshot`，其中 `.values` 是实际状态数据，`.next` 是下一步待执行的图节点。

12\. `nonlocal`**&#x20;与 Closure（闭包）**：`nonlocal` 允许内部函数重新绑定外层函数中已定义的变量，从而实现多个工具之间的数据共享，但这些 Python 变量不属于 Agent State。

13\. **Checkpointer 与&#x20;**`thread_id`**（状态接续）**：Checkpointer 负责保存和恢复 Agent State，使用相同的检查点存储和 `thread_id` 可以让多次 `invoke()` 接续已有状态，而不要求必须使用同一个 Agent 对象。

14\. **SQLite 与 SqliteSaver（持久化）**：SQLite 是无需独立数据库服务器的嵌入式关系型数据库，`SqliteSaver` 利用它将检查点持久化至磁盘，解决 `InMemorySaver` 在进程退出后状态丢失的问题。

15\. **Agent 状态与业务数据的区别**：Checkpointer 只负责框架管理的状态，普通 Python 变量、外部文件和业务数据需要独立保存与恢复，因此状态持久化不等于完整的任务断点续跑。

**Task4 核心工程思想：** 将自主判断交给 Agent，将确定性操作交给 Tools，将专业任务交给 SubAgent，将运行机制交给 Middleware，将专业知识交给 Memory 和 Skills，将状态持久化交给 Checkpointer，并通过程序化验收确保实际产物的可靠性。