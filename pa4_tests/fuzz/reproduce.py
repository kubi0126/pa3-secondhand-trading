"""复现模糊测试收集的崩溃用例。

运行：python test/fuzz/reproduce.py
修复前：打印每个用例的异常栈；修复后：打印目标函数的返回值，证明崩溃已消除。
"""

from __future__ import annotations

import glob
import json
import os
import sys
import traceback

BASE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(BASE, "..", "..", "project"))
sys.path.insert(0, PROJECT)

from secondhand.utils import human_time, money, parse_page, remaining_text  # noqa: E402

FUNCS = {
    "human_time": human_time,
    "remaining_text": remaining_text,
    "money": money,
    "parse_page": lambda value: parse_page(value, "20"),
}


def main() -> None:
    paths = sorted(glob.glob(os.path.join(BASE, "crashes", "*.json")))
    print(f"崩溃用例文件：{len(paths)} 个")
    for path in paths:
        with open(path, encoding="utf-8") as handle:
            entry = json.load(handle)
        name, value = entry["target"], entry["value"]
        print(f"\n--- {os.path.basename(path)} | {name}({value!r}) ---")
        print(f"记录的异常：{entry['exception']}")
        try:
            result = FUNCS[name](value)
        except Exception as exc:  # pylint: disable=broad-except
            print(f"复现崩溃：{type(exc).__name__}: {exc}")
            traceback.print_exc(limit=3)
        else:
            print(f"未崩溃，返回：{result!r}（修复后行为）")


if __name__ == "__main__":
    main()
