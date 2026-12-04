"""技能资源准备：三种后端使用同一份真实 SKILL.md 和资源。"""
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copytree

from deepagents.backends import FilesystemBackend, StateBackend, StoreBackend
from deepagents.backends.utils import create_file_data
from langchain.tools import tool
from langgraph.store.memory import InMemoryStore

from common import ROOT, call, require, tool_results
from langchain_core.messages import AIMessage

SKILL = "/skills/paper-review/"
EVIDENCE = dict(code=True, weights=False, dependencies=True, io_spec=False)
PROMPT = "评估论文复现准备度：代码和依赖已确认，权重与输入输出尚未确认。按技能流程生成报告。"

# 仅从项目自身固定路径加载经过审查的算法，不接受模型传入脚本路径。
spec = importlib.util.spec_from_file_location("trusted_score", ROOT / "skills/paper-review/scripts/score.py")
if spec is None or spec.loader is None:
    raise ImportError("评分模块缺失")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


@tool
def score_reproducibility(code: bool, weights: bool, dependencies: bool, io_spec: bool) -> str:
    """按四项已确认的布尔证据计算论文复现准备度，未确认项传 false。"""
    return json.dumps(module.score(code, weights, dependencies, io_spec), ensure_ascii=False)


def skill_files():
    # 只加载教学资源；不把 __pycache__ 等生成文件传给 Agent。
    relative = ["SKILL.md", "references/rubric.md", "assets/report.md", "scripts/score.py"]
    return {SKILL + name: create_file_data((ROOT / "skills/paper-review" / name).read_text(encoding="utf-8"))
            for name in relative}


def prepare_backend(kind, stack):
    """返回 Agent 构造参数和首轮 State；ExitStack 管理临时磁盘的生命周期。"""
    files = skill_files()
    if kind == "state":
        return {"backend": StateBackend()}, {"files": files}
    if kind == "disk":
        # 复制到隔离的临时目录，不暴露工程目录或 .env。
        root = Path(stack.enter_context(TemporaryDirectory(prefix="skill-lab-")))
        copytree(ROOT / "skills", root / "skills", ignore=lambda p, names: [n for n in names if n == "__pycache__"])
        return {"backend": FilesystemBackend(root_dir=str(root), virtual_mode=True)}, {}
    if kind == "store":
        store = InMemoryStore()
        ns = ("skills", "team-a")
        for path, data in files.items():
            store.put(namespace=ns, key=path, value=data)
        # 同 key、不同 namespace：相互隔离，且不依赖线程 ID。
        require(store.get(ns, SKILL + "SKILL.md") is not None, "预置 Skill 缺失")
        require(store.get(("skills", "team-b"), SKILL + "SKILL.md") is None, "namespace 隔离失败")
        return {"backend": StoreBackend(namespace=lambda _rt: ns), "store": store}, {}
    raise ValueError(f"未知 Backend: {kind}")


def skill_replies():
    # 脚本模型按已知路径回放：验证文件读取和工具执行，不验证模型自主匹配。
    return [call("read_file", file_path=SKILL + "SKILL.md"),
            call("read_file", file_path=SKILL + "references/rubric.md"),
            call("score_reproducibility", **EVIDENCE),
            call("read_file", file_path=SKILL + "assets/report.md")]


def verify_skill(result):
    # 观察真实 ToolMessage；预设模型的最终文字本身不能作为证据。
    messages = tool_results(result)
    for marker in ("PAPER-REVIEW-V1", "RUBRIC-V1", "REPORT-TEMPLATE-V1"):
        require(any(m.name == "read_file" and marker in str(m.content) for m in messages), f"缺少读取证据: {marker}")
    require(any(m.name == "score_reproducibility" and '"confirmed": 2' in str(m.content)
                for m in messages), "评分工具未返回预期 2/4")
    print("[验收] 三份资源读取成功；真实评分结果 2/4")
