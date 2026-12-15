"""Hypothesis 模糊测试：对 utils 的输入处理函数做属性测试并收集崩溃用例。

运行：
  python test/fuzz_utils.py            # 生成/更新崩溃用例与结果记录
  python -m pytest test/fuzz_utils.py  # 属性测试（修复缺陷后应全部通过）
"""

from __future__ import annotations

import json
import os
import traceback
from datetime import datetime

from hypothesis import HealthCheck, find, given, settings, strategies as st

from secondhand.domain.errors import ValidationError
from secondhand.utils import human_time, money, parse_page, remaining_text

BASE = os.path.dirname(os.path.abspath(__file__))
FUZZ_DIR = os.path.join(BASE, "fuzz")
CRASH_DIR = os.path.join(FUZZ_DIR, "crashes")

FUZZ_SETTINGS = settings(
    max_examples=500, deadline=None, derandomize=True, database=None,
    suppress_health_check=[HealthCheck.too_slow],
)
FIND_SETTINGS = settings(
    max_examples=1000, deadline=None, derandomize=True, database=None,
    suppress_health_check=[HealthCheck.too_slow],
)


def unexpected_crash(function, value, allowed=()) -> str | None:
    """返回契约外异常的类型名；allowed 中的异常属于该函数的显式校验契约。"""

    try:
        function(value)
    except allowed:
        return None
    except Exception as exc:  # pylint: disable=broad-except
        return type(exc).__name__
    return None


def time_formatter_crash(value: str) -> bool:
    """展示用函数应永远返回字符串，抛出任何异常都属于崩溃。"""

    return any(unexpected_crash(fn, value) is not None
               for fn in (human_time, remaining_text))


@given(st.text(min_size=1, max_size=80))
@FUZZ_SETTINGS
def test_time_formatters_never_crash(value):
    assert not time_formatter_crash(value)


@given(st.text(max_size=40))
@FUZZ_SETTINGS
def test_money_never_crashes(value):
    """金额校验的契约是抛出 ValidationError。"""

    assert unexpected_crash(money, value, (ValidationError,)) is None


def parse_page_with_default(value):
    return parse_page(value, "20")


@given(st.text(max_size=20))
@FUZZ_SETTINGS
def test_parse_page_never_crashes(value):
    """分页校验的契约是抛出 ValueError。"""

    assert unexpected_crash(parse_page_with_default, value, (ValueError,)) is None


TARGETS = [
    ("human_time", human_time, st.text(min_size=1, max_size=80), ()),
    ("remaining_text", remaining_text, st.text(min_size=1, max_size=80), ()),
    ("money", money, st.text(max_size=40), (ValidationError,)),
    ("parse_page", parse_page_with_default, st.text(max_size=20), (ValueError,)),
]


def export_crashes() -> None:
    os.makedirs(CRASH_DIR, exist_ok=True)
    for old in os.listdir(CRASH_DIR):
        if old.endswith(".json"):
            os.remove(os.path.join(CRASH_DIR, old))
    results = {
        "tool": "Hypothesis 6.173.2 (property-based / fuzz testing)",
        "targets": [t[0] for t in TARGETS],
        "strategy": "st.text() 随机字符串，find() 自动最小化反例",
        "settings": {"max_examples": FIND_SETTINGS.max_examples, "derandomize": True,
                     "deadline": None},
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "crashes": [],
        "no_crash_found": [],
    }
    for name, function, strategy, allowed in TARGETS:
        try:
            value = find(
                strategy,
                lambda v, f=function, a=allowed: unexpected_crash(f, v, a) is not None,
                settings=FIND_SETTINGS,
            )
        except Exception as exc:  # NoSuchExample：该目标未找到崩溃输入
            results["no_crash_found"].append({"target": name, "reason": type(exc).__name__})
            print(f"[no crash] {name}: {type(exc).__name__}")
            continue
        try:
            function(value)
            exc_name, tb = "None", ""
        except Exception as exc:  # pylint: disable=broad-except
            exc_name, tb = type(exc).__name__, traceback.format_exc()
        entry = {"target": name, "value": value, "exception": exc_name,
                 "traceback": tb.strip().splitlines()[-4:]}
        results["crashes"].append(entry)
        path = os.path.join(CRASH_DIR, f"{len(results['crashes']):02d}_{name}.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(entry, handle, ensure_ascii=False, indent=2)
        print(f"[crash] {name}: value={value!r} -> {exc_name}; saved {os.path.basename(path)}")
    with open(os.path.join(FUZZ_DIR, "fuzz_results.json"), "w", encoding="utf-8") as handle:
        json.dump(results, handle, ensure_ascii=False, indent=2)
    print("total crashes:", len(results["crashes"]))


if __name__ == "__main__":
    export_crashes()
