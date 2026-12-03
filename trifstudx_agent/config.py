# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Configuration parameters for the Trifstudx agent."""

import json
import os
from typing import Any

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

def load_config() -> dict[str, Any]:
    """Loads configuration options from the config.json file or returns defaults."""
    defaults = {
        "MODEL_NAME": "llama3-70b-8192",
        "WEAKNESS_THRESHOLD": 60.0,
        "QUIZ_LENGTH": 5,
        "PLAN_LENGTH": 7
    }
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return {**defaults, **data}
        except Exception:
            return defaults
    return defaults

_cfg = load_config()

# Model configuration
MODEL_NAME: str = _cfg["MODEL_NAME"]

# Thresholds and counts
WEAKNESS_THRESHOLD: float = float(_cfg["WEAKNESS_THRESHOLD"])
QUIZ_LENGTH: int = int(_cfg["QUIZ_LENGTH"])
PLAN_LENGTH: int = int(_cfg["PLAN_LENGTH"])

