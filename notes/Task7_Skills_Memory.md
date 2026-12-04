# Task 7：Skills — 可复用的 Agent 能力包

> 学习目标：掌握 Skill 的定义与加载机制、Store 与 Namespace、可执行脚本、Interpreter 与 PTC，以及 Memory 的基本使用方法和适用场景。

## 1. Skills：可复用的专业能力包

### 核心知识点

- **Skill** 是由 `SKILL.md` 和可选辅助资源组成的专业能力包，用于描述特定任务的工作流程、知识与操作规范。
- **渐进式披露（Progressive Disclosure）**：先向模型提供 Skill 的名称、描述和路径，再由 Agent 按需读取完整指令及辅助资源，减少上下文开销。
- `SkillsMiddleware` 负责发现和提供 Skill 信息；模型决定是否使用 Skill，因此 Skill 不是强制执行的工作流。

### 目录结构

```text
workspace/
└── skills/
    └── paper-research/
        ├── SKILL.md          # 必须：能力描述与工作流程
        ├── scripts/          # 可选：辅助程序
        ├── references/       # 可选：参考知识
        └── assets/           # 可选：模板和静态资源
```

### 教学示例

`workspace/skills/paper-research/SKILL.md`：

```markdown
---
name: paper-research
description: 当用户要求调研论文、筛选论文或验证开源实现时使用。
---

# 论文调研流程

1. 搜索相关论文。
2. 筛选符合研究方向的论文。
3. 分析主要贡献。
4. 验证官方代码仓库与预训练权重。
5. 输出 Markdown 报告。

无法验证的信息必须明确标注，不得虚构。
```

加载 Skill：

```python
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

agent = create_deep_agent(
    model=model,
    tools=[search_papers, search_github],
    backend=FilesystemBackend(
        root_dir="./workspace",
        virtual_mode=True,
    ),
    skills=["/skills/"],
)
```

`skills` 中填写的是 Backend 所看到的虚拟目录，而不是直接填写 `SKILL.md` 文件路径。

## 2. Store 与 Namespace：数据存储及逻辑分组

### 核心知识点

- **Store** 是 LangGraph 提供的外部数据存储抽象，可用于跨线程共享数据。
- **Namespace** 是由字符串元组表示的逻辑命名空间，用来组织用户、项目、技能等不同类别的数据。
- 一条数据由 `namespace + key` 唯一定位；不同 Namespace 中可以存在相同的 key。
- `StoreBackend` 是将虚拟文件操作转换为 Store 数据操作的适配层。
- Namespace 是逻辑分组机制，不等于身份认证或访问权限控制。

### 教学示例：直接使用 Store

```python
from langgraph.store.memory import InMemoryStore

store = InMemoryStore()

store.put(
    namespace=("users", "alice"),
    key="preferences",
    value={"language": "Chinese"},
)

store.put(
    namespace=("users", "bob"),
    key="preferences",
    value={"language": "English"},
)

item = store.get(
    namespace=("users", "alice"),
    key="preferences",
)
print(item.value)  # {'language': 'Chinese'}
```

| 参数或方法 | 作用 |
| --- | --- |
| `namespace` | 数据所属的逻辑分组 |
| `key` | 分组内的数据标识 |
| `value` | 实际存储的数据字典 |
| `put()` | 新增或更新数据 |
| `get()` | 获取指定数据，返回 Item 或 None |
| `search()` | 按命名空间前缀搜索数据 |
| `delete()` | 删除指定数据 |

Python 语法：`("filesystem",)` 是单元素元组，`("filesystem")` 是字符串。

### 教学示例：使用 StoreBackend 存储 Skill

```python
from deepagents import create_deep_agent
from deepagents.backends import StoreBackend
from deepagents.backends.utils import create_file_data
from langgraph.store.memory import InMemoryStore

store = InMemoryStore()

skill_content = """---
name: paper-research
description: 当用户需要调研论文时使用。
---
# 论文调研
先搜索论文，再验证来源，最后生成报告。
"""

store.put(
    namespace=("filesystem",),
    key="/skills/paper-research/SKILL.md",
    value=create_file_data(skill_content),
)

backend = StoreBackend(
    namespace=lambda rt: ("filesystem",),
)

agent = create_deep_agent(
    model=model,
    store=store,
    backend=backend,
    skills=["/skills/"],
)
```

- `create_file_data()`：将文本转换为 Backend 使用的文件数据结构。
- `namespace=lambda rt: ("filesystem",)`：提供一个接收 Runtime 并返回命名空间的函数；也可以依据经过认证的用户身份动态选择 Namespace。
- 写入 Store 时的 Namespace 必须与 Backend 实际访问的 Namespace 一致。

### 关键对比：Store 与 Checkpointer

| 对比项 | Checkpointer | Store |
| --- | --- | --- |
| 主要作用 | 保存线程执行状态 | 保存外部可复用数据 |
| 数据定位 | thread_id 等检查点配置 | namespace + key |
| 典型内容 | 对话历史、任务进度、State | 用户偏好、Skills、长期知识 |
| 跨线程共享 | 非主要用途 | 支持 |
| 重启后保留 | 取决于检查点实现 | 取决于 Store 实现 |

`InMemoryStore` 在同一存储实例中支持跨线程共享，但程序退出后数据丢失；持久化可选 `PostgresStore` 等实现。

## 3. Skill Script 与 Tool

### 核心知识点

- **Script** 是 Skill 中的可执行程序资源，适合处理规则固定的计算、筛选、转换等工作。
- **Tool** 是 Agent 可以调用的程序接口，通常具有明确的参数 Schema。
- 两者可以实现相同的业务逻辑，但组织方式与调用方式不同。
- 将脚本放进 Skill 不会自动执行脚本，也不会自动将脚本注册为 Tool；必须提供相应执行环境和调用机制。

### 关键对比

| 对比项 | Skill | Script | Tool |
| --- | --- | --- | --- |
| 本质 | 专业能力包 | 可执行程序资源 | 可调用接口 |
| 作用 | 指导如何完成任务 | 实现具体程序逻辑 | 提供操作能力 |
| 使用方式 | 按需读取指令 | 通过执行工具等运行 | 模型发起工具调用 |
| 适用场景 | 专业工作流程 | 特定流程的辅助程序 | 通用或稳定的业务操作 |

### 教学示例：论文筛选脚本

`skills/paper-research/scripts/filter_papers.py`：

```python
import json
import sys

with open(sys.argv[1], encoding="utf-8") as f:
    papers = json.load(f)

papers = [p for p in papers if p["year"] >= 2025]
papers = list({p["id"]: p for p in papers}.values())
papers.sort(key=lambda p: p["citations"], reverse=True)
print(json.dumps(papers[:10], ensure_ascii=False))
```

在 `SKILL.md` 中说明：先将论文数据保存为 JSON，再调用执行工具运行脚本，最后分析程序输出。

例如，在脚本与数据均已存在于执行环境的前提下：

```bash
python /skills/paper-research/scripts/filter_papers.py /workspace/papers.json
```

同样的业务逻辑也可封装成 Tool：

```python
from langchain.tools import tool

@tool
def filter_papers(papers: list[dict]) -> list[dict]:
    """筛选2025年及之后的论文，去重并按引用量返回前10篇。"""
    papers = [p for p in papers if p["year"] >= 2025]
    papers = list({p["id"]: p for p in papers}.values())
    return sorted(
        papers, key=lambda p: p["citations"], reverse=True
    )[:10]
```

选择原则：稳定、高频、需要结构化参数的操作优先考虑 Tool；特定 Skill 的辅助程序可以使用 Script；复杂且需要自主推理的子任务考虑 SubAgent。

## 4. Interpreter：解释器与确定性代码执行

### 核心知识点

- **Interpreter** 是实际执行程序代码的运行环境；本章使用 QuickJS 执行 JavaScript。
- `CodeInterpreterMiddleware` 为 Agent 提供 `eval` 等代码执行能力，模型负责生成代码，解释器负责执行代码。
- **确定性执行**：在代码、输入和相关环境条件相同且不存在随机性等变化因素时，程序产生一致的结果；但确定性不保证代码逻辑正确。
- 适合数据统计、筛选、排序、聚合以及批量工具调用，不适合替代需要语义理解和自主判断的 LLM 推理。

### 教学示例：Agent 动态生成并执行代码

按教程对应版本安装依赖：

```bash
pip install 'deepagents[quickjs]'
```

```python
from deepagents import create_deep_agent
from langchain_quickjs import CodeInterpreterMiddleware

agent = create_deep_agent(
    model=model,
    middleware=[CodeInterpreterMiddleware(mode="call")],
)

result = agent.invoke({
    "messages": [{
        "role": "user",
        "content": "请使用 eval 筛选 [82,65,91,76,58] 中大于等于75的数字并计算平均值。",
    }]
})
print(result["messages"][-1].content)
```

Agent 可能生成的 JavaScript（示意）：

```javascript
const selected = [82,65,91,76,58].filter(x => x >= 75);
selected.reduce((sum, x) => sum + x, 0) / selected.length;
```

预期结果：符合条件的数据为 82、91、76，平均值为 83。

### 验证是否实际调用工具

```python
from langchain_core.messages import AIMessage, ToolMessage

for msg in result["messages"]:
    if isinstance(msg, AIMessage):
        for call in msg.tool_calls:
            print(call["name"], call["args"])
    elif isinstance(msg, ToolMessage):
        print(msg.content)
```

不能仅凭 Agent 声称使用了工具就认定实际执行成功，应检查工具调用及返回结果。

### 解释器生命周期

| 模式 | 变量和函数的保留范围 |
| --- | --- |
| `mode="call"` | 单次 eval 调用 |
| `mode="turn"` | 当前交互轮次 |
| `mode="thread"` | 同一线程内跨轮次，需相应状态保存配置 |

初学时优先使用 `call`，便于理解和排查状态问题。

## 5. PTC：程序化工具调用

### 核心知识点

**Programmatic Tool Calling（PTC）** 允许解释器中的代码调用经过授权的 Agent Tools，并在代码内部处理多个工具的中间结果，减少模型往返次数和上下文开销。

传统串行调用：LLM → Tool A → LLM → Tool B → LLM。

PTC：LLM → Interpreter（调用 Tool A、Tool B 并处理数据）→ LLM。

普通工具调用也可以并行；PTC 的主要优势不仅是并行，更是使用代码控制循环、条件判断和数据聚合。

### 教学示例

```python
from langchain.tools import tool
from deepagents import create_deep_agent
from langchain_quickjs import CodeInterpreterMiddleware

@tool
def count_papers(topic: str) -> int:
    """返回指定研究方向的模拟论文数量。"""
    return {"3D detection": 120, "BEV": 85, "Occupancy": 60}.get(topic, 0)

agent = create_deep_agent(
    model=model,
    tools=[count_papers],
    middleware=[CodeInterpreterMiddleware(
        mode="call",
        ptc=["count_papers"],
    )],
)

result = agent.invoke({
    "messages": [{"role": "user", "content":
        "使用 eval 批量调用工具统计 3D detection、BEV、Occupancy 的论文总数。"}]
})
print(result["messages"][-1].content)
```

预期结果：265（模拟数据）。`ptc` 指定允许解释器调用的工具。实际生成的 JS 调用语法应以安装版本提供的工具描述为准。

注意：PTC 内部工具调用的审批与普通工具调用可能不同；敏感工具应自行实施权限检查，不应仅依赖解释器隔离或普通工具的审批配置。

### 关键对比：Interpreter 与 Sandbox

| 对比项 | Interpreter（本章 QuickJS） | Sandbox |
| --- | --- | --- |
| 主要职责 | 轻量代码执行 | 提供隔离的程序运行环境 |
| 常见工具 | eval | execute |
| 运行内容 | JavaScript | Python、Bash 等，取决于环境 |
| 文件与网络 | 默认受限，依赖开放能力 | 取决于沙箱配置与权限 |
| 典型任务 | 统计、排序、PTC | 安装依赖、运行测试、执行 Python 脚本 |

二者并非互斥概念：解释器可以运行在沙箱中。Sandbox 也不代表绝对安全，需要限制权限、网络、挂载和资源。

## 6. Memory：长期上下文与记忆

### 核心知识点

- 广义的 Agent Memory 包含短期记忆和长期记忆；本章重点是 Deep Agents 的文件型 Memory（通常为 `AGENTS.md`）。
- 短期记忆主要由 State 和 Checkpointer 支撑，用于同一线程中的对话及任务状态延续。
- 长期记忆通过 Store 或持久化文件等实现，可跨线程重新使用。
- `memory=[]` 指定需要加载的记忆文件，其内容通常在运行初始化阶段注入系统上下文；Skill 完整正文则按需读取。
- Agent 记忆来自外部存储与上下文注入，不是修改模型权重，也不是自动训练模型。

### 教学示例：使用 AGENTS.md

`workspace/AGENTS.md`：

```markdown
# 项目长期记忆

## 用户偏好
- 默认使用中文和 Markdown。
- 优先关注 3D 目标检测与 BEV 感知。
- 优先调研具有官方开源实现的论文。

## 工作规范
- 不得虚构论文及实验指标。
- 无法验证的信息必须明确标注。
```

```python
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

agent = create_deep_agent(
    model=model,
    system_prompt="你是科研调研助手。",
    backend=FilesystemBackend(
        root_dir="./workspace", virtual_mode=True,
    ),
    memory=["/AGENTS.md"],
    skills=["/skills/"],
)
```

Memory 可以由开发者维护，也可以由具有相应文件写入权限的 Agent 通过 `edit_file` 等工具更新。更新不是必然自动发生的；同一线程何时重新加载文件取决于具体版本的状态与缓存机制。

### 教学示例：StoreBackend + Memory

```python
from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, StateBackend, StoreBackend
from deepagents.backends.utils import create_file_data
from langgraph.store.memory import InMemoryStore

store = InMemoryStore()
store.put(
    namespace=("paper-agent", "memory"),
    key="/AGENTS.md",
    value=create_file_data("# 用户偏好\n- 默认使用中文回答。\n"),
)

backend = CompositeBackend(
    default=StateBackend(),
    routes={
        "/memories/": StoreBackend(
            namespace=lambda rt: ("paper-agent", "memory"),
        ),
    },
)

agent = create_deep_agent(
    model=model,
    backend=backend,
    store=store,
    memory=["/memories/AGENTS.md"],
)
```

路径映射：`/memories/AGENTS.md` → CompositeBackend 匹配并移除 `/memories/` 前缀 → StoreBackend → Namespace `("paper-agent", "memory")` 下的 key `/AGENTS.md`。

该例支持同一 Store 实例中的跨独立调用共享，但不支持程序重启后的数据保留。

### 关键对比：System Prompt、Memory、Skill

| 对比项 | System Prompt | Memory | Skill |
| --- | --- | --- | --- |
| 主要作用 | 定义角色和基础指令 | 提供长期背景与偏好 | 指导特定专业任务 |
| 加载方式 | 基础模型上下文 | 通常初始化时加载配置文件 | 元数据先加载，正文按需读取 |
| 典型内容 | 科研助手职责 | 研究方向、报告偏好 | 论文调研操作流程 |
| 更新方式 | 应用配置 | 开发者或授权 Agent | 能力包维护 |

Memory 不宜无限增长，不应存放 API Key 等敏感凭据；强制性安全规则需要由程序权限和验证机制保障，不能仅依靠提示词。

## 7. 实际需求与组件选择

| 需求 | 典型选择 |
| --- | --- |
| 定义科研助手的基础职责 | System Prompt |
| 记住用户长期研究方向 | Memory |
| 定义论文调研标准操作流程 | Skill |
| 调用 arXiv 或 GitHub API | Tool |
| 执行固定论文筛选程序 | Tool / Skill Script |
| 动态统计、排序大量论文数据 | Interpreter |
| 批量调用搜索工具并聚合结果 | Interpreter + PTC |
| 安装依赖、运行 PyTorch 推理 | Sandbox / 专用执行工具 |
| 独立规划并验证官方代码仓库 | SubAgent + Skill |
| 保存任务进度并恢复执行 | Checkpointer |
| 跨线程共享个人或项目数据 | Store |
| 组织不同用户的数据 | Namespace + 权限控制 |

## 8. 核心知识点速记（15 条）

1. Skill 是可复用的专业能力包，而不是独立 Agent 或强制执行工作流。
2. Skill 采用渐进式披露，先提供元数据，再按需读取完整指令与资源。
3. Store 提供外部数据存储和跨线程共享能力。
4. `store.put(namespace, key, value)` 用于新增或更新数据。
5. Namespace 与 key 共同定位数据，Namespace 不能替代权限控制。
6. StoreBackend 将虚拟文件操作映射到 Store；CompositeBackend 可以按路径前缀分配 Backend。
7. Checkpointer 保存线程状态，Store 保存可跨线程复用的数据。
8. 跨线程共享不等于重启后持久化，InMemoryStore 的数据仅存在于内存中。
9. Skill Script 是程序资源，需要实际执行工具和环境；Tool 则是 Agent 可调用的接口。
10. Interpreter 让模型生成代码并由真实运行环境执行，确定性不代表逻辑正确。
11. CodeInterpreterMiddleware 为 Agent 提供解释器工具，生命周期模式控制变量保留范围。
12. PTC 允许解释器通过代码调用授权工具并处理其中间结果。
13. Interpreter 适合轻量计算，Sandbox 适合隔离的系统级程序执行。
14. 文件型 Memory 提供长期背景与偏好，通常整体加载，而 Skill 正文按需加载。
15. Agent 的记忆通过外部存储与上下文注入实现，不改变模型权重。

## 9. 参考资料与使用说明

- [Datawhale 第 7 章：Skills](https://datawhalechina.github.io/deepagents-in-action/chapters/ch07-skills/)
- [Deep Agents：Skills](https://docs.langchain.com/oss/python/deepagents/skills)
- [Deep Agents：Interpreters](https://docs.langchain.com/oss/python/deepagents/interpreters)
- [Deep Agents：Memory](https://docs.langchain.com/oss/python/deepagents/memory)
- [LangGraph：Stores](https://docs.langchain.com/oss/python/langgraph/stores)

本文根据前述教学内容整理，沿用其版本接口；示例相互独立，`model` 和部分搜索工具需使用已有项目配置。PTC 使用模拟数据，脚本示例需要准备对应 JSON 输入与执行环境。本次为复习归档整理，未重新联网核验接口或在实际 Agent 环境中运行验收。
