#!/usr/bin/env python3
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

"""Interconnect fail-closed evidence template for SEC18-02.

Replace this template with a collector that, for every link in the operator's
required_links inventory, sends test traffic while protected, removes link
protection while keeping the link up (for example by withdrawing the MACsec
key), sends test traffic again, restores protection, and sends traffic a third
time. Record what was observed in each phase, and always restore protection.

This disrupts traffic on the link; schedule it with the operator.
"""

import json
import os
from datetime import UTC, datetime, timedelta


def main() -> int:
    """Emit demo evidence only when explicitly enabled; otherwise fail closed."""
    if os.environ.get("ISVCTL_DEMO_MODE") != "1":
        print(
            json.dumps(
                {
                    "success": False,
                    "error": "Not implemented - collect interconnect fail-closed evidence for your platform",
                    "links": {},
                }
            )
        )
        return 1

    # TODO: Replace this demo record with observed phases for every link, including failures.
    now = datetime.now(UTC)
    phases = {
        name: {
            "link_up": True,
            "protection_active": protected,
            "traffic_passed": protected,
            "observed_at": (now - timedelta(seconds=age)).isoformat(),
        }
        for name, protected, age in (("protected", True, 20), ("protection_lost", False, 10), ("restored", True, 0))
    }
    links = {
        "demo-pop-link-1": {
            "local_endpoint": "demo-edge-router-1:Ethernet1/1",
            "remote_endpoint": "demo-nvidia-pop:Ethernet1/1",
            "phases": phases,
        }
    }
    print(
        json.dumps({"success": True, "platform": "security", "test_name": "interconnect_fail_closed", "links": links})
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
