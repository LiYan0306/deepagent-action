"""纯计算函数：可单独执行、单元测试，也可由受控 Tool 调用。"""
import json


def score(code: bool, weights: bool, dependencies: bool, io_spec: bool) -> dict:
    """固定输入得到固定输出；不联网、不写文件、不调用模型。"""
    checks = dict(code=code, weights=weights, dependencies=dependencies, io_spec=io_spec)
    # bool 是 int 的子类，因此显式检查类型，避免 1 或字符串被误当成证据。
    if any(type(value) is not bool for value in checks.values()):
        raise ValueError("所有证据标记必须为布尔值")
    return {
        "confirmed": sum(checks.values()),
        "total": len(checks),
        "unconfirmed": [key for key, value in checks.items() if not value],
    }


if __name__ == "__main__":
    print(json.dumps(score(True, False, True, False), ensure_ascii=False))
