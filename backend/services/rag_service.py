"""山野智行 — RAG 知识库检索服务

负责将 knowledge_base/ 下的领域文档向量化并构建本地 FAISS 索引，
为 LangGraph 工作流的检索节点提供能力。

设计要点：
- Embedding 走 OpenAI 兼容 API（可接 OpenAI / DeepSeek / 智谱等），不增加本地内存负担。
- 索引构建后持久化到 data/vector_store，后续启动直接加载，避免重复 embedding 调用。
- 模块级单例懒加载，进程内复用同一个向量库实例。
"""
import logging
from pathlib import Path
from typing import Any

from config import settings

logger = logging.getLogger(__name__)

_BASE_DIR = Path(__file__).resolve().parent.parent
_KB_DIR = _BASE_DIR / settings.KNOWLEDGE_BASE_DIR
_STORE_PATH = _BASE_DIR / settings.VECTOR_STORE_PATH

_vector_store: Any = None


def reset_vector_store() -> None:
    """清除进程缓存及本地 FAISS 文件，供知识库更新后重建。"""
    global _vector_store
    _vector_store = None
    for suffix in (".faiss", ".pkl"):
        path = _STORE_PATH.with_suffix(suffix)
        if path.exists():
            path.unlink()


def _embedding() -> Any:
    """构造 OpenAI 兼容的 embedding 客户端。"""
    from langchain_openai import OpenAIEmbeddings

    api_key = settings.EMBEDDING_API_KEY or settings.LLM_API_KEY
    base_url = settings.EMBEDDING_BASE_URL or settings.LLM_BASE_URL or None
    return OpenAIEmbeddings(
        model=settings.EMBEDDING_MODEL,
        api_key=api_key,
        base_url=base_url,
    )


def _load_and_split() -> list[Any]:
    """加载知识库原始文档并按语义切块。

    切分策略偏向中文：优先按二级/三级标题、段落、句号切分，保证每个块语义完整。
    """
    from langchain_community.document_loaders import DirectoryLoader, TextLoader
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    if not _KB_DIR.exists():
        logger.warning("知识库目录不存在: %s", _KB_DIR)
        return []

    loader = DirectoryLoader(
        str(_KB_DIR),
        glob="**/*.md",
        loader_cls=TextLoader,
        loader_kwargs={"encoding": "utf-8"},
    )
    raw_docs = loader.load()
    if not raw_docs:
        logger.warning("知识库为空，未加载到任何 .md 文档: %s", _KB_DIR)
        return []

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=600,
        chunk_overlap=80,
        separators=["\n## ", "\n### ", "\n\n", "\n", "。", "；", " "],
    )
    chunks = splitter.split_documents(raw_docs)
    for chunk in chunks:
        source = chunk.metadata.get("source", "")
        if source:
            try:
                chunk.metadata["kb_source"] = Path(source).resolve().relative_to(_KB_DIR.resolve()).as_posix()
            except ValueError:
                chunk.metadata["kb_source"] = Path(source).name
        else:
            chunk.metadata["kb_source"] = ""
    logger.info("知识库切块完成: 原始 %d 篇 -> 切分 %d 块", len(raw_docs), len(chunks))
    return chunks


def build_vector_store() -> Any:
    """从知识库目录构建向量索引并持久化。"""
    from langchain_community.vectorstores import FAISS

    chunks = _load_and_split()
    if not chunks:
        raise RuntimeError("知识库为空，无法构建向量索引")

    store = FAISS.from_documents(chunks, _embedding())
    _STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    store.save_local(str(_STORE_PATH))
    logger.info("向量索引已构建并持久化: %s（共 %d 个块）", _STORE_PATH, len(chunks))
    return store


def get_vector_store() -> Any:
    """懒加载向量索引：优先加载已持久化索引，缺失则现场构建。"""
    from langchain_community.vectorstores import FAISS

    global _vector_store
    if _vector_store is not None:
        return _vector_store

    if _STORE_PATH.with_suffix(".faiss").exists():
        _vector_store = FAISS.load_local(
            str(_STORE_PATH),
            _embedding(),
            allow_dangerous_deserialization=True,
        )
        logger.info("已加载持久化向量索引: %s", _STORE_PATH)
    else:
        _vector_store = build_vector_store()
    return _vector_store


def _query_terms(query: str) -> list[str]:
    """提取适合 SQL 模糊匹配的词，避免整句查询几乎无法命中。"""
    triggers = (
        "路线", "爬升", "距离", "难度", "区域", "徒步", "装备", "商品", "价格", "库存",
        "购买", "二手", "问答", "经验", "攻略", "露营", "天气", "风险", "急救", "搭子",
    )
    terms = [query.strip()] if query.strip() else []
    terms.extend(term for term in triggers if term in query and term not in terms)
    return terms[:8]


def retrieve_business_context(query: str, limit: int = 4) -> list[str]:
    """从已审核业务数据中检索当前内容；价格和库存只在此处实时读取。"""
    try:
        from models import SessionLocal
        from models.product import Product, ProductStatus
        from models.qa import QA, QAStatus
        from models.route import HikingRoute, RouteStatus
        from sqlalchemy import or_

        db = SessionLocal()
        try:
            terms = _query_terms(query)
            if not terms:
                return []

            def matches(*columns: Any) -> Any:
                return or_(*(column.ilike(f"%{term}%") for term in terms for column in columns))

            rows: list[str] = []
            routes = (
                db.query(HikingRoute)
                .filter(HikingRoute.status == RouteStatus.PUBLISHED, matches(
                    HikingRoute.title, HikingRoute.region, HikingRoute.description,
                    HikingRoute.supplies, HikingRoute.risk_tips,
                ))
                .order_by(HikingRoute.updated_at.desc())
                .limit(limit)
                .all()
            )
            for item in routes:
                rows.append(
                    f"[来源：平台已审核路线，数据时间：{item.updated_at or item.created_at}]\n"
                    f"路线：{item.title}；区域：{item.region}；距离：{item.distance}km；"
                    f"爬升：{item.elevation}m；难度：{getattr(item.difficulty, 'value', item.difficulty)}；"
                    f"季节：{item.season or '未注明'}；描述：{item.description}；"
                    f"物资：{item.supplies or '未注明'}；风险：{item.risk_tips or '未注明'}"
                )

            products = (
                db.query(Product)
                .filter(Product.status == ProductStatus.LISTED, matches(
                    Product.name, Product.description, Product.category,
                ))
                .order_by(Product.updated_at.desc())
                .limit(limit)
                .all()
            )
            for item in products:
                rows.append(
                    f"[来源：平台在售商品，数据时间：{item.updated_at or item.created_at}]\n"
                    f"商品：{item.name}；分类：{getattr(item.category, 'value', item.category)}；"
                    f"价格：{item.price}；库存：{item.stock}；成色：{getattr(item.condition, 'value', item.condition) or '全新'}；"
                    f"描述：{item.description or '未注明'}"
                )

            qa_rows = (
                db.query(QA)
                .filter(QA.status == QAStatus.PUBLISHED, QA.parent_id.is_(None), matches(QA.title, QA.content))
                .order_by(QA.updated_at.desc())
                .limit(limit)
                .all()
            )
            for item in qa_rows:
                rows.append(
                    f"[来源：平台已审核问答，数据时间：{item.updated_at or item.created_at}]\n"
                    f"主题：{item.title}；分类：{getattr(item.category, 'value', item.category)}；内容：{item.content}"
                )
            return rows
        finally:
            db.close()
    except Exception as exc:  # noqa: BLE001 - 数据库不可用时不阻断静态 RAG
        logger.warning("业务数据检索失败，继续使用静态知识库: %s", exc)
        return []


def retrieve(query: str, k: int | None = None) -> list[str]:
    """合并静态知识库和实时业务数据，失败时优雅降级。"""
    top_k = k or settings.RAG_TOP_K
    results: list[str] = []
    try:
        docs = get_vector_store().similarity_search(query, k=top_k)
        results.extend(f"[来源：静态知识库]\n{doc.page_content}" for doc in docs)
    except Exception as exc:  # noqa: BLE001 - 检索失败不应阻断对话
        logger.warning("向量检索失败，降级返回空上下文: %s", exc)
    results.extend(retrieve_business_context(query, limit=max(2, top_k // 2)))
    deduped: list[str] = []
    seen: set[str] = set()
    for item in results:
        normalized = item.strip()
        if normalized and normalized not in seen:
            seen.add(normalized)
            deduped.append(normalized)
    return deduped
