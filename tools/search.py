from langchain_core.tools import tool
from rag.vectorstore import load_vectorstore
from core.database import MaterialDatabase
from typing import Dict, List,Optional
import sqlite3
from core.database import DB_PATH
#数据库初始化
db = MaterialDatabase()

from rag.retriever import HybridRetriever, BM25Retriever
from langchain_core.documents import Document
_hybrid_retriever = None

def _get_hybrid_retriever():
    global _hybrid_retriever
    if _hybrid_retriever is None:
        vectorstore = load_vectorstore()
        all_data = vectorstore.get()
        all_docs = [
            Document(page_content=text, metadata=meta)
            for text, meta in zip(all_data["documents"], all_data["metadatas"])
        ]
        bm25 = BM25Retriever(all_docs)
        _hybrid_retriever = HybridRetriever(bm25_retriever=bm25)
    return _hybrid_retriever

@tool
def search_knowledge(query: str) -> str:
    """搜索点阵结构知识库，回答概念性问题。参数：查询内容"""
    retriever = _get_hybrid_retriever()
    results = retriever.search(query)
    formatted = []
    available_sources = []
    for i, doc in enumerate(results):
        path = " > ".join(filter(None, [
            doc.metadata.get("Header 1", ""),
            doc.metadata.get("Header 2", ""),
            doc.metadata.get("Header 3", ""),
        ]))
        formatted.append(f"[来源{i + 1}：{path}]\n{doc.page_content}")
        available_sources.append(f"来源{i + 1}：{path}")
    footer = "\n\n---\n知识库来源清单：\n" + "\n".join(available_sources)
    return "\n\n---\n\n".join(formatted) + footer
@tool
def search_materials(category: str = None, name_keyword: str = None) -> list:
    """搜索材料数据库，支持按类别或名称关键词筛选。
    category: 材料类别，如 metal/polymer/ceramic
    name_keyword: 材料名称关键词，如 Al、Ti
    """
    return db.search_materials(category=category, name_keyword=name_keyword)

@tool
def get_material(material_id:int) -> Optional[Dict]:
    """根据材料ID获取单个材料的详细信息，包括密度、弹性模量、屈服强度等属性。
    material_id: 材料在数据库中的唯一编号
    """
    return db.get_material(material_id = material_id)

@tool
def list_materials() -> List[Dict]:
    """获取数据库所有数据，返回一个存有所有材料数据的列表
    """
    return db.list_materials()

@tool
def search_design_history(
    query: str = None,
    level: str = "L2",
    material: str = None,
    lattice_type: str = None,
    limit: int = 5,
) -> str:
    """查询历史设计记录，按需返回不同详细级别。
    当用户问历史记录或需要参考历史参数做新设计时调用。
    query: 自然语言查询（模糊匹配设计名称）
    level: 返回级别 L1(摘要)/L2(概要+结果)/L3(完整)，默认L2
    material: 按材料过滤，如 Ti6Al4V
    lattice_type: 按点阵类型过滤，如 Gyroid
    limit: 最多返回几条，默认5
    """
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        sql = "SELECT * FROM design_history WHERE 1=1"
        params = []

        if material:
            sql += " AND material = ?"
            params.append(material)
        if lattice_type:
            sql += " AND lattice_type = ?"
            params.append(lattice_type.lower())
        if query:
            sql += " AND design_name LIKE ?"
            params.append(f"%{query}%")

        sql += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        rows = conn.execute(sql, params).fetchall()

    if not rows:
        return "未找到匹配的历史设计记录。"

    results = []
    for row in rows:
        if level == "L1":
            results.append(
                f"{row['material']}-{row['lattice_type']}-rd{row['relative_density']} "
                f"v{row['version']} ({row['timestamp'][:5] if row['timestamp'] else ''})"
            )
        elif level == "L3":
            results.append(
                f"=== {row['design_name']} v{row['version']} ({row['timestamp']}) ===\n"
                f"  材料: {row['material']}, 点阵: {row['lattice_type']}, 相对密度: {row['relative_density']}\n"
                f"  载荷: {row['load_type']} {row['load_magnitude']}{row['load_unit']} {row['load_direction']} {row['constraint_type']}\n"
                f"  计算结果: {row['calculate_result']}\n"
                f"  STL: {row['stl_path']}\n"
                f"  胞元: size={row['cell_size']}, n={row['n_cells']}, t={row['thickness_param']}\n"
                f"  session_id: {row['session_id']}, AI补填: {row['ai_filled_fields']}, 状态: {row['design_status']}"
            )
        else:  # L2 默认
            calc = row['calculate_result'] or ''
            ai_filled = row['ai_filled_fields'] or ''
            results.append(
                f"{row['material']}-{row['lattice_type']}-rd{row['relative_density']} v{row['version']}\n"
                f"  载荷: {row['load_type'] or ''} {row['load_magnitude'] or ''}{row['load_unit'] or ''} "
                f"{row['load_direction'] or ''} {row['constraint_type'] or ''}\n"
                f"  结果: {calc}\n"
                f"  AI补填: {ai_filled}"
            )

    return "\n\n".join(results)