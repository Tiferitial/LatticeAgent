import os
os.environ["HF_HUB_OFFLINE"] = "1"

from langchain.text_splitter import MarkdownHeaderTextSplitter
from langchain_chroma import Chroma
from rag.embeddings import get_embeddings
from config.settings import CHROMA_COLLECTION,CHROMA_PERSIST_DIR,KNOWLEDGE_MD_PATH



def build_vectorstore():
    with open(KNOWLEDGE_MD_PATH, "r", encoding="utf-8") as f:
        text = f.read()
    splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[
            ("#", "Header 1"),
            ("##", "Header 2"),
            ("###", "Header 3"),
        ]
    )
    docs = splitter.split_text(text)
    embeddings = get_embeddings()
    vectorstore = Chroma.from_documents(
        documents=docs,
        embedding=embeddings,
        persist_directory=CHROMA_PERSIST_DIR,
        collection_name=CHROMA_COLLECTION
    )
    print("向量库建好了！")
    return vectorstore

def load_vectorstore():
    """加载已有向量库"""
    embeddings = get_embeddings()
    vectorstore = Chroma(
        persist_directory=CHROMA_PERSIST_DIR,
        embedding_function=embeddings,
        collection_name=CHROMA_COLLECTION
    )
    return vectorstore

if __name__ == "__main__":

    vectorstore = load_vectorstore()
    results = vectorstore.similarity_search("Schwarz P", k=1)
    print(results[0].metadata)