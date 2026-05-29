from agent.router_graph import app
from agent.context import context
from agent.lattice_agent import create_lattice_agent
from tools.summary import get_design_summary
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from config.settings import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL
import uuid

# 全局 memory 实例
memory = MemorySaver()

def compress_messages(messages: list) -> list:
    """将前半段对话压缩为摘要，保留最近轮次"""
    if len(messages) <= 4:
        return messages

    split = len(messages) // 2
    old_messages = messages[:split]
    recent_messages = messages[split:]

    # 拼接老消息
    old_text = "\n".join([
        f"{'用户' if msg.type == 'human' else '助手'}: {msg.content}"
        for msg in old_messages if hasattr(msg, 'content')
    ])

    # LLM 压缩
    llm = ChatOpenAI(model=DEEPSEEK_MODEL, base_url=DEEPSEEK_BASE_URL, temperature=0)
    summary = llm.invoke(
        f"请将以下对话历史压缩为一段简洁摘要，保留关键设计参数和决策信息：\n\n{old_text}"
    ).content

    # 用一条系统消息替代老对话
    from langchain_core.messages import SystemMessage
    compressed = [SystemMessage(content=f"[对话摘要] {summary}")] + recent_messages
    return compressed


def main():
    session_id = f"user_{uuid.uuid4().hex[:8]}"
    print("LatticeAgent 启动中！输入问题开始对话，输入 q 退出\n")

    while True:
        user_input = input("你: ")
        if user_input.lower() == "q":
            print("再见！")
            break

        # 1. 路由
        router_result = app.invoke({"user_input": user_input})
        intents = router_result["intent"]
        normalized_input = router_result["normalized_input"]
        agent_tools = router_result["agent_tools"]

        # 2. 用临时 prompt 创建 agent，读取历史状态
        config = {"configurable": {"thread_id": session_id}}
        temp_agent = create_lattice_agent(agent_tools, "temp", memory)
        state = temp_agent.get_state(config)
        messages = state.values.get("messages", [])

        # 3. 上下文管理
        ctx = context(intents, normalized_input, messages)

        # 4. 处理重置
        if ctx["should_reset"]:
            session_id = f"user_{uuid.uuid4().hex[:8]}"
            config = {"configurable": {"thread_id": session_id}}
            messages = []

        # 5. 处理摘要压缩
        if ctx["should_summary"] and messages:
            compressed = compress_messages(messages)
            temp_agent.update_state(config, {"messages": compressed}, as_node="agent")

        # 6. 用最终 prompt 创建正式 agent
        agent = create_lattice_agent(agent_tools, ctx["prompt"], memory)

        # 7. 执行
        result = agent.invoke(
            {"messages": [{"role": "user", "content": normalized_input}]},
            config=config
        )
        for msg in result["messages"]:
            if msg.type == "tool":
                print(f"[TOOL调用] {msg.name} -> {msg.content[:500]}")
            elif msg.type == "ai" and msg.tool_calls:
                print(f"[AI决定调用] {[tc['name'] for tc in msg.tool_calls]}")

        for msg in reversed(result["messages"]):
            if msg.type == "ai" and msg.content:
                print(f"\nLatticeAgent: {msg.content}\n")
                break
if __name__ == "__main__":
    main()