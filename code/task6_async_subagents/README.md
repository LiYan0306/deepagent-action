# Task 6 — 异步子 Agent 实操

目标：在已有 Ubuntu / OpenAI 兼容模型环境中，运行本地 Agent Server，验证异步任务的提交、并发、状态管理和真实模型驱动的论文分析协作。

## 1. 安装与复用配置

把本目录放到 `~/AgentSeek/research_deepagent/task6_async_subagents`。建议新建隔离虚拟环境，避免升级前五章的依赖。Python >=3.11，建议 3.11/3.12。

```bash
cd ~/AgentSeek/research_deepagent/task6_async_subagents
python3 --version
python3 -m venv .venv-task6
source .venv-task6/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

复用上级 `.env`（如果它确实是以前使用的配置文件）；否则使用模板。下面不会覆盖已有 Task6 配置：

```bash
if [ ! -e .env ]; then
    if [ -f ../.env ]; then
        install -m 600 ../.env .env
    else
        install -m 600 .env.example .env
    fi
fi
nano .env
```

确保存在以下真实值（不要填示例文字）：`OPENAI_API_BASE`（也兼容 `OPENAI_BASE_URL`）、`OPENAI_API_KEY`、模型名变量 `MODEL_NAME`（也兼容 `AGENTSEEK_MODEL_NAME`、`AGENTSEEK_MODEL`、`OPENAI_MODEL_NAME`、`OPENAI_MODEL`）。沿用公司网关原来的完整 base URL，不自动拼 `/v1`。如旧 common.py 中使用了自定义鉴权、provider 或不同变量，直接替换本目录 `common.py` 的 `build_model()`，保持返回支持 tool calling 的 chat model。此包没有获得你的原始 common.py 或 .env，变量兼容是依据前面已知信息设计的。

在 `.env` 中确认 `LANGSMITH_TRACING=false` 与 `LANGCHAIN_TRACING_V2=false`（不要重复同名项），并按需设置 `DEMO_DELAY_SECONDS=45`、`WORKER_DELAY_SECONDS=5`。旧 shell 已 export 的值优先于 dotenv。不要把 .env 上传到聊天、Git 或外部服务。

```bash
python common.py
python -c 'from deepagents import AsyncSubAgent; print("AsyncSubAgent import OK")'
```

`common.py` 强制一个简单工具调用以检查模型接口。若网关不支持指定 tool_choice，可改为 `model.bind_tools([echo])`，保留要求调用 echo 的提示；此时是否调用由模型决定。通过此测试不保证复杂的多轮工具调用都成功。

## 2. 终端 A：启动 Agent Server

```bash
cd ~/AgentSeek/research_deepagent/task6_async_subagents
source .venv-task6/bin/activate
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
langgraph dev --host 127.0.0.1 --port 2024 --no-browser --n-jobs-per-worker 4
```

保持终端运行。服务地址 `http://127.0.0.1:2024`。本章使用开发版服务，不是生产部署。课程称本地 in-memory 不强制 LangSmith Key，但官方通用安装文档仍列 Key 为前置条件，具体 CLI 版本可能不同；如果实际启动报告缺少 LangSmith Key，再按 CLI 提示配置，或先排查版本，不要把模型 Key 当作 LangSmith Key。公司环境需遵守网络和数据政策。

本地运行不会自动创建 OS 沙箱，也不需要 Docker；若要求主机隔离，请在你已建立的隔离容器/VM 内执行上述所有命令。不要把服务绑定到公网或挂载 Docker socket。未配置真实搜索、shell 工具或物理文件系统 backend；本教学仅使用虚构样本和默认虚拟状态文件系统。

## 3. 终端 B：基础并发验收

```bash
cd ~/AgentSeek/research_deepagent/task6_async_subagents
source .venv-task6/bin/activate
curl -fsS http://127.0.0.1:2024/ok
python 01_sdk_probe.py
```

该脚本不请求模型，只用 SDK 创建两个独立 thread，分别提交 `slow_probe` run，并等待结果。Agent Server 仍需能够加载已注册的其他图，因此启动前要有正确的模型配置。终端 A 显示 START/END；终端 B 打印提交耗时、总耗时、任务 ID 和实际时间区间是否重叠。两个任务约各 45s，若资源允许，两者总时长接近 45s 加调度开销，而不是 90s。以实际时间戳重叠为验收，不以固定秒数为准。

`runs.create` 仅提交；`runs.join` 等待已有 run 完成；`runs.wait` 提交并等待该 run 完成。并发发生于服务端，而 `asyncio.gather` 并发发起 SDK 请求。

## 4. 终端 B：主 Agent 的五个工具

```bash
python 02_chat.py
```

每次输入一句话，客户端使用同一个 supervisor thread，打印模型工具调用和真实工具返回。请按顺序输入（每条独立发送）；若任务已完成，再启动一个新的 probe，或将 DEMO_DELAY_SECONDS 提高后重启 Server。

| 输入 | 应观察到的实际工具 |
|---|---|
| 用 probe 异步启动两个独立任务：实验A、实验B，各一次；启动后立即回复两个任务ID，不要等待。 | start_async_task 两次 |
| 请直接告诉我 Thread 和 Run 的区别，不要查询后台任务。 | 普通回复，后台任务可继续 |
| 列出当前全部异步任务及状态。 | list_async_tasks |
| 查询实验A当前状态与已有结果。 | check_async_task |
| 把实验A的任务改为“实验A-补充新约束：关注 AP_small”，使用已有任务ID更新。 | update_async_task |
| 取消实验B，只取消B。 | cancel_async_task |
| 查询实验A，返回最新结果。 | check_async_task |

可随时输入 `/state` 查看 supervisor 的状态字段和 async_tasks 原始内容（可能是缓存的任务元数据，实时状态请通过工具查询），输入 `/quit` 退出客户端（不自动取消后台任务）。恢复同一 thread：`SUPERVISOR_THREAD_ID=<上次打印的ID> python 02_chat.py`，把尖括号占位符替换为真实 ID，不带尖括号。任务状态名称依 API 版本而异。模型延迟可能让首次回复时 probe 已完成，取消或更新时可能已经过了运行窗口；提高模拟延时重新测试。更新通常在子 thread 上启动新的 run，并打断正在运行的旧 run，不是修改 Python 函数正在执行到一半的局部变量；已完成外部副作用不会自动撤销。本 probe 仅回显最新指令，不执行真实语义要求。

## 5. 真实模型子 Agent 协作（使用虚构论文样本）

建议等前一组任务结束再输入：

```
请并发启动 researcher 和 reviewer 两个异步任务：
researcher 分析样本A、B的小目标检测方法和指标；
reviewer 独立分析样本A、B的复现条件和缺失证据。
分别返回任务ID，不等待结果。
```

随后输入：`查询这两个论文任务的实际状态。`；都完成后输入：`获取两个任务结果，合并为论文方法与复现准备报告；未确认的代码和权重明确标注。`。

注意：数据是虚构的，不能作为真实论文引用；但子 Agent、模型调用、工具调用、任务调度是真实的。两种 worker 均调用 `read_paper`，在 Server 日志可观察工具的开始和结束。如果想验证语义更新，可在 researcher 运行时要求只输出 A 的方法、指标和不足。模型并发能力取决于公司推理服务、限流和吞吐量，不保证速度翻倍。

## 6. 文件职责与排错

- `common.py`：统一加载 .env、构建模型和工具调用预检。
- `langgraph.json`：注册 graph ID 与 Python 对象的映射，并声明依赖、环境配置。
- `graphs/supervisor.py`：通过 AsyncSubAgent 指向已注册的子 graph；自动获得五种管理工具。
- `graphs/slow_probe.py`：手工编译 StateGraph，用于可控的调度测试，不调用模型。
- `graphs/workers.py`：真实模型驱动的两个子 Agent；create_deep_agent 已返回编译后的 graph。
- `01_sdk_probe.py`：直接测试 Agent Server 并发，无主模型参与。
- `02_chat.py`：对话式客户端，复用 thread，显示工具调用、结果和状态。

常见故障：`ModuleNotFoundError: common` → 从项目根目录启动，设置 PYTHONPATH；缺少 env → 检查本目录 .env 和模型名；HTTP 404 → 核对 graph ID 和 Server 地址；连接拒绝 → 查看终端 A；任务 pending 长时间 → 确认 worker slots；模型只回复文字没调用工具 → 查看 common.py 预检与工具调用日志；任务查不到 → 使用相同 supervisor thread；端口占用 → Server 改用其他端口，客户端 export AGENT_SERVER_URL=http://127.0.0.1:新端口。

不需要手动给部署图传 checkpointer，Agent Server 提供状态管理。开发服务状态的持久化行为取决于版本，不是生产可靠性承诺。退出客户端不是关服务；实验完成后在终端 A 按 Ctrl+C。不要把停止服务当作正常取消任务的方式。

验收标准：① 模型 tool calling 通过；② SDK 两个 run 时间区间重叠；③ 主 Agent 实际触发五类工具，任务 ID 保持一致（更新时 run ID 可能改变）；④ 两个真实子 Agent 返回有据可查的样本分析。不能只依据模型自称已启动或已取消来验收。

验证边界：本交付已进行 Python 编译检查、JSON 解析与注册对象静态检查；未安装实际依赖或接入你的模型网关，未进行端到端验收。Deep Agents 按第六章明确核对的 0.7.10 固定，其他依赖由 pip 解析，不是完整锁文件。你本机通过验收后，可用 `python -m pip freeze > requirements.lock.txt` 固化真实可用版本。

参考：https://datawhalechina.github.io/deepagents-in-action/chapters/ch06-async-subagents/ ；https://docs.langchain.com/oss/python/deepagents/async-subagents ；https://docs.langchain.com/langsmith/cli
