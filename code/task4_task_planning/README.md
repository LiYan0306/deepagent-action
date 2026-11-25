# Task4：任务规划与多模态模型近期论文调研

延续 Task3 的 `common.py + 独立编号脚本 + 实验记录 + 重启验收` 结构。基于 Datawhale 第 4 章与 Deep Agents 0.7 系列。教学原则：**先验证一个机制，再组合为真实任务；程序验收工具、状态和产物，而不是相信模型自述。**

## 1. 环境准备

Python >= 3.11；建议复用已经运行 Task3 的虚拟环境，不必另建环境或重新配置模型。将整个 `task4_task_planning` 文件夹放在 `research_deepagent/` 下，与 Task3 同级。

```bash
cd ~/AgentSeek/research_deepagent
# 如果原来的 research-deepagent 环境已激活，跳过下一行；若在其他位置请替换路径。
source .venv/bin/activate
cd task4_task_planning
python --version
python -m pip install -r requirements.txt
python -m pip check
python -m pip show deepagents langchain langgraph langgraph-checkpoint-sqlite
```

仍然使用 Task3 的 `deepagents>=0.7,<0.8`，不要盲目升级到其他系列。新依赖主要是 SQLite Checkpointer 与 requests。建议先记录当前环境版本，成功运行后用 `python -m pip freeze > results/environment.txt` 记录实际依赖（results 目录在运行脚本后创建）。

模型配置优先读取已 export 变量，然后父目录 `.env`，最后本目录 `.env` 补足。复用现有设置，不覆盖或复制真实密钥：

```ini
MODEL_NAME=你的现有模型名
OPENAI_BASE_URL=你的现有 OpenAI 兼容 API 地址
OPENAI_API_KEY=你的现有密钥
```

还兼容 Task3 的 `AGENTSEEK_MODEL`、`OPENAI_MODEL` 和 `OPENAI_API_BASE`。模型必须支持 `tools/tool_calls`；调研内容是文本，不要求模型自身具备视觉输入能力。

仅 05 需要能够访问 `https://export.arxiv.org/api/query`。不需要 Tavily API Key。公司网络可能需要经过合规的网络代理；不要绕过公司限制。LangSmith 可选，若不允许将提示词、论文内容或内部信息传出公司，不要启用云端 Trace。

## 2. 运行命令

```bash
# 不调用 LLM 或网络的检查
python -m compileall -q .
python -m unittest -v test_arxiv

# 逐个学习并验收（01~05 需要模型 API）
python 01_todolist.py
python 02_subagent.py
python 03_context.py
python 04_reliability.py

# 真实调研：默认最近 30 天，最多 4 篇论文
python 05_multimodal_research.py --days 30 --limit 4

# 启动独立的 Python 进程读取持久化 State（无需调用模型或 arXiv）
python 06_verify_checkpoint.py

# 检查实际产物
cat results/experiment_record.md
cat results/latest_success.json
find workspace results -type f | sort
```

可按需选择更少论文降低模型调用开销：

```bash
python 05_multimodal_research.py --days 30 --limit 2
# 若真实返回为空，明确扩大窗口，而不是由程序偷偷扩大：
python 05_multimodal_research.py --days 90 --limit 4
```

查看最近一次通过验收的报告：

```bash
python -c 'import json; from pathlib import Path; m=json.loads(Path("results/latest_success.json").read_text()); print(Path(m["report"]).read_text())'
```

## 3. 模块职责与验收标准

| 文件 | 学习目标 | 程序检查 / 观察 |
|---|---|---|
| common.py | 模型连接、线程配置、运行日志、重试、验收 | 真实 ToolMessage；用消息 ID 区分新旧消息 |
| 01_todolist.py | `write_todos`、pending/in_progress/completed、同线程 State | 两次调用真实发生，三项计划内容不变，状态按要求变化（教学演练） |
| 02_subagent.py | `subagents`、`task`、独有工具、上下文隔离 | 主 Agent 委派指定子 Agent，子 Agent 的 Python 工具确实执行 |
| 03_context.py | 手动组合 Filesystem + Deep Agents Summarization + Todo | 低消息阈值触发历史卸载；早期标记出现在真实磁盘；todos 不变 |
| 04_reliability.py | 工具重试、模型重试、模型/工具调用预算 | 模型一次逻辑工具调用，Python 实际执行两次；配置了模型重试及预算但不强制触发这些分支 |
| arxiv_search.py | 真实网络工具、结构化数据、日期过滤 | 按 UTC 首次提交日期降序检索；本地二次过滤与去重 |
| knowledge/AGENTS.md | Memory：长期规范 | 最终报告须有证据边界章节；该规则来自文件 |
| knowledge/skills/multimodal-review/SKILL.md | Skills：任务执行指导 | 真实 read_file 调用读取技能；报告按技能要求组织 |
| 05_multimodal_research.py | 全部能力组合 | 两轮同线程规划与执行；真实来源、委派、子工具读取、报告回读、标题日期链接与任务状态验收 |
| 06_verify_checkpoint.py | SQLite Checkpointer 跨进程持久化 | 重开 SQLite，恢复同线程的 todos 与 messages；检查磁盘产物 |
| test_arxiv.py | 无网络单元测试 | 日期过滤、去重、空结果、错误 XML、请求参数 |

01~04 可独立执行，05 不依赖前四个脚本的产物；06 依赖至少一次通过验收的 05。

## 4. 综合实验的工作过程

```text
AGENTS.md（长期工作规范） + SKILL.md（调研方法）
                 ↓
主 Agent（TodoList：第一轮制定计划，SQLite 保存 State）
                 ↓ 第二轮复用 thread_id
真实 search_recent_papers → sources.json（原始证据）
                 ↓ 主 Agent 仅收到标题、日期、链接
 task → paper-reviewer → read_paper（按 ID 读取摘要）
                 ↓ 子 Agent 返回简短分析
主 Agent 汇总 → write_file → read_file → 更新 todos
                 ↓
Python 检查实际调用、来源一致性与文件 → PASS
                 ↓ 新 Python 进程
SQLite Checkpointer → 恢复 todos 和 messages
```

框架默认提供 Filesystem、Summarization、PatchToolCalls 等；TodoList 需显式配置。`subagents`、`memory`、`skills` 是专用入口。主 Agent 的重试和预算不自动覆盖所有子 Agent，因此示例对子 Agent 单独配置了模型重试和预算。

**上下文工程的关键：** 05 不把所有论文摘要一次性塞进主 Agent 的上下文；主 Agent 获得目录，子 Agent 按需读取，最终只汇总关键结论。03 专门展示自动摘要，因此 05 不人为调低默认摘要阈值，也不保证小规模真实调研会触发自动摘要。

## 5. 输出文件

```text
workspace/
├── context-<id>/                 # 03 的历史卸载文件
└── research-<id>/
    ├── AGENTS.md                  # 本轮知识副本
    ├── skills/multimodal-review/SKILL.md
    └── reports/multimodal_latest.md  # 真正的调研报告
results/
├── experiment_record.md           # 通过验收的事实，追加写入
├── checkpoints.sqlite             # Agent 状态，非报告存储后端
├── latest_success.json            # 最近成功运行的线程和文件路径
└── research-<id>/sources.json     # 实际查询时间、查询条件、论文摘要与来源
```

每次综合实验都有新的工作区与 thread_id，避免旧文件造成假通过；`latest_success.json` 只在验收通过后更新。失败时旧成功记录仍在，查看控制台本轮路径，不要误把旧报告当成本轮结果。

## 6. 排障与边界

- `No module named langgraph.checkpoint.sqlite`：安装 `langgraph-checkpoint-sqlite`，确认使用 Task3 对应的 Python 环境。
- 模型未调用要求的工具或生成不符合要求的状态：查看终端工具轨迹，确认网关支持 tool calling；小模型建议 `--limit 2`。不要删除程序验收来制造 PASS。
- 03 没有历史卸载文件：查看消息数、模型服务和 Deep Agents 版本；按官方 0.7 的实现确认摘要路径。`State["messages"]` 中保留旧消息不表示摘要失败。可通过允许的 Trace 检查模型实际收到的摘要和近期消息。
- 网络超时/5xx：工具中间件有限重试；429 不自动重试，遵守服务限制并按服务提示稍后人工运行。空结果与请求失败不相同。默认只使用单次成功搜索，重复调用复用结果；不要并发运行多个研究脚本向 arXiv 发起请求，遵守至少 3 秒请求间隔及单连接规则。
- 调用超限：先检查任务分解是否导致循环，再调整预算。run_limit 是单次 invoke 的逻辑调用预算，不是整个系统的严格 HTTP 请求/Token 上限。SDK 重试已关闭，模型 Retry 由中间件负责；01~03 未配置重试，便于观察错误。
- `virtual_mode=True` 不是系统沙箱。请在隔离容器内运行；不要挂载密钥目录或 Docker Socket，不提供 shell、execute 等任意执行工具。外部论文内容是非可信输入，提示词不是强制安全策略。
- AGENTS.md 是长期规则，SKILL.md 是按需指导，SQLite 是任务 State；三者不能互相替代。本例复制知识模板，不进行自动学习；06 仅验证状态跨进程恢复，不实现崩溃后自动重跑外部操作。
- “最新进展”在本例严格指标题关键词与分类匹配、指定 UTC 时间窗内近期首次提交的 arXiv 论文样本，不覆盖商业发布、所有研究方向、全文或真实实验复现。程序校验标题、日期、URL、调用和产物，不证明全部语义结论准确；需人工核对摘要。

## 7. 参考资料与验证状态

- [Datawhale 第 4 章](https://datawhalechina.github.io/deepagents-in-action/chapters/ch04-task-planning/)
- [Deep Agents 子 Agent](https://docs.langchain.com/oss/python/deepagents/subagents)
- [Deep Agents 上下文工程](https://docs.langchain.com/oss/python/deepagents/context-engineering)
- [LangChain 内置中间件](https://docs.langchain.com/oss/python/langchain/middleware/built-in)
- [Deep Agents Skills](https://docs.langchain.com/oss/python/deepagents/skills)、[Memory](https://docs.langchain.com/oss/python/deepagents/memory)
- [LangGraph Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [arXiv API 使用手册](https://info.arxiv.org/help/api/user-manual.html)

交付检查：Python 语法编译及 arXiv 四项离线单元测试通过。当前交付环境未安装 Deep Agents/LangGraph，且无法获取依赖，因此没有完成 01~06 的真实模型、arXiv 联网及 SQLite 端到端验收。请以本地实际执行结果为准；不预置虚假 PASS 记录或真实调研报告。
