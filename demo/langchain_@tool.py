from dotenv import load_dotenv
load_dotenv()
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(
    model="deepseek-chat",
    base_url="https://api.deepseek.com",
    temperature=0.7,
)
from langchain_core.tools import tool

@tool
def calculate_stress(force:float,area:float) -> float:
    """计算应力，应力 = 力 / 面积，单位MPa"""
    return force/area

llm_with_stress = llm.bind_tools([calculate_stress])

response = llm_with_stress.invoke("如果力是1000N，面积是50mm²，应力是多少？")

for tc in response.tool_calls:
    if tc["name"] == "calculate_stress":
        result = calculate_stress.invoke(tc["args"])
        print(f"计算结果: {result} MPa")

print(response.tool_calls)