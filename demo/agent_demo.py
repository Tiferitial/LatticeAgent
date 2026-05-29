
import dotenv
dotenv.load_dotenv()


from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

#加载向量库
import os
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["HF_HUB_OFFLINE"] = "1"  # 加这行，跳过联网检查


from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
print("开始加载向量化...")  # 加这行
embeddings = HuggingFaceEmbeddings(
    model_name="shibing624/text2vec-base-chinese",  # 中文向量化模型
    model_kwargs={"local_files_only": True}  # 只用本地缓存
)
vectorstore = Chroma(
    persist_directory="./chroma_db",
    embedding_function=embeddings,
    collection_name="lattice_kb"
)
print("向量库加载了！")  # 加这行

# 定义工具
@tool
def calculate_stress(force: float, area: float) -> float:
    """计算应力，参数：力，受力面积"""
    return force / area

@tool
def calculate_strain(stress: float, elastic_modulus: float) -> float:
    """计算应变，应力(MPa)除以弹性模量(GPa)"""
    return stress / (elastic_modulus * 1000)

@tool
def estimate_modulus(relative_density: float, base_modulus: float) -> float:
    """用Gibson-Ashby模型估算点阵弹性模量，参数：相对密度和基体弹性模量(GPa)"""
    return base_modulus * (relative_density ** 2) * 1000  # 返回MPa

@tool
def search_lattice_konwledge(query:str) -> str:
    """根据点阵向量库，回答问题"""
    results = vectorstore.similarity_search(query, k=3)
    return "\n\n".join([doc.page_content for doc in results])

tools = [
    calculate_stress,
    calculate_strain,
    estimate_modulus,
    search_lattice_konwledge
]

llm = ChatOpenAI(
    model="deepseek-chat",
    base_url="https://api.deepseek.com/v1",
    temperature=0
)

# prompt = ChatPromptTemplate.from_messages([
#     ("system","你是一个点阵结构优化助手，可以帮助用户计算应力、应变和估算点阵弹性模量。需要计算时主动使用工具。"),
#     ("user","{question}")
# ])# create_react_agent 里面，prompt里面传的是字符串，用于ai自己对话迭代

prompt = "你是LatticeAgent，一个点阵结构优化智能助手。概念性问题用search_knowledge查知识库，计算问题用计算工具。回答要专业准确。"

agent = create_react_agent(
    model = llm,
    tools = tools,
    prompt = prompt
)

# 4. 测试概念问题
result1 = agent.invoke({
    "messages": [{"role": "user", "content": "什么是TPMS点阵结构？它和支柱型点阵有什么区别？"}]
})
for msg in result1["messages"]:
    msg.pretty_print()

# 5. 测试混合问题（既查又算）
result2 = agent.invoke({
    "messages": [{"role": "user", "content": "Gyroid点阵的特点是什么？如果用Ti6Al4V做相对密度0.2的Gyroid，估算弹性模量"}]
})
for msg in result2["messages"]:
    msg.pretty_print()