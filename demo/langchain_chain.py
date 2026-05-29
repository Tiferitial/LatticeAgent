from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from dotenv import load_dotenv
load_dotenv()
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(
    model="deepseek-chat",
    base_url="https://api.deepseek.com",
    temperature=0.7,
)

prompt = ChatPromptTemplate.from_messages([
    ("system", "你是一个点阵结构优化专家，用简洁的中文回答"),
    ("user", "{question}")
])

chain = prompt|llm|StrOutputParser()

result = chain.invoke({"question": "BCC和FCC点阵结构有什么区别？"})
print(result)

