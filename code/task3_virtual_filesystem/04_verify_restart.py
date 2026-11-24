"""实验 04：独立进程验证 FilesystemBackend 的文件重启后仍然存在。"""  # 模块文档字符串：在全新进程中验证磁盘文件持久化

from common import WORKSPACE, append_record  # 导入工作区路径与记录函数

path = WORKSPACE / "filesystem" / "notes" / "backend_compare.md"  # 目标磁盘文件路径（由实验 02 写入）
if not path.is_file():  # 若文件不存在
    raise SystemExit("未找到磁盘文件：请先执行 python 02_backend_compare.py")  # 退出并提示先运行实验 02
content = path.read_text(encoding="utf-8")  # 读取文件内容
if "FS_PERSISTS_456" not in content:  # 若校验标记缺失
    raise SystemExit("磁盘文件存在，但校验标记不匹配")  # 退出并提示标记不匹配
print("PASS：新的 Python 进程仍能读取 FilesystemBackend 的磁盘文件")  # 打印通过信息
print("真实路径：", path)  # 打印真实路径
append_record(  # 追加实验记录
    "实验 04：独立进程持久化检查",  # 章节标题
    [f"- 重启后文件仍存在：`{path}`", "- 校验标记 FS_PERSISTS_456：通过"],  # 事实列表：文件存在且校验标记通过
)  # 记录调用结束
