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

"""Evidence contract tests for provider-to-NVIDIA interconnect protection."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from isvtest.validations.network import InterconnectProtectionCheck

REQUIRED = {
    "pop-a": {"local_endpoint": "edge1:Eth1/1", "remote_endpoint": "nvpop:Eth1/1"},
    "pop-b": {"local_endpoint": "edge2:Eth1/1", "remote_endpoint": "nvpop:Eth2/1"},
}


def _observed(age_s: float = 60) -> str:
    """Return a timezone-aware observation timestamp ``age_s`` seconds ago."""
    return (datetime.now(UTC) - timedelta(seconds=age_s)).isoformat()


def _link(name: str) -> dict[str, Any]:
    """Return one fresh, protected link record matching the inventory."""
    return {
        **REQUIRED[name],
        "link_up": True,
        "protection_active": True,
        "protection_evidence": "MKA session secured, cipher GCM-AES-XPN-256",
        "observed_at": _observed(),
    }


def _output() -> dict[str, Any]:
    """Return complete evidence for both configured links."""
    return {"success": True, "links": {name: _link(name) for name in REQUIRED}}


def _check(output: Any, required: Any = REQUIRED, **config: Any) -> InterconnectProtectionCheck:
    """Run the validator with an independently configured link inventory."""
    check = InterconnectProtectionCheck(config={"required_links": required, "step_output": output, **config})
    check.run()
    return check


def test_every_required_link_protected() -> None:
    """Both configured links must pass and be reported."""
    check = _check(_output())
    assert check.passed
    assert len(check._subtest_results) == 2


@pytest.mark.parametrize(
    "required",
    [
        None,
        {},
        [],
        ["pop-a"],
        {"": REQUIRED["pop-a"]},
        {" pop-a": REQUIRED["pop-a"]},
        {"pop-a": None},
        {"pop-a": {"local_endpoint": "edge1:Eth1/1"}},
        {"pop-a": {"local_endpoint": "edge1:Eth1/1", "remote_endpoint": " "}},
    ],
)
def test_invalid_inventory_cannot_pass(required: Any) -> None:
    """An empty or malformed expected inventory is a configuration failure."""
    check = _check(_output(), required)
    assert not check.passed
    assert "required_links" in check._error


@pytest.mark.parametrize("max_age", [0, -1, "3600", 3600.0, True])
def test_invalid_max_age_cannot_pass(max_age: Any) -> None:
    """Freshness must be a positive integer number of seconds."""
    check = _check(_output(), max_evidence_age_s=max_age)
    assert not check.passed
    assert "max_evidence_age_s" in check._error


@pytest.mark.parametrize(
    "output",
    [None, [], {}, {"success": True}, {"success": True, "links": []}, {"success": True, "links": {}}],
)
def test_missing_evidence_fails(output: Any) -> None:
    """No link records means nothing was proven."""
    assert not _check(output).passed


@pytest.mark.parametrize("success", [False, "true", 1, None])
def test_step_success_must_be_boolean(success: Any) -> None:
    """Truthy values cannot stand in for a completed collection step."""
    output = _output()
    output["success"] = success
    assert not _check(output).passed


@pytest.mark.parametrize("field,value", [("skipped", True), ("error", "router unreachable")])
def test_step_error_cannot_pass(field: str, value: Any) -> None:
    """A top-level skip or error masks nothing."""
    output = _output()
    output[field] = value
    assert not _check(output).passed


def test_missing_required_link_fails() -> None:
    """One protected link cannot mask a second link that was never observed."""
    output = _output()
    del output["links"]["pop-b"]
    check = _check(output)
    assert not check.passed
    assert [result["passed"] for result in check._subtest_results] == [True, False]


@pytest.mark.parametrize("field", list(_link("pop-a")))
def test_missing_link_field_fails(field: str) -> None:
    """Every identity, state, evidence, and freshness field is required."""
    output = _output()
    del output["links"]["pop-b"][field]
    assert not _check(output).passed


@pytest.mark.parametrize(
    "field,value",
    [
        ("local_endpoint", "edge9:Eth1/1"),
        ("remote_endpoint", "other-pop:Eth1/1"),
        ("local_endpoint", ""),
        ("link_up", False),
        ("link_up", "true"),
        ("link_up", 1),
        ("protection_active", False),
        ("protection_active", "active"),
        ("protection_active", 1),
        ("protection_evidence", ""),
        ("protection_evidence", "  "),
        ("protection_evidence", True),
        ("observed_at", "yesterday"),
        ("observed_at", 1733148000),
        ("observed_at", "2026-12-02T14:00:00"),
        ("skipped", True),
        ("error", "show macsec failed"),
    ],
)
def test_unproven_or_contradictory_link_fails(field: str, value: Any) -> None:
    """Wrong endpoints, down links, inactive protection, and weak evidence cannot pass."""
    output = _output()
    output["links"]["pop-b"][field] = value
    assert not _check(output).passed


def test_stale_evidence_fails() -> None:
    """Evidence older than the configured window does not describe the current state."""
    output = _output()
    output["links"]["pop-b"]["observed_at"] = _observed(age_s=7200)
    check = _check(output)
    assert not check.passed
    assert "old" in check._subtest_results[1]["message"]


def test_max_age_is_configurable() -> None:
    """A provider may widen the freshness window explicitly."""
    output = _output()
    output["links"]["pop-b"]["observed_at"] = _observed(age_s=7200)
    assert _check(output, max_evidence_age_s=86400).passed


def test_small_clock_skew_tolerated() -> None:
    """Collector clocks slightly ahead of the validator still pass."""
    output = _output()
    output["links"]["pop-b"]["observed_at"] = _observed(age_s=-60)
    assert _check(output).passed


def test_future_evidence_fails() -> None:
    """Timestamps well in the future are not credible observations."""
    output = _output()
    output["links"]["pop-b"]["observed_at"] = _observed(age_s=-3600)
    assert not _check(output).passed


@pytest.mark.parametrize("record", [None, [], True, "up"])
def test_malformed_link_record_fails(record: Any) -> None:
    """Malformed records produce validation failures, not crashes."""
    output = _output()
    output["links"]["pop-a"] = record
    assert not _check(output).passed


@pytest.mark.parametrize("name", ["", " ", " extra", 1])
def test_malformed_link_name_fails(name: Any) -> None:
    """Reject ambiguous link identifiers."""
    output = _output()
    output["links"][name] = _link("pop-a")
    assert not _check(output).passed


def test_additional_unprotected_link_fails() -> None:
    """An unprotected link must not be hidden by a smaller required inventory."""
    output = _output()
    output["links"]["pop-c"] = {**_link("pop-a"), "protection_active": False}
    check = _check(output)
    assert not check.passed
    assert len(check._subtest_results) == 3


def test_additional_protected_link_passes() -> None:
    """Extra links without a configured expectation are still checked for state and evidence."""
    output = _output()
    output["links"]["pop-c"] = _link("pop-a")
    assert _check(output).passed
