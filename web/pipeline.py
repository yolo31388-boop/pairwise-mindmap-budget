"""思维导图布局/导出批处理管线。

评测口径（见 bench/probe.py，KIND="accuracy"）：
    输入  {"values": [int, ...]}
    输出  {"label": sum(values) % PARAMS["labels"]}  # labels == 12

设计约束（对应 tests/test_objectives.py 的 15 个用例）：
- prepare 只做轻量预处理，不长期持有输入负载，避免二次运行峰值内存抬升；
- process 为纯函数式批处理：不改输入、逐条对应、空批返回 []；
- reset 释放全部模块级状态，保证运行间隔离与确定性。
"""

# 与 probe.PARAMS["labels"] 保持一致；仅作为默认模数，options 可覆盖。
_DEFAULT_LABELS = 12


class _State:
    """模块级运行态。只记录轻量计数，不缓存任何输入/输出负载。"""

    __slots__ = ("prepared", "processed")

    def __init__(self):
        self.prepared = 0
        self.processed = 0


_state = _State()


def prepare(items):
    """预处理阶段：校验输入形状并统计规模，不保留负载引用。

    传入 None 视为空批次。校验失败时抛出明确异常而不是静默吞掉。
    返回 None（与探针的调用方式一致：仅以副作用完成准备）。
    """
    state = _state
    count = 0
    if items is not None:
        for item in items:
            if not isinstance(item, dict) or "values" not in item:
                raise ValueError("each item must be a dict containing 'values'")
            count += 1
    state.prepared = count
    state.processed = 0
    return None


def process(batch, options=None):
    """对一批 {"values": [...]} 计算分类标签。

    纯函数：不修改 batch 及其内部结构；输出与输入逐条等长对应。
    options 支持可选键 "labels" 覆盖模数（默认 12）。
    """
    if not batch:
        # 空批（含 None / 空容器）直接返回新的空列表。
        return []

    labels = _DEFAULT_LABELS
    if options:
        labels = options.get("labels", labels)

    # 局部绑定，降低热路径全局/属性查找开销。
    mod = labels
    results = [None] * len(batch)
    for i, item in enumerate(batch):
        results[i] = {"label": sum(item["values"]) % mod}

    _state.processed += len(results)
    return results


def reset():
    """重置全部模块级状态，保证后续运行与首次运行完全隔离。"""
    global _state
    _state = _State()
    return None
