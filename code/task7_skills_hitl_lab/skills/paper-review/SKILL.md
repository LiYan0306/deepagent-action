---
name: paper-review
description: 当任务要求评估论文复现准备度、检查代码权重依赖或生成复现报告时使用；核对四项证据，计算准备度并输出报告。
---

# 论文复现准备度

流程标识：PAPER-REVIEW-V1

1. 使用 `read_file` 读取 `/skills/paper-review/references/rubric.md`，确认口径。
2. 根据用户提供的证据，逐项确定代码、权重、依赖、输入输出是否确认；未知按未确认计，不得编造。
3. 调用 `score_reproducibility` 工具计算得分。该工具由应用显式注册，内部调用可信的 `scripts/score.py` 算法；不要自行执行任意脚本。
4. 使用 `read_file` 读取 `/skills/paper-review/assets/report.md`，按模板输出。
5. 仅当用户要求发布且 `publish_report` 工具可用时，提交报告审批；拒绝后不重试。最终说明工具实际返回的结果，禁止声称未执行的操作已成功。

评分表示证据完备程度，不代表论文算法真实有效或复现已成功。
