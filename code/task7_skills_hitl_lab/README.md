# Skills + Human-in-the-Loop 教学实践工程

## 1. 教学目标

用一套最小论文复现评估任务理解：Skill 告诉模型怎样做，Tool 执行真实的确定性函数，HITL 决定敏感工具是否执行，LangGraph 负责暂停、保存与恢复。

本工程不会真实发邮件、删除宿主机文件、运行第三方脚本、启动 GPU 实验或对外发布。发布/邮件/实验以进程内日志模拟；只有评分与资源读取是真实操作。默认脚本模型不访问模型 API；真实模型仅在显式使用 `--live` 或选做解释器时连接所配置的服务。

## 2. 目录结构

```text
skills_hitl_lab/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── common.py              # 公共模型、工具请求、审批客户端
├── skill_support.py       # 三种后端、可信评分工具、资源验收
├── 01_skills.py            # 实验一：技能加载与确定性计算
├── 02_hitl.py              # 实验二：四种决策、when、批量审批
├── 03_interrupt.py         # 实验三：LangGraph 底层重放
├── 04_integration.py       # 实验四：Skill + Tool + HITL
├── 05_interpreter.py       # 选做：QuickJS 内存计算（需要真实模型）
├── test_score.py           # 标准库测试，不依赖 Agent 框架
└── skills/paper-review/
    ├── SKILL.md
    ├── references/rubric.md
    ├── assets/report.md
    └── scripts/score.py
```

## 3. Ubuntu 环境准备

建议在现有项目旁边创建独立虚拟环境，不要直接升级原有学习环境。建议使用 Python 3.11 或 3.12。

```bash
unzip skills_hitl_lab.zip
cd skills_hitl_lab
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m pip show deepagents langchain langgraph
```

目标接口版本为第 9 章的 `deepagents==0.7.15`、`langchain==1.4.3`、`langgraph==1.2.13`。未锁定所有传递依赖，并非完整 lockfile；如安装失败，保留原环境并检查 Python 与包版本。默认实验仍需先安装框架依赖，但不需要模型 Key。

## 4. 推荐实验顺序

### 实验 0：先验证确定性算法

```bash
python skills/paper-review/scripts/score.py
python -m unittest -v test_score
```

预期：`confirmed=2`，`total=4`，`unconfirmed` 包含 `weights`、`io_spec`。测试覆盖 16 种布尔组合及非布尔值拒绝。先验证业务算法，再将它注册成 Tool，不依赖 LLM 检查计算正确性。

### 实验 1：Skills

```bash
python 01_skills.py --backend state
python 01_skills.py --backend disk
python 01_skills.py --backend store
```

观察：三种后端提供相同资源，真实 `read_file` 工具返回三个标识，`score_reproducibility` 返回 2/4。`store` 模式还验证同 key 不同 namespace 不可见。磁盘模式只向 Agent 暴露临时目录的技能副本，退出后自动清理；`state`、`store` 默认仅在进程内保存。

注意：脚本模型按预设路径调用工具，因此该测试验证资源可访问和调用机制，不验证 LLM 是否能自主匹配 Skill。若要检验实际选择，请使用后面的 `--live`。

### 实验 2：HITL

```bash
python 02_hitl.py --case mail
```

分别重新运行三次，输入 `approve`、`edit`、`reject`，对比前后日志。`edit` 仅支持两个教学收件人，修改时保留报告正文。

```bash
python 02_hitl.py --case ask
python 02_hitl.py --case short
python 02_hitl.py --case long
python 02_hitl.py --case batch
```

| 实验 | 操作 | 预期现象 |
| --- | --- | --- |
| mail | approve | 原收件人进入日志 |
| mail | edit → review@example.com | 修改后的收件人进入日志 |
| mail | reject | 日志为空 |
| ask | respond → COCO 2017 | 不执行占位工具，模型获得人工答案 |
| short | 10 分钟 | 不触发审批，直接记录模拟实验 |
| long | 60 分钟 | 审批前日志为空 |
| batch | 发送批准、实验拒绝 | 只有发送记录 |

执行所有预设分支验收（这里的自动决策仅为测试，不用于实际审批）：

```bash
python 02_hitl.py --self-test
```

### 实验 3：LangGraph 的底层中断

```bash
python 03_interrupt.py --self-test
```

不使用任何模型，直接调用 `StateGraph`。观察 `review_enter` 出现两次，批准时 `publish` 出现一次，拒绝时从不执行 `publish`。这说明恢复从节点开头重放，而非恢复 Python 函数调用栈。无参数运行固定演示拒绝分支。

### 实验 4：组合实践

```bash
python 04_integration.py
python 04_integration.py --self-test
```

先读 Skill、评分规范和报告模板，调用评分 Tool，随后在 `publish_report` 执行前暂停。批准后模拟发布；拒绝时不发布。验收使用真实工具消息和内存执行日志，而不是脚本模型最终生成的文字。

## 5. 使用自己的 OpenAI 兼容模型

```bash
umask 077
cp .env.example .env
chmod 600 .env
nano .env
```

将 `MODEL_NAME`、`OPENAI_API_BASE`、`OPENAI_API_KEY` 改为你自己的模型服务配置；网关地址应填写支持 OpenAI Chat Completions 接口的 base URL（以实际部署为准）。已有环境变量优先于 `.env`。不要提交 `.env`。

```bash
python 01_skills.py --backend state --live
python 02_hitl.py --case mail --live
python 04_integration.py --live
```

真实模型必须支持 Tool Calling。脚本化模型在固定序列中产生请求，真实模型则自行决定是否调用工具及调用顺序；若没有按 Skill 流程完成任务，验收会报错，应检查模型的 Tool Calling 兼容性、Skill 描述及实际消息，而不是假定代码执行成功。

### 选做：QuickJS 解释器

```bash
python -m pip install 'langchain-quickjs==0.3.9'
python 05_interpreter.py
```

本示例有意只开启纯内存 `eval`，不向解释器开放 PTC 或文件桥接；需要真实模型。根据返回的真实 ToolMessage 检查结果应为 6。解释器内脚本不会自动导入 Skill 的 Python 文件；复用算法可使用经过审查的 Tool 或适当的独立沙箱。不要将需审批的副作用工具放入 PTC 白名单，因为该路径可能绕开常规 HITL。

## 6. 设计边界与验收记录

- `common.py` 的审批客户端按 ID 处理多个标准 Interrupt，按原始顺序处理单个 Interrupt 内的多个动作；非标准业务中断应单独设计处理器。
- 人工决策在调用方收集；Ctrl-C、EOF、超出审批轮数、未知负载等情况下停止，不自动批准。内存 Checkpointer 不能跨程序重启恢复。
- `FilesystemPermission` 保护受管文件工具路径；不是进程级隔离。自定义工具、shell、解释器桥接必须分别限制。此工程不开放宿主机命令执行。
- 内存日志只用来教学，不能保证生产场景 exactly-once。真实发布需要持久化审计、认证授权、幂等键、审批去重及执行边界校验。
- 为简洁起见未引入生产数据库、Agent Server、Docker 配置和 Web 审批 UI。
- 已执行的验证：Python 语法编译通过；标准库评分测试两项通过（含 16 个组合和 3 个非法输入子用例）。当前生成环境未安装 Deep Agents/LangChain/LangGraph 且包安装渠道不可用，未执行上述框架级实验；这些验收命令和预期结果不代表已实测。真实模型网关也未连接验证。

## 7. 参考

- [Skills 教程](https://datawhalechina.github.io/deepagents-in-action/chapters/ch07-skills/)
- [HITL 教程](https://datawhalechina.github.io/deepagents-in-action/chapters/ch09-human-in-the-loop/)
- [Deep Agents Skills](https://docs.langchain.com/oss/python/deepagents/skills)
- [Deep Agents HITL](https://docs.langchain.com/oss/python/deepagents/human-in-the-loop)
- [LangGraph Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [Interpreters](https://docs.langchain.com/oss/python/deepagents/interpreters)
