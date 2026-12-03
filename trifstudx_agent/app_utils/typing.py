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

import uuid
from typing import (
    Literal,
)

from pydantic import (
    BaseModel,
    Field,
)


class Feedback(BaseModel):
    """Represents user feedback for a study session.

    Contains scoring metrics, optional commentary, and metadata identifiers for telemetry.
    """

    score: int | float = Field(description="Feedback score rating (typically 1 to 5).")
    text: str | None = Field(default="", description="Optional free-form text feedback from the student.")
    log_type: Literal["feedback"] = Field(default="feedback", description="Log classification identifier.")
    service_name: Literal["trifstudx-agent"] = Field(default="trifstudx-agent", description="Service logging target.")
    user_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Unique identifier tracking the student."
    )
    session_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Unique identifier tracking the active study session."
    )

