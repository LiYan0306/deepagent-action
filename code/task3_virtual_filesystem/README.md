# Task3：Deep Agents 虚拟文件系统实验

针对 [Datawhale 第 3 章](https://datawhalechina.github.io/deepagents-in-action/chapters/ch03-virtual-filesystem/) 的三个验收要求。

## 1. 环境准备

本目录应位于 `/home/liyan/AgentSeek/research_deepagent/task3_virtual_filesystem`。

```bash
cd /home/liyan/AgentSeek/research_deepagent
source .venv/bin/activate   # 若虚拟环境在别处，请替换为实际路径
cd task3_virtual_filesystem
python -m pip install -r requirements.txt
```

Python >= 3.11。可用 `python --version` 检查。

## 2. 模型配置（复用第 2 章，不要提交 API Key）

本程序优先读取系统环境变量，其次会读取父目录 `research_deepagent/.env`，也可读取当前目录 `.env`（不会自动创建）。需提供：

```ini
MODEL_NAME=你的现有模型名
OPENAI_BASE_URL=你已有的 OpenAI 兼容 API 地址（通常以 /v1 结尾）
OPENAI_API_KEY=你的现有 API Key
```

若已有 `OPENAI_API_BASE`，也能被程序识别，无需重复配置。

若模型 API 连接正常却拒绝调用工具，请检查网关和模型是否支持 OpenAI 格式的 `tools` / `tool_calls`；Task3 的 3 个实验必须真实调用工具才能通过。

**不要**把 `.env` 移动到 `workspace/`，不要将敏感资料提交到 Git。项目已有 `.env` 时应复用，不要覆盖。

### LangSmith Trace（可选，验收自动卸载推荐打开）

```ini
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=你的 LangSmith Key
LANGSMITH_PROJECT=deepagents-task3
```

Endpoint 根据你实际 LangSmith 组织所在区域配置，默认 US。**Trace 会上传提示词、工具输入输出等内容到 LangSmith**；公司模型的工作流如禁止外传，请不要启用云端追踪。可用终端结果、实验记录代替。

## 3. 依次运行

```bash
python 01_file_tools.py
python 02_backend_compare.py
python 03_auto_offload.py
# 关闭前面的 Python 进程后，再启动独立进程验证持久化
python 04_verify_restart.py
cat results/experiment_record.md
find workspace -type f
```

前三个脚本需要模型 API，第四个不需要模型 API。

## 4. 要观察什么

| 实验 | 关键观察 | 实际位置 |
|---|---|---|
| 01 | Agent 依次调用 write_file、read_file、grep；文件存在 State | State 中的 `/notes/task3.md`，不是真实磁盘路径 |
| 02 | State 新线程看不到 A 的笔记；FilesystemBackend 写入了真实文件 | `workspace/filesystem/notes/backend_compare.md` |
| 03 | `generate_large_report` 的完整内容写入磁盘；模型收到引用+头尾预览 | `workspace/offload/` 中的卸载文件 |
| 04 | 新 Python 进程仍读取到磁盘文件 | `workspace/filesystem/notes/backend_compare.md` |

**重要边界：** StateBackend 若配持久化 Checkpointer 可以跨进程恢复，不要误以为 StateBackend 永远不能持久化；本实验使用 `InMemorySaver`，重启后不会保留。

**关于 Trace：** 在 LangSmith 查找 `generate_large_report` 工具调用和其后一次模型请求；工具自身的原始输出、经中间件改写后的消息可能在不同层级记录，请以模型实际收到的消息为依据。这里只验证工具结果卸载，未实验对话历史自动总结。

**关于安全：** `FilesystemBackend(root_dir=..., virtual_mode=True)` 是路径约束，不是系统级沙箱；本实验不使用 ShellBackend，且只指向隔离的空目录。若有不可信执行需求仍需真正的容器/沙箱隔离。

## 5. 验收清单

- [ ] 01 的控制台显示 `write_file`、`read_file`、`grep` 已调用，并且 State 中有 `/notes/task3.md`
- [ ] 02 的真实磁盘文件存在；State 新线程无对应文件
- [ ] 03 打印原始长度、缩短后的 ToolMessage、虚拟文件引用、真实路径
- [ ] 在 LangSmith（如允许启用）保存自动卸载前后 Trace 截图
- [ ] 04 在独立 Python 进程显示 PASS
- [ ] 提交 `results/experiment_record.md`、示例代码与必要截图（勿提交密钥）
