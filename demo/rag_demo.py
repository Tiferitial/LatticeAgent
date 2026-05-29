#向量化被墙，换一个网
import os
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
#读取api
from dotenv import load_dotenv
load_dotenv()

# 加载文档
from langchain_community.document_loaders import PyPDFLoader
loader = PyPDFLoader("data/点阵结构知识库.pdf")
docs = loader.load()
print(f"加载了 {len(docs)} 个文档")

# 文本分段
from langchain.text_splitter import RecursiveCharacterTextSplitter
splitter = RecursiveCharacterTextSplitter(
    chunk_size= 500,#按多少字分段
    chunk_overlap = 50 #分段时相邻两段之间的重叠字数
)
splits = splitter.split_documents(docs)
print(f"分成 {len(splits)} 段")  # 加这行

# 3. 向量化 + 存Chroma
from langchain_community.vectorstores import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
embeddings = HuggingFaceEmbeddings(
    model_name="shibing624/text2vec-base-chinese"  # 中文向量化模型
)
print("开始向量化...")  # 加这行

vectorstore = Chroma.from_documents(
    documents=splits,
    embedding=embeddings,
    persist_directory="./chroma_db",
    collection_name="lattice_kb"
)

print("向量库建好了！")  # 加这行
# 4.测试
results = vectorstore.similarity_search("什么是TPMS点阵结构", k=3)
for r in results:
    print(f"---\n{r.page_content[:200]}")

# RAG
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(
    model="deepseek-chat",
    base_url="https://api.deepseek.com",
    temperature=0 #rag一般用0
)
prompt = ChatPromptTemplate.from_messages([
    ("system", "根据以下上下文回答问题，如果上下文中没有相关信息，就说不知道：\n\n{context}"),
    ("human", "{input}")
])

from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser

def format_docs(docs):
    return "\n\n".join(doc.page_content for doc in docs)

rag_chain = (
    {
        "context": vectorstore.as_retriever() | format_docs,
        "input": RunnablePassthrough()#RunnablePassthrough:什么都不做，原样传过去
    }
    | prompt
    | llm
    | StrOutputParser()
)

result = rag_chain.invoke("什么是TPMS点阵结构？它有哪些常见类型？")
print(result)