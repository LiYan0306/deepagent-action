# Skills — 核心知识、使用方法与注意事项

> 学习基准：Datawhale Deep Agents 实战第 7 章；配套实践统一以 Deep Agents 0.7.15、LangChain 1.4.3、LangGraph 1.2.13 为目标版本。以下代码片段中的 `model` 表示已配置的模型；独立运行代码见配套工程。

## 1. 核心概念

**Skill 是供 Agent 按需读取、复用的领域能力包，主要回答“这类任务应该怎样完成”。** 它由指令、参考知识、模板和可选脚本组成；不是一个自动执行的 Python 函数，也不是独立 Agent。

| 对象 | 解决的问题 | 使用时机 | 示例 |
| --- | --- | --- | --- |
| System Prompt | 身份、全局行为 | 每次模型推理的基础上下文 | 你是论文调研助手 |
| Memory（`AGENTS.md`） | 长期适用的项目规则、偏好 | 启动加载，持续影响模型 | 统一使用中文、禁止编造指标 |
| Skills | 特定任务的专业流程 | 摘要常驻，正文按需读取 | 论文复现检查流程 |
| Tools | 可执行的程序能力 | 模型需要执行具体操作时 | 搜索、计算、发邮件 |
| SubAgent | 委派相对独立的复杂任务 | 需要独立规划、工具或上下文时 | 代码审查 Agent |
| Checkpointer | 保存任务运行状态 | 中断恢复、多轮线程 | 保存 messages、state 文件 |
| Store | 存取跨线程数据 | 多任务共享或长期保存 | 团队技能库、用户偏好 |

Memory 在本章特指由 `memory` 参数加载的 `AGENTS.md`，不是 MemorySaver，也不等于所有长期记忆。Memory 文件本身的持久性由后端决定；不会因为聊天就自动写入该文件。

## 2. 标准目录与渐进式披露

```text
skills/
└── paper-review/
    ├── SKILL.md              # 必须：元数据与核心步骤
    ├── scripts/              # 可选：确定性代码
    │   └── score.py
    ├── references/           # 可选：详细依据、规范
    │   └── rubric.md
    └── assets/               # 可选：模板、静态数据
        └── report.md
```

`SKILL.md` 示例：

```markdown
---
name: paper-review
description: 当用户要求评估论文复现准备度时使用，按代码、权重、依赖、输入输出四项检查并生成报告。
---

# 论文复现准备度评估

1. 读取 references/rubric.md，确认评分口径。
2. 核对证据，未知项标记为未确认。
3. 调用 score_reproducibility 工具计算已确认项目数。
4. 根据 assets/report.md 组织输出，不编造实验结果。
```

- `name` 与目录名一致，1–64 字符；使用小写字母、数字、连字符，不以连字符起止或出现连续连字符。
- `description`（最多 1024 字符）说明能力和触发条件，是模型判断相关性的主要依据。
- 可选 `compatibility`、`license`、`metadata`；`allowed-tools` 是宿主支持程度不一的实验性字段，不是强制授权或自动注册工具的机制。

三级加载机制（Progressive Disclosure）：

1. 框架发现 Skill 并将名称、描述等摘要加入模型上下文。
2. 模型判断任务相关时，通常通过 `read_file` 读取完整 `SKILL.md`。
3. 根据正文指导，按需读参考资料、模板或调用可用执行能力。

**渐进式加载减少上下文占用，但匹配通常由 LLM 决定，不保证每次都选择正确的 Skill。** 对强制流程应使用代码、图节点或中间件约束，而不是只依赖指令。

## 3. 使用：三种 Backend

| Backend | 文件保存位置 | 跨线程共享 | 典型用途 |
| --- | --- | --- | --- |
| `FilesystemBackend` | 本地磁盘 | 共用根目录时可以 | 开发、版本管理 |
| `StateBackend` | 当前图 State | 默认不共享 | 临时技能、独立任务 |
| `StoreBackend` | LangGraph Store | 同 Store、同 namespace 可共享 | 团队库、租户隔离 |

### 3.1 FilesystemBackend

```python
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

agent = create_deep_agent(
    model=model,
    backend=FilesystemBackend(root_dir="./workspace", virtual_mode=True),
    skills=["/skills/"],
)
```

磁盘 `./workspace/skills/paper-review/SKILL.md` 对应虚拟路径 `/skills/paper-review/SKILL.md`。传入的是包含各 Skill 子目录的父目录，而不是 `SKILL.md` 本身。`skills` 不会替你创建文件；`virtual_mode` 不是宿主机进程沙箱。

### 3.2 StateBackend

```python
from deepagents import create_deep_agent
from deepagents.backends import StateBackend
from deepagents.backends.utils import create_file_data
from langgraph.checkpoint.memory import MemorySaver

agent = create_deep_agent(
    model=model, backend=StateBackend(),
    skills=["/skills/"], checkpointer=MemorySaver(),
)
config = {"configurable": {"thread_id": "paper-001"}}
result = agent.invoke({
    "messages": [{"role": "user", "content": "评估论文复现准备度"}],
    "files": {"/skills/paper-review/SKILL.md": create_file_data(skill_text)},
}, config=config)
```

`skill_text` 是完整 `SKILL.md` 的字符串。原始字符串必须先转换为后端规定的文件数据。同一线程可复用已保存文件，新线程需要初始化；`MemorySaver` 仅在当前进程内有效。

### 3.3 StoreBackend：store.put 与 namespace

```python
from deepagents import create_deep_agent
from deepagents.backends import StoreBackend
from deepagents.backends.utils import create_file_data
from langgraph.store.memory import InMemoryStore

store = InMemoryStore()
ns = ("skills", "team-a")
store.put(
    namespace=ns,
    key="/skills/paper-review/SKILL.md",
    value=create_file_data(skill_text),
)
agent = create_deep_agent(
    model=model,
    backend=StoreBackend(namespace=lambda runtime: ns),
    store=store,
    skills=["/skills/"],
)
item = store.get(ns, "/skills/paper-review/SKILL.md")
print(item.value)
```

`put(namespace, key, value)` 写入一个逻辑分区内的键值记录；相同 namespace 和 key 再次写入会更新记录。`namespace` 是元组形式的逻辑分组，不是磁盘目录；同名 key 可存在于不同 namespace。

```text
Store
├── ("skills", "team-a")
│   └── /skills/paper-review/SKILL.md → A 团队规范
└── ("skills", "team-b")
    └── /skills/paper-review/SKILL.md → B 团队规范
```

`StoreBackend(namespace=...)` 接收根据 Runtime 返回 namespace 的函数。两侧必须指向同一分组，否则找不到预置文件。实际多租户应依据服务端认证的身份确定分区；namespace 本身不执行访问授权。`InMemoryStore` 只能跨当前进程中的线程共享；进程重启后要保留数据需持久化 Store（如 PostgreSQL）。

## 4. 多源、子 Agent、权限

```python
skills=["/skills/shared/", "/skills/project/"]
```

同名 Skill 按后面的源覆盖前面的源（last wins）；可根据租户、任务、角色在创建 Agent 时筛选源。注意源路径均为父目录，且后端必须实际提供文件。运行中更新后不要假定所有缓存立即刷新；按版本的重新加载接口或新一轮运行验证。

通用子 Agent 默认继承主 Agent 的技能；自定义子 Agent 应显式配置 `skills`。技能发现范围不等于文件访问隔离：共享 Backend 的子 Agent 仍可能通过文件工具读取同一资源。

```python
from deepagents import FilesystemPermission

permissions = [
    FilesystemPermission(operations=["write"], paths=["/skills/shared/**"], mode="deny"),
    FilesystemPermission(operations=["write"], paths=["/skills/personal/**"], mode="interrupt"),
]
```

共享技能建议只读，个人技能修改可审批。`interrupt` 需要 Checkpointer；`deny` 禁止匹配操作。写保护不等于读保护；CompositeBackend 挂载时注意 Store key 使用去掉挂载前缀后的相对路由路径。权限规则不能自动覆盖任意自定义工具、解释器桥接或 shell 操作。

## 5. 脚本、Tools 与解释器

| 方式 | 核心用途 | 示例 |
| --- | --- | --- |
| Skill 正文 | 告诉 Agent 如何完成任务 | 论文检查步骤 |
| Skill 脚本 | 可复用的确定性算法 | `score.py` |
| Tool | 显式绑定可调用的程序接口 | `score_reproducibility(...)` |
| 沙箱 | 执行外部脚本、命令、测试 | 隔离容器中的 Python |
| QuickJS 解释器 | 内存中执行模型编写的 JS | 排序、批量筛选、聚合 |

脚本与 Tool 并不矛盾：可以把可信业务函数作为 Tool 暴露，或者由具备执行能力的沙箱运行 Skill 脚本。**仅把脚本放入 `scripts/` 并不赋予 Agent 执行权限，也不会自动注册成 Tool。** `metadata.entrypoint` 不是自动启动入口。

```python
from langchain_quickjs import CodeInterpreterMiddleware

# 可选依赖：deepagents[quickjs]；教程解释器示例基准为 0.3.9
agent = create_deep_agent(
    model=model,
    middleware=[CodeInterpreterMiddleware(mode="call")],
)
```

模型可使用 `eval` 工具执行例如 `[1, 2, 3].reduce((a, b) => a + b, 0)`，得到 6。固定算法、固定输入且无随机/外部变化时才具有确定性；模型生成的代码本身仍可能出错。`mode="call"` 每次使用新环境；不要假设 Skill 脚本会自动导入 QuickJS，旧版 `@/skills/...` 导入机制已移除。PTC 可将选定 Tool 暴露给解释器，但当前官方文档明确提示 PTC 不经过常规工具审批路径；不要向其暴露需 HITL 的工具。文件桥接（支持该选项的版本）也可能绕开文件工具层权限，默认关闭。

## 6. 开发注意事项

- `description` 精准，正文聚焦必要流程（建议不超过 500 行或约 5000 tokens），详细材料拆到 references。
- 规则、例外、输入输出与失败处理写清楚；对于强制约束，以程序验证兜底。
- 不允许模型自动下载并执行未经审查的脚本；执行需最小权限、资源限额、网络与文件隔离。
- Skill 内容属于可影响模型的指令数据，来源需可信；对团队 Skill 进行版本管理与审核。
- 使用日志观察 `read_file` 和真实工具调用，不要仅凭最终回复判断技能是否被加载或脚本是否执行。
- 区分 Store 与 Checkpointer：前者适合共享数据；后者恢复任务状态；两者的内存实现都不跨进程持久化。

## 7. 复习结论

Skill 提供任务知识与流程，Tool 提供程序能力，Backend 提供资源访问，Memory 提供长期适用规则；HITL 则控制敏感操作能否执行。这些机制各司其职，不能互相替代。

配套工程：`01_skills.py`（三种后端、真实/脚本化模型、确定性评分），`04_integration.py`（技能指导 + 发布审批）。

## 参考

- [Datawhale 第 7 章](https://datawhalechina.github.io/deepagents-in-action/chapters/ch07-skills/)
- [Deep Agents Skills](https://docs.langchain.com/oss/python/deepagents/skills)
- [Deep Agents Interpreters](https://docs.langchain.com/oss/python/deepagents/interpreters)
- [Agent Skills 规范](https://agentskills.io/specification)
