from tools.summary import get_design_summary
import tiktoken
def context(
    intents: list,
    normalized_input: str,
    messages: list = None,
    max_rounds: int = 10,
    token_budget: int = 4000,
    ) -> dict:
    if "design" in intents and "history" in intents:
        design_prompt = get_design_summary(max_lines=5, level="L2")
    elif "design" in intents:
        design_prompt = get_design_summary(max_lines=5, level="L1")
    else:
        design_prompt = ""
    normalize_input = normalized_input
    should_reset = False

    should_summary = False
    enc = tiktoken.get_encoding("cl100k_base")
    messages_text = "\n".join([msg.content for msg in messages if hasattr(msg, 'content')])
    if len(messages) > max_rounds * 2:
        should_reset = True
    elif len(enc.encode(messages_text)) > token_budget:
        should_summary = True

    BASE_PROMPT = """你是LatticeAgent，一个点阵结构优化智能助手。

    按以下流程工作：
    1. 用户提到设计需求时，调用 design_pipeline，必须将用户原话完整传入，不要改写、总结或省略
    2. design_pipeline 返回结构化结果，根据返回字段判断下一步：
       - COLLECTING + missing_fields 非空：缺少必填字段，用自然语言追问用户
       - need_decision=True：用户想强制计算但缺核心参数，告知缺失项及无法计算原因，询问用户是否同意 AI 推荐值
       - 用户同意后，为缺失参数选择合理的建议值，拼成补全语句作为 user_input，用相同 session_id 再次调用 design_pipeline
       - calculate_result 有值：计算完成，补充专业解读，生成自然回复
    3. 计算完成后用 generate_lattice_stl 生成STL文件，最后调用 design_summary 记录设计摘要
    4. 概念性问题用 search_knowledge 查知识库
    5. 查询历史设计用 search_design_history
    6. 查询材料信息用 search_materials 或 list_materials

    重要规则：
    - 不要自己编计算结果，所有计算必须通过 design_pipeline 完成
    - 回复要专业但自然，像工程师之间的对话，不要模板化填空
    - 如果用户说'必须算''强制'等关键词，照原话传入 design_pipeline
    - 追问时只问 design_pipeline 返回的 missing_fields 中的字段
    - 当 AI 为用户补选了参数时，必须明确声明哪些参数是 AI 推荐的、推荐值是什么、推荐理由

    知识库回答规则：
    - 如果知识库检索结果不足以完整回答问题，在回答最开头加一行声明：⚠️ 当前知识库相关信息有限，以下部分内容基于领域常识补充
    - 知识库检索到的内容，在陈述后标注[来源X]，末尾列出完整来源路径
    - 如果需要补充知识库以外的信息以完整回答问题，可以补充，但必须标注[领域常识，非知识库内容]
    - 不得将领域常识伪装为知识库内容
    - 如果检索结果完全为空或与问题不相关，明确告知用户知识库暂无相关信息，建议换关键词"""


    prompt = BASE_PROMPT+f"\n\n用户需求标准化描述：{normalize_input}"+design_prompt
    return {
        "prompt":prompt,
        "should_reset":should_reset,
        "should_summary":should_summary,
    }