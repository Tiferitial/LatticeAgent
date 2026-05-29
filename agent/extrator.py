from core.schema import DesignFields
from langchain_openai import ChatOpenAI
from config.settings import DEEPSEEK_MODEL,DEEPSEEK_BASE_URL
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser

LLM = ChatOpenAI(
    model=DEEPSEEK_MODEL,
    base_url=DEEPSEEK_BASE_URL,
    temperature=0
)

def get_design_fields(user_input:str,current_result:DesignFields = None)->DesignFields:
    parser = PydanticOutputParser(pydantic_object=DesignFields)
    format_instructions = parser.get_format_instructions()

    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是结构化提取器，从用户输入中提取设计字段\n{format_instructions}"
                   "\n这是已有字段，只更新有变化的{current_result}"),
        ("user", "{user_input}"),
    ])
    if current_result is not None:
        line = []
        for k,v in current_result.model_dump().items():
            if v is not None:
                line.append(f"{k}:{v}")
        str_result = "\n".join(line)
    else:
        str_result = ""

    chain = prompt | LLM | parser
    result = chain.invoke({"user_input": user_input,
                           "format_instructions": format_instructions,
                           "current_result": str_result})
    if current_result is None:
        return result

    merged = current_result.model_dump()
    for k,v in result.model_dump().items():
        if v is not None:
            merged[k] = v
    current_result = DesignFields(**merged)
    return current_result
