"""面向 HTTP 表单/路由的异常输入模糊测试（Hypothesis）。

与 fuzz_utils.py 的纯函数模糊测试互补：这里从真实 Flask 请求进入，
覆盖表单解析、路由参数、服务校验与错误处理的整条链路。
"""

from __future__ import annotations

import os

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from secondhand.web.app_factory import create_app

WEB_SETTINGS = settings(
    max_examples=60, deadline=None, derandomize=True, database=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
)


@pytest.fixture(scope="module")
def web_client(tmp_path_factory):
    os.environ["SECONDHAND_BCRYPT_ROUNDS"] = "4"
    app = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path_factory.mktemp("fuzz-web") / "fuzz.db"),
        "CSRF_ENABLED": False,
        "SEED_DATA": True,
        "SCHEDULER_ENABLED": False,
    })
    client = app.test_client()
    client.post("/login", data={"login": "alice", "password": "User@123"},
                follow_redirects=True)
    return client


@given(title=st.text(max_size=60), price=st.text(max_size=30),
       image_url=st.text(max_size=40))
@WEB_SETTINGS
def test_item_form_never_returns_500(web_client, title, price, image_url):
    """随机商品表单不得让发布流程出现未处理异常（500）。"""

    response = web_client.post("/items/new", data={
        "title": title, "description": "模糊测试",
        "category_id": "1", "condition_id": "1", "price": price,
        "image_url": image_url, "action": "save",
    })
    assert response.status_code in (200, 302, 400, 422)
    assert "服务器内部错误" not in response.get_data(as_text=True)


@given(username=st.text(max_size=40), password=st.text(max_size=40))
@WEB_SETTINGS
def test_register_form_never_returns_500(web_client, username, password):
    """随机注册表单不得穿透 Web 层错误处理。"""

    response = web_client.post("/register", data={
        "username": username, "phone": "13800000000",
        "password": password, "nickname": "模糊测试",
    })
    assert response.status_code in (200, 302, 400, 422)
    assert "服务器内部错误" not in response.get_data(as_text=True)
