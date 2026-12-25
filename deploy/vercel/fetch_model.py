"""Build step on Vercel: put the MiniLM model next to the server.

The temp folder of a running server is too small for the Python packages and the model
together, so the model must not be downloaded there.
"""

from pathlib import Path

from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

ONNXMiniLM_L6_V2.DOWNLOAD_PATH = Path(__file__).resolve().parent / "model"
model = ONNXMiniLM_L6_V2(preferred_providers=["CPUExecutionProvider"])
print("Model ready, vector size", len(model(["warm up"])[0]))
(ONNXMiniLM_L6_V2.DOWNLOAD_PATH / ONNXMiniLM_L6_V2.ARCHIVE_FILENAME).unlink()
