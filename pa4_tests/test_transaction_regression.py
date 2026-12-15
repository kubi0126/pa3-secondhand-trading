"""D2 回归测试：BEGIN IMMEDIATE 失败时，异常不得被 ROLLBACK 掩盖。

业务代码（item_service / reservation_service / audit_service 等 13 处）全部调用
secondhand.db 的模块级 transaction()；此处用伪连接模拟写锁争用，
直接验证该路径，而不是未被调用的 Database.transaction()。
"""

from __future__ import annotations

import sqlite3

import pytest

import secondhand.db as db_module
from secondhand.db import transaction


class _FailingConnection:
    """BEGIN IMMEDIATE 因写锁争用失败，且没有活动事务。"""

    in_transaction = False

    def __init__(self) -> None:
        self.executed: list[str] = []

    def execute(self, sql: str):
        self.executed.append(sql)
        if sql == "BEGIN IMMEDIATE":
            raise sqlite3.OperationalError("database is locked")
        if sql == "ROLLBACK":
            raise sqlite3.OperationalError("cannot rollback - no transaction is active")
        return None


def test_begin_failure_preserves_original_exception(monkeypatch):
    connection = _FailingConnection()
    monkeypatch.setattr(db_module, "get_db", lambda: connection)
    with pytest.raises(sqlite3.OperationalError, match="database is locked"):
        with transaction():
            pass
    assert "ROLLBACK" not in connection.executed


def test_active_transaction_is_still_rolled_back(monkeypatch):
    class _ActiveConnection(_FailingConnection):
        in_transaction = True

        def execute(self, sql: str):
            self.executed.append(sql)
            if sql == "BEGIN IMMEDIATE":
                raise sqlite3.OperationalError("begin failed with active transaction")
            return None

    connection = _ActiveConnection()
    monkeypatch.setattr(db_module, "get_db", lambda: connection)
    with pytest.raises(sqlite3.OperationalError, match="begin failed"):
        with transaction():
            pass
    assert "ROLLBACK" in connection.executed
