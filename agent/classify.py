from agent.extrator import LLM
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from core.schema import ClassifyResult

def classify(user_input:str)-> ClassifyResult:
    parser = PydanticOutputParser(pydantic_object=ClassifyResult)
    format_instructions = parser.get_format_instructions()

    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是意图分类器，对用户的输入进行语义联想，将用户意图分类并改写为标准化描述\n{format_instructions}"
         "当用户输入包含多种意图时，按优先级排列：design > history > concept > chat"
         "示例：上次TC4的BCC效果怎么样，换成Ti6Al4V再算一下 → intent: design,history"
                   ),
        ("user", "{user_input}"),
    ])

    chain = prompt|LLM|parser
    classify_results = chain.invoke({
        "format_instructions" : format_instructions,
        "user_input": user_input,
    })
    return classify_results
