from langgraph.graph import StateGraph,END,START
from typing import Optional,TypedDict
from agent.classify import classify
from tools.design_pipeline import design_pipeline
from tools.stl_generator import generate_lattice_stl
from tools.summary import design_summary
from tools.search import search_knowledge, search_materials, list_materials, search_design_history

#现有工具分类：
tools ={
    "design" : [design_pipeline, generate_lattice_stl, design_summary],
    "concept" : [search_knowledge, search_materials, list_materials],
    "history" : [search_design_history],
    "chat" : [],
}


class Mystate(TypedDict):
    user_input : str
    intent : list
    normalized_input: str
    agent_tools : list
#node
def classify_node (state:Mystate) -> dict:
    results = classify(state['user_input'])
    return {
        "intent" : results.intent,
        "normalized_input" : results.normalized_input,
    }

def build_tools_node (state:Mystate) -> dict:
    current_intent = state['intent']
    agent_tools = []
    for k,v in tools.items():
        if k in current_intent:
            agent_tools.extend(v)
    return {
        "agent_tools" : agent_tools,
    }

#画图加点
graph = StateGraph(Mystate)
graph.add_node("classify_node",classify_node)
graph.add_node("build_tools_node",build_tools_node)

#edge
graph.add_edge(START, "classify_node")
graph.add_edge("classify_node","build_tools_node")
graph.add_edge("build_tools_node",END)
app = graph.compile()
