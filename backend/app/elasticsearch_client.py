from elasticsearch import Elasticsearch
from elasticsearch.exceptions import ConnectionError, NotFoundError
import logging
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from app.config import settings

logger = logging.getLogger(__name__)


class ElasticsearchClient:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, "client"):
            es_host = settings.es_host.strip()
            username, password = settings.es_credentials
            kwargs = {
                "hosts": [es_host],
                "request_timeout": 30,
                "verify_certs": False,
            }
            # Only add basic_auth if both username and password are non-empty
            if username and password:
                kwargs["basic_auth"] = (username, password)
            self.client = Elasticsearch(**kwargs)

    def ping(self) -> bool:
        try:
            return self.client.ping()
        except ConnectionError:
            logger.error("Elasticsearch connection failed")
            return False

    def ensure_index(self, index_name: str = None):
        index_name = index_name or settings.es_index_name
        if not self.client.indices.exists(index=index_name):
            self.create_index(index_name)

    def create_index(self, index_name: str = None):
        index_name = index_name or settings.es_index_name
        mapping = {
            "settings": {
                "analysis": {
                    "analyzer": {
                        "default_analyzer": {
                            "type": "standard"
                        }
                    }
                }
            },
            "mappings": {
                "properties": {
                    "notebook_id": {"type": "long"},
                    "document_id": {"type": "long"},
                    "filename": {"type": "keyword"},
                    "doc_category": {"type": "keyword"},
                    "chunk_index": {"type": "integer"},
                    "page_number": {"type": "integer"},
                    "section_title": {"type": "text"},
                    "content": {
                        "type": "text",
                        "fields": {
                            "keyword": {"type": "keyword", "ignore_above": 256}
                        }
                    },
                    "content_vector": {
                        "type": "dense_vector",
                        "dims": settings.es_vector_dims,
                        "index": True,
                        "similarity": "cosine"
                    }
                }
            }
        }
        self.client.indices.create(index=index_name, body=mapping)
        logger.info(f"Elasticsearch index '{index_name}' created")

    def search_chunks(self, query_vector: list, query_text: str, notebook_id: int = None, top_k: int = 10):
        """
        [Deprecated] ES混合查询（KNN + match boost加权）。
        请使用 vector_search + keyword_search + RRF融合 替代。
        notebook_id=None 时不限定 notebook，执行跨 notebook 的全局检索。
        """
        index_name = settings.es_index_name
        must_clauses = [{"term": {"notebook_id": notebook_id}}] if notebook_id is not None else []
        body = {
            "query": {
                "bool": {
                    "must": must_clauses,
                    "should": [
                        {
                            "knn": {
                                "field": "content_vector",
                                "query_vector": query_vector,
                                "k": top_k,
                                "num_candidates": top_k * 2,
                                "boost": 0.6
                            }
                        },
                        {
                            "match": {
                                "content": {
                                    "query": query_text,
                                    "boost": 0.4
                                }
                            }
                        }
                    ]
                }
            },
            "size": top_k,
            "_source": True
        }
        try:
            response = self.client.search(index=index_name, body=body)
            return [hit["_source"] for hit in response["hits"]["hits"]]
        except Exception as e:
            logger.error(f"Elasticsearch search failed: {e}")
            return []

    def vector_search(self, index_name: str, query_vector: list[float], top_k: int = 50, notebook_id: int = None, document_ids: list[int] = None) -> list[dict]:
        """纯KNN向量检索，返回 top_k 结果"""
        bool_query: dict = {"must": [
            {
                "knn": {
                    "field": "content_vector",
                    "query_vector": query_vector,
                    "k": top_k,
                    "num_candidates": top_k * 2
                }
            }
        ]}
        if notebook_id is not None:
            bool_query["filter"] = [{"term": {"notebook_id": notebook_id}}]

        if document_ids is not None:
            bool_query.setdefault("filter", []).append({"terms": {"document_id": document_ids}})

        body = {
            "size": top_k,
            "_source": ["document_id", "notebook_id", "page_number", "heading", "content",
                         "filename", "doc_category", "section_title", "chunk_index", "document_hash"],
            "query": {"bool": bool_query}
        }
        try:
            response = self.client.search(index=index_name, body=body)
            return [{"_id": hit["_id"], "_source": hit["_source"], "_score": hit["_score"]}
                    for hit in response["hits"]["hits"]]
        except Exception as e:
            logger.error(f"Elasticsearch vector search failed: {e}")
            return []

    def keyword_search(self, index_name: str, query_text: str, top_k: int = 50, notebook_id: int = None, document_ids: list[int] = None) -> list[dict]:
        """纯BM25全文检索，返回 top_k 结果"""
        bool_query: dict = {"must": [
            {
                "match": {
                    "content": {
                        "query": query_text,
                        "analyzer": "standard"
                    }
                }
            }
        ]}
        if notebook_id is not None:
            bool_query["filter"] = [{"term": {"notebook_id": notebook_id}}]

        if document_ids is not None:
            bool_query.setdefault("filter", []).append({"terms": {"document_id": document_ids}})

        body = {
            "size": top_k,
            "_source": ["document_id", "notebook_id", "page_number", "heading", "content",
                         "filename", "doc_category", "section_title", "chunk_index", "document_hash"],
            "query": {"bool": bool_query}
        }
        try:
            response = self.client.search(index=index_name, body=body)
            return [{"_id": hit["_id"], "_source": hit["_source"], "_score": hit["_score"]}
                    for hit in response["hits"]["hits"]]
        except Exception as e:
            logger.error(f"Elasticsearch keyword search failed: {e}")
            return []

    def index_chunk(self, chunk_data: dict, index_name: str = None):
        index_name = index_name or settings.es_index_name
        try:
            self.client.index(index=index_name, document=chunk_data)
        except Exception as e:
            logger.error(f"Elasticsearch index failed: {e}")

    def index_chunks_bulk(self, chunks: list[dict], index_name: str = None):
        index_name = index_name or settings.es_index_name
        if not chunks:
            return
        operations = []
        for chunk in chunks:
            operations.append({"index": {"_index": index_name}})
            operations.append(chunk)
        try:
            self.client.bulk(operations=operations)
        except Exception as e:
            logger.error(f"Elasticsearch bulk index failed: {e}")

    def delete_by_document(self, document_id: int, index_name: str = None):
        index_name = index_name or settings.es_index_name
        try:
            self.client.delete_by_query(
                index=index_name,
                body={"query": {"term": {"document_id": document_id}}}
            )
        except Exception as e:
            logger.error(f"Elasticsearch delete by document failed: {e}")


es_client = ElasticsearchClient()
