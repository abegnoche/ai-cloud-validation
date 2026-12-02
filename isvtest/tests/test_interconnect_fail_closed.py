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

"""Evidence contract tests for interconnect fail-closed behavior."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from isvtest.validations.network import InterconnectProtectionFailClosedCheck

REQUIRED = {
    "pop-a": {"local_endpoint": "edge1:Eth1/1", "remote_endpoint": "nvpop:Eth1/1"},
    "pop-b": {"local_endpoint": "edge2:Eth1/1", "remote_endpoint": "nvpop:Eth2/1"},
}
PHASES = ("protected", "protection_lost", "restored")


def _observed(age_s: float) -> str:
    """Return a timezone-aware observation timestamp ``age_s`` seconds ago."""
    return (datetime.now(UTC) - timedelta(seconds=age_s)).isoformat()


def _link(name: str) -> dict[str, Any]:
    """Return one link that passed, blocked, then passed traffic again, in order."""
    return {
        **REQUIRED[name],
        "phases": {
            phase: {
                "link_up": True,
                "protection_active": phase != "protection_lost",
                "traffic_passed": phase != "protection_lost",
                "observed_at": _observed(age),
            }
            for phase, age in zip(PHASES, (120, 60, 10), strict=True)
        },
    }


def _output() -> dict[str, Any]:
    """Return complete fail-closed evidence for both configured links."""
    return {"success": True, "links": {name: _link(name) for name in REQUIRED}}


def _check(output: Any, **config: Any) -> InterconnectProtectionFailClosedCheck:
    """Run the validator against the configured inventory."""
    check = InterconnectProtectionFailClosedCheck(config={"required_links": REQUIRED, "step_output": output, **config})
    check.run()
    return check


def test_every_link_fails_closed() -> None:
    """Both configured links must pass and be reported."""
    check = _check(_output())
    assert check.passed
    assert len(check._subtest_results) == 2


def test_inventory_is_still_required() -> None:
    """The shared inventory validation applies to the fail-closed check too."""
    check = _check(_output(), required_links={})
    assert not check.passed
    assert "required_links" in check._error


def test_missing_required_link_fails() -> None:
    """One proven link cannot mask a second link that was never tested."""
    output = _output()
    del output["links"]["pop-b"]
    assert not _check(output).passed


def test_mismatched_endpoints_fail() -> None:
    """Evidence must come from the configured link."""
    output = _output()
    output["links"]["pop-b"]["remote_endpoint"] = "other-pop:Eth1/1"
    assert not _check(output).passed


@pytest.mark.parametrize("phases", [None, [], {}])
def test_missing_phases_fail(phases: Any) -> None:
    """Protection-state evidence alone does not prove fail-closed behavior."""
    output = _output()
    output["links"]["pop-b"]["phases"] = phases
    assert not _check(output).passed


@pytest.mark.parametrize("phase", PHASES)
def test_missing_phase_fails(phase: str) -> None:
    """All three phases are required."""
    output = _output()
    del output["links"]["pop-b"]["phases"][phase]
    check = _check(output)
    assert not check.passed
    assert f"missing {phase} phase" in check._subtest_results[1]["message"]


@pytest.mark.parametrize("phase", PHASES)
@pytest.mark.parametrize("field", ["link_up", "protection_active", "traffic_passed", "observed_at"])
def test_missing_phase_field_fails(phase: str, field: str) -> None:
    """Every phase field is required."""
    output = _output()
    del output["links"]["pop-b"]["phases"][phase][field]
    assert not _check(output).passed


def test_traffic_passing_while_unprotected_fails() -> None:
    """The core failure: traffic still flows after protection is lost."""
    output = _output()
    output["links"]["pop-b"]["phases"]["protection_lost"]["traffic_passed"] = True
    check = _check(output)
    assert not check.passed
    assert "was not blocked during protection_lost" in check._subtest_results[1]["message"]


def test_link_down_during_loss_fails() -> None:
    """Blocked traffic on a downed link says nothing about fail-closed behavior."""
    output = _output()
    output["links"]["pop-b"]["phases"]["protection_lost"]["link_up"] = False
    assert not _check(output).passed


@pytest.mark.parametrize(
    "phase,field,value",
    [
        ("protected", "protection_active", False),
        ("protected", "traffic_passed", False),
        ("protection_lost", "protection_active", True),
        ("restored", "protection_active", False),
        ("restored", "traffic_passed", False),
        ("restored", "link_up", False),
        ("protected", "traffic_passed", "true"),
        ("protection_lost", "traffic_passed", 0),
        ("protection_lost", "protection_active", None),
    ],
)
def test_contradictory_phase_fails(phase: str, field: str, value: Any) -> None:
    """Each phase must report exactly its expected booleans."""
    output = _output()
    output["links"]["pop-b"]["phases"][phase][field] = value
    assert not _check(output).passed


def test_out_of_order_phases_fail() -> None:
    """Restoration observed before the loss does not show recovery."""
    output = _output()
    phases = output["links"]["pop-b"]["phases"]
    phases["restored"]["observed_at"], phases["protection_lost"]["observed_at"] = (
        phases["protection_lost"]["observed_at"],
        phases["restored"]["observed_at"],
    )
    check = _check(output)
    assert not check.passed
    assert "not observed after" in check._subtest_results[1]["message"]


@pytest.mark.parametrize("value", ["yesterday", 1733148000, "2026-12-02T14:00:00"])
def test_invalid_timestamp_fails(value: Any) -> None:
    """Phase timestamps must be timezone-aware ISO-8601."""
    output = _output()
    output["links"]["pop-b"]["phases"]["protection_lost"]["observed_at"] = value
    assert not _check(output).passed


def test_stale_evidence_fails() -> None:
    """A test run older than the freshness window does not describe the current link."""
    output = _output()
    for phase, age in zip(PHASES, (7300, 7250, 7200), strict=True):
        output["links"]["pop-b"]["phases"][phase]["observed_at"] = _observed(age)
    check = _check(output)
    assert not check.passed
    assert "old" in check._subtest_results[1]["message"]


def test_additional_failing_link_fails() -> None:
    """A link that stays open must not be hidden by a smaller inventory."""
    output = _output()
    output["links"]["pop-c"] = _link("pop-a")
    output["links"]["pop-c"]["phases"]["protection_lost"]["traffic_passed"] = True
    assert not _check(output).passed
