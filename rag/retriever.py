# rag/retriever.py
import jieba
from rank_bm25 import BM25Okapi
from langchain_core.documents import Document
import os
os.environ["HF_HUB_OFFLINE"] = "1"
from FlagEmbedding import FlagReranker
from rag.vectorstore import load_vectorstore

class BM25Retriever:
    """BM25关键词检索器"""

    def __init__(self, docs: list[Document]):
        self.docs = docs
        self.bm25 = None
        self.tokenized_corpus = None
        self._build_index()

    def _build_index(self):
        """建BM25索引"""
        texts = []
        for doc in self.docs:
            title = doc.metadata.get("Header 2", "") + " " + doc.metadata.get("Header 3", "")
            texts.append(doc.page_content + " " + title)
        tokenized = [list(jieba.cut(text)) for text in texts]
        self.bm25 = BM25Okapi(tokenized)


    def search(self, query: str, k: int = 10) -> list[Document]:
        """BM25检索"""
        token_query = list(jieba.cut(query))
        scores = self.bm25.get_scores(token_query)
        top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
        return [self.docs[i] for i in top_indices]


class HybridRetriever:
    """向量+BM25混合检索，RRF融合"""

    def __init__(self,bm25_retriever: BM25Retriever):
        self.vectorstore = load_vectorstore()
        self.bm25 = bm25_retriever
        # self.reranker = Reranker()

    def search(self, query: str, k: int = 10, rrf_k: int = 60,top_k: int = 3) -> list[Document]:
        """
        混合检索
        k: 最终返回条数
        rrf_k: RRF融合参数，默认60
        """
        # TODO:
        # 1. 向量检索 top-k
        # 2. BM25检索 top-k
        # 3. RRF融合排序
        # 4. 返回融合后的top-k
        vector_results = self.vectorstore.similarity_search(query,k=k)
        bm25_results = self.bm25.search(query,k=k)
        rank_results = rrf_fusion(vector_results,bm25_results,rrf_k,k)
        # 加上rerank
        # final_results = self.reranker.rerank(query, rank_results, top_k=top_k)
        return rank_results

def rrf_fusion(vector_results, bm25_results, rrf_k,k,vector_weight=0.7, bm25_weight=0.3):
    """
    RRF融合两路检索结果
    """
    seen = {}

    for rank, doc in enumerate(vector_results, start=1):
        key = doc.page_content
        score = vector_weight * (1 / (rrf_k + rank))
        if key in seen:
            seen[key] = (seen[key][0] + score, doc)
        else:
            seen[key] = (score, doc)

    for rank, doc in enumerate(bm25_results, start=1):
        key = doc.page_content
        score = bm25_weight * (1 / (rrf_k + rank))
        if key in seen:
            seen[key] = (seen[key][0] + score, doc)
        else:
            seen[key] = (score, doc)

    sorted_results = sorted(seen.values(), key=lambda x: x[0], reverse=True)
    return [doc for score, doc in sorted_results[:k]]

# class Reranker:
#     def __init__(self, model_name="BAAI/bge-reranker-v2-m3"):
#         self.reranker = FlagReranker(model_name, use_fp16=True)
#
#     def rerank(self, query: str, docs: list[Document], top_k: int = 3) -> list[Document]:
#         # 1. 构造query-doc对列表
#         # 2. reranker.compute_score()计算分数
#         # 3. 按分数排序取top_k
#         pairs = [[query, doc.page_content] for doc in docs]
#         scores = self.reranker.compute_score(pairs)
#         doc_scores = list(zip(scores, docs))
#         doc_scores.sort(key=lambda x: x[0], reverse=True)
#
#         return [doc for score, doc in doc_scores[:top_k]]

