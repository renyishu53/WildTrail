"""
Elasticsearch服务 - 索引管理、文档同步、全文搜索
"""
import logging

from elasticsearch import Elasticsearch, ApiError

from config import settings

logger = logging.getLogger(__name__)

_es_client: Elasticsearch | None = None

# IK分词器映射（中文全文搜索字段）
_TEXT_MAPPING = {
    "type": "text",
    "analyzer": "ik_max_word",
    "search_analyzer": "ik_max_word",
}


def get_es() -> Elasticsearch:
    """获取ES客户端（单例）"""
    global _es_client
    if _es_client is None:
        _es_client = Elasticsearch(
            hosts=[settings.ES_URL],
            basic_auth=(
                (settings.ES_USERNAME, settings.ES_PASSWORD)
                if settings.ES_USERNAME and settings.ES_PASSWORD
                else None
            ),
        )
    return _es_client


def create_index(name: str) -> None:
    """创建索引（带中文分词映射）"""
    es = get_es()
    if es.indices.exists(index=name):
        return

    mappings = {
        "properties": {
            "created_at": {"type": "date"},
            "updated_at": {"type": "date"},
        }
    }

    if name == "routes":
        mappings["properties"].update({
            "id": {"type": "integer"},
            "title": _TEXT_MAPPING,
            "category": {"type": "keyword"},
            "region": _TEXT_MAPPING,
            "distance": {"type": "float"},
            "elevation": {"type": "integer"},
            "difficulty": {"type": "keyword"},
            "season": {"type": "keyword"},
            "description": _TEXT_MAPPING,
            "supplies": _TEXT_MAPPING,
            "risk_tips": _TEXT_MAPPING,
            "cover_image": {"type": "keyword"},
            "status": {"type": "keyword"},
            "publisher_id": {"type": "integer"},
            "views": {"type": "integer"},
            "likes": {"type": "integer"},
            "created_at": {"type": "date"},
            "updated_at": {"type": "date"},
        })
    elif name == "products":
        mappings["properties"].update({
            "id": {"type": "integer"},
            "name": _TEXT_MAPPING,
            "category": {"type": "keyword"},
            "price": {"type": "float"},
            "stock": {"type": "integer"},
            "description": _TEXT_MAPPING,
            "is_secondhand": {"type": "boolean"},
            "condition": {"type": "keyword"},
            "seller_id": {"type": "integer"},
            "status": {"type": "keyword"},
            "is_bundle": {"type": "boolean"},
            "images": {"type": "keyword"},
            "created_at": {"type": "date"},
            "updated_at": {"type": "date"},
        })
    elif name == "qa":
        mappings["properties"].update({
            "id": {"type": "integer"},
            "type": {"type": "keyword"},
            "category": {"type": "keyword"},
            "title": _TEXT_MAPPING,
            "content": _TEXT_MAPPING,
            "parent_id": {"type": "integer"},
            "status": {"type": "keyword"},
            "author_id": {"type": "integer"},
            "likes": {"type": "integer"},
            "views": {"type": "integer"},
            "created_at": {"type": "date"},
            "updated_at": {"type": "date"},
        })
    elif name == "hiking_buddies":
        mappings["properties"].update({
            "id": {"type": "integer"},
            "route_id": {"type": "integer"},
            "custom_route": _TEXT_MAPPING,
            "departure_date": {"type": "date"},
            "fitness_level": {"type": "keyword"},
            "recruit_count": {"type": "integer"},
            "description": _TEXT_MAPPING,
            "publisher_id": {"type": "integer"},
            "status": {"type": "keyword"},
            "created_at": {"type": "date"},
            "updated_at": {"type": "date"},
        })

    es.indices.create(index=name, body={"mappings": mappings})


def create_all_indexes() -> None:
    """创建所有业务索引"""
    for name in ["routes", "products", "qa", "hiking_buddies"]:
        create_index(name)


def sync_document(index: str, doc_id: int, body: dict) -> None:
    """索引或更新文档"""
    es = get_es()
    es.index(index=index, id=str(doc_id), body=body, refresh=True)


def delete_document(index: str, doc_id: int) -> None:
    """删除文档（ES不可达时记录日志，不阻断业务）"""
    es = get_es()
    try:
        es.delete(index=index, id=str(doc_id), refresh=True)
    except ApiError as e:
        logger.warning(f"ES删除文档失败 index={index} doc_id={doc_id}: {e}")


def search(
    index: str,
    keyword: str = "",
    filters: dict | None = None,
    page: int = 1,
    page_size: int = 12,
    sort_field: str = "created_at",
    sort_order: str = "desc",
) -> dict:
    """
    ES搜索
    - keyword: 对中文text字段做multi_match
    - filters: term过滤条件dict
    - 返回 {items, total, page, page_size, total_pages}
    - ES不可达时抛出 ApiError，调用方应降级到DB查询
    """
    es = get_es()
    filters = filters or {}

    # 构建bool查询
    must_clauses = []
    filter_clauses = []

    if keyword:
        # 根据索引类型确定搜索字段
        if index == "routes":
            fields = ["title^3", "description", "region", "supplies", "risk_tips"]
        elif index == "products":
            fields = ["name^3", "description"]
        elif index == "qa":
            fields = ["title^3", "content"]
        elif index == "hiking_buddies":
            fields = ["custom_route^2", "description"]
        else:
            fields = ["*"]

        must_clauses.append({
            "bool": {
                "should": [
                    {
                        "multi_match": {
                            "query": keyword,
                            "fields": fields,
                            "type": "phrase",
                            "boost": 4,
                        }
                    },
                    {
                        "multi_match": {
                            "query": keyword,
                            "fields": fields,
                            "type": "cross_fields",
                            "operator": "and",
                        }
                    },
                ],
                "minimum_should_match": 1,
            }
        })

    for k, v in filters.items():
        if v is not None and v != "":
            filter_clauses.append({"term": {k: v}})

    bool_query = {}
    if must_clauses:
        bool_query["must"] = must_clauses
    if filter_clauses:
        bool_query["filter"] = filter_clauses

    body = {
        "query": {"bool": bool_query},
        "from": (page - 1) * page_size,
        "size": page_size,
        "sort": [{sort_field: {"order": sort_order}}],
    }

    result = es.search(index=index, body=body)

    total = result["hits"]["total"]["value"]
    seen_ids = set()
    items = []
    for hit in result["hits"]["hits"]:
        source = hit["_source"]
        item_id = source.get("id")
        if item_id is not None:
            if item_id in seen_ids:
                continue
            seen_ids.add(item_id)
        items.append(source)

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size if total > 0 else 0,
    }
