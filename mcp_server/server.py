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

"""MCP server for document ingestion and text search."""

import io
import json
import math
import os
import re
from typing import Any
from fastapi import FastAPI, File, Form, UploadFile
from mcp.server.fastmcp import FastMCP
from pypdf import PdfReader

# Initialize FastMCP server
mcp = FastMCP("document_ingestion")

# Path to local persistent index file
INDEX_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.json")


import sys
# Redirect stdout to stderr temporarily to avoid polluting FastMCP JSON stream
original_stdout = sys.stdout
sys.stdout = sys.stderr

import numpy as np
import os
os.environ["HF_HUB_OFFLINE"] = "1"

# We defer loading the model to prevent stdout pollution during FastMCP stdio initialization
_model = None

def get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model

# Restore stdout for FastMCP
sys.stdout = original_stdout


def load_index() -> list[dict[str, Any]]:
    """Loads index entries (text and embedding) from the local JSON file index.

    Returns:
        A list of dictionary entries. Returns empty list if load fails or file is missing.
    """
    if os.path.exists(INDEX_FILE):
        try:
            with open(INDEX_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return [item for item in data if isinstance(item, dict) and "text" in item and "embedding" in item]
        except Exception:
            return []
    return []


def save_index(entries: list[dict[str, Any]]) -> None:
    """Saves index entries to the local JSON file index.

    Args:
        entries: The list of dictionary entries to store.
    """
    os.makedirs(os.path.dirname(INDEX_FILE), exist_ok=True)
    with open(INDEX_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)


def chunk_text(text: str, chunk_size: int = 1000, chunk_overlap: int = 200) -> list[str]:
    """Chunks text into smaller segments with overlap using simple word counts.

    Args:
        text: The raw input string content of the document.
        chunk_size: Maximum character count constraint per chunk.
        chunk_overlap: Overlapping characters count target to bridge boundaries.

    Returns:
        A list of chunked string segments.
    """
    chunks: list[str] = []
    words: list[str] = text.split()
    current_chunk: list[str] = []
    current_len: int = 0

    for word in words:
        current_chunk.append(word)
        current_len += len(word) + 1
        if current_len >= chunk_size:
            chunks.append(" ".join(current_chunk))
            # Calculate overlapping words (approximate overlap size in characters)
            # Maximum of 1 word to avoid empty slices.
            overlap_words = current_chunk[-max(1, int(chunk_overlap / 10)):]
            current_chunk = list(overlap_words)
            current_len = sum(len(w) + 1 for w in current_chunk)

    if current_chunk:
        chunks.append(" ".join(current_chunk))

    return chunks


def cosine_similarity(v1: np.ndarray, v2: np.ndarray) -> float:
    """Computes cosine similarity between two vectors."""
    dot_product = np.dot(v1, v2)
    norm_v1 = np.linalg.norm(v1)
    norm_v2 = np.linalg.norm(v2)
    if norm_v1 > 0.0 and norm_v2 > 0.0:
        return float(dot_product / (norm_v1 * norm_v2))
    return 0.0


@mcp.tool()
def search_documents(query: str, top_k: int = 3) -> list[str]:
    """Search indexed documents for relevant information using SentenceTransformer semantic embeddings.

    Args:
        query: The search query text.
        top_k: The number of top relevant chunks to return.

    Returns:
        A list of matching document string chunks, sorted by relevance score descending.
    """
    entries = load_index()
    if not entries:
        return ["No documents have been indexed yet."]

    if not query.strip():
        return []

    # Encode search query
    query_vector = get_model().encode(query)

    scores: list[tuple[float, str]] = []
    for entry in entries:
        chunk_text = entry["text"]
        chunk_vector = np.array(entry["embedding"])
        sim = cosine_similarity(query_vector, chunk_vector)
        scores.append((sim, chunk_text))

    # Sort chunks by similarity score descending
    scores.sort(key=lambda x: x[0], reverse=True)

    # Return top_k results with non-zero similarity
    results = [chunk for sim, chunk in scores[:top_k] if sim > 0.05]
    if not results:
        return ["No relevant chunks found for the query."]
    return results


# Secondary FastAPI application to handle HTTP uploads
mcp_api: FastAPI = FastAPI(title="MCP Document Ingestion API")


@mcp_api.post("/upload")
async def upload_file(file: UploadFile = File(None), text_content: str = Form(None)) -> dict[str, Any]:
    """Ingests and chunks a PDF, TXT, or Markdown document, then updates index.json.

    Args:
        file: The UploadFile payload holding file content.
        text_content: Raw text content to index instead of a file.

    Returns:
        Status dict detailing chunk statistics or error logs.
    """
    text = ""
    if file is not None and file.filename:
        filename = file.filename
        content = await file.read()

        if filename.endswith(".pdf"):
            try:
                pdf_reader = PdfReader(io.BytesIO(content))
                for page in pdf_reader.pages:
                    text += page.extract_text() or ""
            except Exception as e:
                return {"error": f"Failed to parse PDF file: {str(e)}"}
        elif filename.endswith(".txt") or filename.endswith(".md"):
            try:
                text = content.decode("utf-8", errors="ignore")
            except Exception as e:
                return {"error": f"Failed to decode text file: {str(e)}"}
        else:
            return {
                "error": "Unsupported file format. Only PDF, TXT, and Markdown files are allowed."
            }
    elif text_content is not None:
        text = text_content
    else:
        return {"error": "Must provide a file or text content."}

    if not text.strip():
        return {"error": "Document contains no extractable text."}

    new_chunks = chunk_text(text)
    if new_chunks:
        embeddings = get_model().encode(new_chunks).tolist()
        new_entries = [{"text": c, "embedding": e} for c, e in zip(new_chunks, embeddings)]
    else:
        new_entries = []

    current_entries = load_index()
    current_entries.extend(new_entries)
    save_index(current_entries)

    return {
        "status": "success",
        "chunks_added": len(new_chunks),
        "total_chunks": len(current_entries),
    }



if __name__ == "__main__":
    mcp.run("stdio")
