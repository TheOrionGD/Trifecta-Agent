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

"""Unit tests for the MCP document ingestion and search server."""

import os
from collections.abc import Iterator
import shutil
import pytest
from fastapi.testclient import TestClient

from typing import Any
from mcp_server.server import (
    INDEX_FILE,
    chunk_text,
    load_index,
    mcp_api,
    save_index,
    search_documents,
)

# Backup the original index if it exists
BACKUP_FILE = INDEX_FILE + ".bak"


@pytest.fixture(autouse=True)
def setup_and_teardown_index() -> Iterator[None]:
    """Backup index.json, create a clean environment, and restore backup after tests.

    Yields:
        None after completing the initial sandbox directory setup.
    """
    if os.path.exists(INDEX_FILE):
        shutil.copyfile(INDEX_FILE, BACKUP_FILE)
        os.remove(INDEX_FILE)

    yield

    if os.path.exists(INDEX_FILE):
        os.remove(INDEX_FILE)
    if os.path.exists(BACKUP_FILE):
        shutil.copyfile(BACKUP_FILE, INDEX_FILE)
        os.remove(BACKUP_FILE)


def test_chunk_text() -> None:
    """Verify text is correctly split into chunks of appropriate sizes and overlap."""
    text: str = "one two three four five six seven eight nine ten"
    # Set size to split after ~15 characters, which is about 3 words
    chunks: list[str] = chunk_text(text, chunk_size=15, chunk_overlap=5)
    assert len(chunks) > 1
    assert chunks[0].startswith("one")


def test_load_save_index() -> None:
    """Verify that chunks and embeddings can be successfully saved and loaded from index.json."""
    test_entries: list[dict[str, Any]] = [
        {"text": "this is chunk one", "embedding": [0.1, 0.2, 0.3]},
        {"text": "this is chunk two", "embedding": [0.4, 0.5, 0.6]}
    ]
    save_index(test_entries)
    loaded = load_index()
    assert loaded == test_entries


def test_search_documents() -> None:
    """Verify SentenceTransformer search returns the most relevant chunks."""
    from mcp_server.server import get_model
    chunks: list[str] = [
        "Python is a high-level programming language used extensively in data science.",
        "Loops in programming are used to execute a block of code repeatedly.",
        "A class is a blueprint or template for creating objects in object-oriented programming.",
    ]
    embeddings = get_model().encode(chunks).tolist()
    entries = [{"text": c, "embedding": e} for c, e in zip(chunks, embeddings)]
    save_index(entries)

    # Search for loops
    results_loops: list[str] = search_documents("loop repeatedly", top_k=1)
    assert len(results_loops) == 1
    assert "Loops" in results_loops[0]

    # Search for python
    results_python: list[str] = search_documents("data science python language", top_k=1)
    assert len(results_python) == 1
    assert "Python" in results_python[0]

    # Search for classes
    results_class: list[str] = search_documents("objects blueprint class", top_k=1)
    assert len(results_class) == 1
    assert "blueprint" in results_class[0]


def test_upload_api() -> None:
    """Verify document upload, text decoding, chunking and indexing via FastAPI endpoint."""
    client: TestClient = TestClient(mcp_api)

    # Test plain text file upload
    file_content: str = "This is a study guide on algorithms. Algorithms solve computational problems efficiently."
    files = {"file": ("algorithms.txt", file_content, "text/plain")}

    response = client.post("/upload", files=files)
    assert response.status_code == 200
    json_data = response.json()
    assert json_data["status"] == "success"
    assert json_data["chunks_added"] > 0

    # Verify document is searchable now
    results: list[str] = search_documents("algorithms computational problems", top_k=1)
    assert len(results) == 1
    assert "Algorithms" in results[0]

