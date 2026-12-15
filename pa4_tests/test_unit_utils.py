"""单元与覆盖率测试：子功能 secondhand.utils（时间、校验、分页）。

覆盖目标：utils.py 的语句与分支覆盖率 >= 80%，用例数 >= 10。
"""

from __future__ import annotations

from datetime import datetime

import pytest

from secondhand.domain.errors import ValidationError
from secondhand.utils import (
    Page,
    fmt,
    hours_later,
    human_time,
    money,
    now,
    parse,
    parse_page,
    remaining_text,
    seconds_later,
    text,
)


class TestMoney:
    @pytest.mark.parametrize("raw, expected", [
        ("88.00", 88.0), ("0.01", 0.01), ("12.345", 12.35), (100, 100.0),
    ])
    def test_valid_price(self, raw, expected):
        assert money(raw) == expected

    @pytest.mark.parametrize("raw", ["0", "-1", "abc", "", None, "nan", "inf",
                                    float("inf"), float("nan"), "10000000"])
    def test_invalid_price_raises_validation_error(self, raw):
        with pytest.raises(ValidationError):
            money(raw)

    def test_boundary_upper_limit_is_accepted(self):
        assert money("9999999.99") == 9999999.99


class TestText:
    def test_strip_and_return(self):
        assert text("  标题  ", "标题") == "标题"

    def test_none_is_treated_as_empty(self):
        assert text(None, "描述", required=False) == ""

    def test_required_empty_raises(self):
        with pytest.raises(ValidationError, match="不能为空"):
            text("  ", "标题")

    def test_max_length_raises(self):
        with pytest.raises(ValidationError, match="不能超过"):
            text("x" * 201, "拒绝原因", max_len=200)

    def test_max_length_boundary_passes(self):
        assert text("x" * 200, "拒绝原因", max_len=200) == "x" * 200


class TestTime:
    def test_now_has_millisecond_precision(self):
        assert now().microsecond % 1000 == 0

    def test_fmt_parse_roundtrip(self):
        stamp = datetime(2026, 12, 13, 17, 0, 0, 123000)
        assert parse(fmt(stamp)) == stamp

    def test_fmt_none_and_parse_none(self):
        assert fmt(None) is None
        assert parse(None) is None
        assert parse("") is None

    def test_hours_and_seconds_later(self):
        base = datetime(2026, 1, 1, 0, 0, 0)
        assert hours_later(base, 24) == datetime(2026, 1, 2)
        assert seconds_later(base, -60) == datetime(2025, 12, 31, 23, 59)

    def test_human_time_none_and_blank(self):
        assert human_time(None) == "-"
        assert human_time("") == "-"

    def test_human_time_formats_valid_stamp(self):
        assert human_time("2026-12-13 17:00:00.000000") == "2026-12-13 17:00"

    def test_remaining_text_expired(self):
        assert remaining_text("2020-01-01 00:00:00.000000") == "已超时"

    def test_remaining_text_none(self):
        assert remaining_text(None) == "-"

    def test_remaining_text_hours_and_minutes(self):
        current = datetime(2026, 1, 1, 0, 0, 0)
        future = fmt(hours_later(current, 2))
        assert remaining_text(future, current) == "剩余 2 小时 0 分"

    def test_remaining_text_minutes_only(self):
        current = datetime(2026, 1, 1, 0, 0, 0)
        future = fmt(seconds_later(current, 30 * 60))
        assert remaining_text(future, current) == "剩余 30 分"

    def test_parse_invalid_format_raises_validation_error(self):
        with pytest.raises(ValidationError, match="时间格式不正确"):
            parse("0")

    def test_human_time_invalid_format_returns_dash(self):
        assert human_time("0") == "-"

    def test_remaining_text_invalid_format_returns_dash(self):
        assert remaining_text("0") == "-"


class TestPage:
    def test_parse_page_defaults(self):
        page = parse_page(None, None)
        assert (page.page, page.page_size, page.total) == (1, 20, 0)

    @pytest.mark.parametrize("raw_page, raw_size", [
        ("abc", "20"), ("0", "20"), ("-1", "20"),
        ("1", "0"), ("1", "101"), ("1", "abc"),
    ])
    def test_parse_page_invalid_raises_value_error(self, raw_page, raw_size):
        with pytest.raises(ValueError):
            parse_page(raw_page, raw_size)

    def test_pagination_calculation(self):
        page = Page(page=2, page_size=10, total=21)
        assert page.pages == 3
        assert page.has_prev is True
        assert page.has_next is True
        assert page.offset == 10

    def test_zero_page_size(self):
        assert Page(page=1, page_size=0, total=5).pages == 0

    def test_last_page_has_no_next(self):
        page = Page(page=3, page_size=10, total=21)
        assert page.has_next is False
