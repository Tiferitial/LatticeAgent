from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent
from config.settings import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL
from langgraph.checkpoint.memory import MemorySaver



def create_lattice_agent(tools: list, prompt: str,memory):
    llm = ChatOpenAI(
        model=DEEPSEEK_MODEL,
        base_url=DEEPSEEK_BASE_URL,
        temperature=0
    )
    agent = create_react_agent(
        model=llm,
        tools=tools,
        prompt=prompt,
        checkpointer = memory
    )
    return agent