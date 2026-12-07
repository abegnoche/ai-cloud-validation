# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Tests for the AWS IAM credential test script."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from botocore.exceptions import ClientError

SCRIPT = (
    Path(__file__).resolve().parents[3] / "configs" / "providers" / "aws" / "scripts" / "iam" / "test_credentials.py"
)


def _load_script() -> ModuleType:
    """Load the script as a module for direct helper testing."""
    spec = importlib.util.spec_from_file_location("aws_iam_test_credentials", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _FakeIam:
    """IAM client whose GetUser fails with the given error codes, then succeeds."""

    def __init__(self, error_codes: list[str]) -> None:
        self.error_codes = list(error_codes)
        self.calls = 0

    def get_user(self) -> dict[str, Any]:
        self.calls += 1
        if self.error_codes:
            code = self.error_codes.pop(0)
            raise ClientError({"Error": {"Code": code, "Message": code}}, "GetUser")
        return {"User": {"UserName": "isv-test-user"}}


class _FakeSession:
    def __init__(self, iam: _FakeIam) -> None:
        self.iam = iam

    def client(self, service: str) -> _FakeIam:
        assert service == "iam"
        return self.iam


@pytest.fixture
def script(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    module = _load_script()
    monkeypatch.setattr(module.time, "sleep", lambda _seconds: None)
    return module


def _access(script: ModuleType, iam: _FakeIam) -> dict[str, Any]:
    result: dict[str, Any] = {"tests": {}}
    script.test_iam_access(_FakeSession(iam), result)
    return result["tests"]["access"]


def test_a_key_iam_has_not_seen_yet_is_retried(script: ModuleType) -> None:
    """STS can accept a new key before IAM does; the access check waits for IAM."""
    iam = _FakeIam(["InvalidClientTokenId", "InvalidClientTokenId"])

    assert _access(script, iam) == {"passed": True, "retries": 2}
    assert iam.calls == 3


def test_a_key_iam_never_accepts_fails_after_the_retries(script: ModuleType) -> None:
    iam = _FakeIam(["InvalidClientTokenId"] * script.MAX_RETRIES)

    access = _access(script, iam)

    assert access["passed"] is False
    assert "InvalidClientTokenId" in access["error"]
    assert iam.calls == script.MAX_RETRIES


def test_access_denied_proves_the_key_authenticates_without_retrying(script: ModuleType) -> None:
    iam = _FakeIam(["AccessDenied"])

    assert _access(script, iam) == {"passed": True, "note": "Access denied (expected)"}
    assert iam.calls == 1
