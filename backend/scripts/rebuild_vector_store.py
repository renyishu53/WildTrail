"""重建本地 FAISS 知识库索引。

运行：python backend/scripts/rebuild_vector_store.py
"""
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from services import rag_service


if __name__ == "__main__":
    rag_service.reset_vector_store()
    rag_service.build_vector_store()
    print("vector store rebuilt")
