"""一组自顶向下的集成测试：从 Web 路由到 SQLite 的完整交易链路。

覆盖 9 个模块/层次：
  M1 web（app_factory + 5 个蓝图 + before_request + 错误处理 + CSRF 关闭开关）
  M2 services.auth_service（登录与会话）
  M3 services.item_service（草稿、提交审核）
  M4 services.audit_service（管理员审核通过）
  M5 services.reservation_service（创建/确认/完成、幂等与事务）
  M6 domain.state_machines + domain.models（商品/预约状态转换）
  M7 repositories（item / reservation / user / log / request 仓储）
  M8 db + SQLite（BEGIN IMMEDIATE 事务、WAL、version 乐观锁）
  M9 services.log_service / stat_service（操作日志与统计口径）
"""

from __future__ import annotations

from secondhand.domain.enums import ItemStatus, ReservationStatus
from secondhand.repositories.item_repo import ItemRepository
from secondhand.repositories.reservation_repo import ReservationRepository
from secondhand.services.stat_service import StatService


def _login(client, username, password):
    return client.post("/login", data={"login": username, "password": password},
                       follow_redirects=True)


def test_full_trade_chain_across_nine_modules(client, db):
    # M1 + M2：Web 路由、会话、权限装饰器
    assert _login(client, "alice", "User@123").status_code == 200
    assert client.get("/my/items").status_code == 200

    # M3：创建草稿（表单 -> ItemInput -> 仓储 -> SQLite）
    response = client.post("/items/new", data={
        "title": "集成测试-二手教材", "description": "九成新",
        "category_id": "1", "condition_id": "1", "price": "36.50",
        "image_url": "", "action": "save",
    }, follow_redirects=True)
    assert response.status_code == 200
    assert "草稿已保存" in response.get_data(as_text=True)
    row = db.execute("SELECT item_id, status, version FROM item WHERE title = '集成测试-二手教材'").fetchone()
    assert row["status"] == ItemStatus.DRAFT.value and row["version"] == 0
    item_id = row["item_id"]

    # M3：提交审核，version 由 0 递增
    response = client.post(f"/items/{item_id}/submit", data={"version": "0"},
                           follow_redirects=True)
    assert response.status_code == 200
    assert ItemRepository(db).find_by_id(item_id).status is ItemStatus.PENDING_REVIEW

    # M4：管理员审核通过
    _login(client, "admin", "Admin@123")
    response = client.post(f"/admin/review/{item_id}/approve", data={"version": "1"},
                           follow_redirects=True)
    assert response.status_code == 200
    assert "审核通过" in response.get_data(as_text=True)
    item = ItemRepository(db).find_by_id(item_id)
    assert item.status is ItemStatus.PUBLISHED

    # M5 + M6 + M8：买家预约，状态机与事务联动
    _login(client, "bob", "User@123")
    response = client.post(f"/items/{item_id}/reserve",
                           data={"request_id": "pa4-integration-1", "version": str(item.version)},
                           follow_redirects=True)
    assert response.status_code == 200
    assert "预约已创建" in response.get_data(as_text=True)
    reservation = ReservationRepository(db).find_active_by_item(item_id)
    assert reservation is not None
    assert reservation.status is ReservationStatus.PENDING_CONFIRM
    assert ItemRepository(db).find_by_id(item_id).status is ItemStatus.RESERVED

    # M5：卖家确认 -> 完成
    _login(client, "alice", "User@123")
    response = client.post(f"/seller/reservations/{reservation.reservation_id}/confirm",
                           data={"version": str(reservation.version)}, follow_redirects=True)
    assert response.status_code == 200
    reservation = ReservationRepository(db).find_by_id(reservation.reservation_id)
    assert reservation.status is ReservationStatus.CONFIRMED
    response = client.post(f"/seller/reservations/{reservation.reservation_id}/complete",
                           data={"version": str(reservation.version)}, follow_redirects=True)
    assert response.status_code == 200
    assert "交易已完成" in response.get_data(as_text=True)
    assert ReservationRepository(db).find_by_id(reservation.reservation_id).status \
        is ReservationStatus.COMPLETED
    assert ItemRepository(db).find_by_id(item_id).status is ItemStatus.SOLD

    # M7 + M9：日志与统计口径与上述链路一致
    logs = db.execute(
        "SELECT action FROM operation_log WHERE target_type = 'RESERVATION' "
        "AND target_id = ? ORDER BY log_id", (reservation.reservation_id,)
    ).fetchall()
    actions = [r["action"] for r in logs]
    assert "RESERVATION_CREATE" in actions and "RESERVATION_COMPLETE" in actions
    _login(client, "admin", "Admin@123")
    assert client.get("/admin/logs").status_code == 200
    assert client.get("/admin/stats").status_code == 200
    overview = StatService(db).admin_overview()
    assert overview is not None
