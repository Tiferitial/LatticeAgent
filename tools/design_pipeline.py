from langchain_core.tools import tool
from agent.design_graph import app
import uuid
@tool
def design_pipeline(user_input:str, session_id: str = None) -> str:
    """
    唯一的点阵结构设计计算入口。必须将用户原话完整传入。
    当上一次返回的 need_decision 为 True 且用户同意继续时，
    将 AI 建议的缺失参数拼成补全语句传入 user_input，
    session_id 使用上一次的值，以便续接状态。
    传入用户的输入，返回设计流程的回复。
    :param user_input: 用户的输入
    :return:设计流程的回复
    """
    if session_id is None:
        session_id = f"design_{uuid.uuid4().hex[:8]}"
    result = app.invoke(
        {"user_input": user_input},
        config={"configurable": {"thread_id": session_id}}
    )
    print("pipeline返回:", result)
    return result.get("response",{})


# print(design_pipeline.invoke({"user_input": "我就要用Ti6Al4V算一个BCC点阵，必须算，别问了"}))