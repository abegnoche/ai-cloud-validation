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

"""Provider-to-NVIDIA interconnect protection evidence template for SEC18-01.

Replace this template with a collector that reads the live state of every link
in the operator's required_links inventory, for example from the edge router
(MACsec MKA session and secure-channel status) or the provider's interconnect
API. Report the endpoints as observed on the link, not as configured in the
inventory. Only report protection_active when traffic is currently protected;
configured-but-not-secured, key negotiation pending, or "should encrypt"
fallback modes are not active protection.
"""

import json
import os
from datetime import UTC, datetime


def main() -> int:
    """Emit demo evidence only when explicitly enabled; otherwise fail closed."""
    if os.environ.get("ISVCTL_DEMO_MODE") != "1":
        print(
            json.dumps(
                {
                    "success": False,
                    "error": "Not implemented - collect interconnect link protection state for your platform",
                    "links": {},
                }
            )
        )
        return 1

    # TODO: Replace this demo record with observed state for every link, including failures.
    links = {
        "demo-pop-link-1": {
            "local_endpoint": "demo-edge-router-1:Ethernet1/1",
            "remote_endpoint": "demo-nvidia-pop:Ethernet1/1",
            "link_up": True,
            "protection_active": True,
            "protection_evidence": "DEMO ONLY: MACsec MKA session secured, cipher GCM-AES-XPN-256",
            "observed_at": datetime.now(UTC).isoformat(),
        }
    }
    print(json.dumps({"success": True, "platform": "security", "test_name": "interconnect_protection", "links": links}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
