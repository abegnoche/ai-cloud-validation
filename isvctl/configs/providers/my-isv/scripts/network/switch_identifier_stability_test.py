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


"""Switch identifier stability template for CNP08-05.

DISRUPTIVE. Replace this template with a step that, for each switch in scope:

  1. Reads its identifier, boot time, and firmware version from your platform
  2. Reboots it, waits for it to return, and reads identifier and boot time again
  3. Updates its firmware, waits for it to return, and reads identifier and
     firmware version again

Key each record by the identifier read in step 1, and report the values you
read back, not the ones you expect. Run against switches that are drained or
out of service.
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
                    "error": "Not implemented - reboot and update firmware on switches for your platform",
                    "switches": {},
                }
            )
        )
        return 1

    # TODO: Replace this demo record with values read back from every switch in scope.
    now = datetime.now(UTC)
    switches = {
        "demo-leaf-switch-1": {
            "reboot": {
                "booted_at_before": (now - timedelta(days=30)).isoformat(),
                "booted_at_after": now.isoformat(),
                "identifier_after": "demo-leaf-switch-1",
            },
            "firmware_update": {
                "firmware_before": "demo-1.0.0",
                "firmware_after": "demo-1.1.0",
                "identifier_after": "demo-leaf-switch-1",
            },
        }
    }
    output = {
        "success": True,
        "platform": "network",
        "test_name": "switch_identifier_stability",
        "switches": switches,
    }
    print(json.dumps(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
