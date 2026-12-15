"""实验四测试公共夹具：把 project/ 加入导入路径，提供 Flask 应用与数据库夹具。"""

from __future__ import annotations

import os
import sys

import pytest

PROJECT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "code"))
if PROJECT not in sys.path:
    sys.path.insert(0, PROJECT)

from secondhand.db import get_db  # noqa: E402
from secondhand.web.app_factory import create_app  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    os.environ["SECONDHAND_BCRYPT_ROUNDS"] = "4"
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "pa4-test.db"),
        "CSRF_ENABLED": False,
        "SEED_DATA": True,
        "SCHEDULER_ENABLED": False,
    })


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def db(app):
    with app.app_context():
        yield get_db()
