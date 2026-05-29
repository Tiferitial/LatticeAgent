from typing import TypedDict,Optional
from langgraph.graph import StateGraph,END
import sqlite3
from langgraph.checkpoint.sqlite import SqliteSaver
from core.schema import DesignFields,REQUIRED_FIELDS,FIELD_DISPLAY_NAMES
from core.session import Phase,FORCE_KEYWORDS,FORCE_TRIGGER_COUNT
from core.validator import validate_design
from agent.extrator import get_design_fields

from core.database import MaterialDatabase

db = MaterialDatabase() #  数据库初始化
LATTICE_PARAMS = {
    "gyroid": {"C1": 0.60, "n": 1.60, "C2": 0.40, "m": 1.50},
    "diamond": {"C1": 0.63, "n": 1.50, "C2": 0.45, "m": 1.50},
    "iwp": {"C1": 0.92, "n": 1.60, "C2": 0.35, "m": 1.50},
    "schwarz p": {"C1": 1.00, "n": 1.84, "C2": 0.35, "m": 1.50},
    "bcc": {"C1": 0.20, "n": 2.0, "C2": 0.30, "m": 1.5},
    "bccz": {"C1": 0.30, "n": 2.0, "C2": 0.35, "m": 1.5},
    "fcc": {"C1": 0.30, "n": 1.0, "C2": 0.30, "m": 1.0},
    "octet": {"C1": 0.60, "n": 1.5, "C2": 0.40, "m": 1.5},
}

#state
class MY_State(TypedDict):
    session_id: str
    phase : Phase
    fields : DesignFields
    force_count: int
    force_override: bool
    last_request_action: Optional[str]
    user_input : str
    validate_result : dict
    response : dict
    calculate_result : dict
    need_decision : bool

#node
def received (state: MY_State) -> dict:
    fields = state.get("fields") or DesignFields()
    new_fields = get_design_fields(state["user_input"],fields)

    force_triggered = False
    for kw in FORCE_KEYWORDS:
        if kw in state["user_input"]:
            force_triggered = True
            break

    last_request_action = state.get("last_request_action", None)
    current_request_action = new_fields.model_dump(exclude_none=True)
    force_count = state.get("force_count", 0)
    if current_request_action == last_request_action:
        new_force_count = force_count + 1
    else:
        new_force_count = 1
        last_request_action = current_request_action
    if new_force_count >= FORCE_TRIGGER_COUNT:
        force_triggered = True


    return {
        "fields": new_fields,
        "force_count": new_force_count,
        "force_override": force_triggered,
        "last_request_action": last_request_action
    }

def validate (state: MY_State) -> dict:
    current_fields = state["fields"].model_dump()
    missing = []
    #缺失项
    for kw in REQUIRED_FIELDS:
        val = current_fields.get(kw)
        if val is None:
            missing.append(FIELD_DISPLAY_NAMES.get(kw,kw))

    #硬约束
    constraint_result = validate_design(current_fields["relative_density"],current_fields["wall_thickness"])

    validate_result = {
        "missing_fields": missing,
        "hard_constraint_passed": constraint_result["passed"],
        "warnings": constraint_result["warning"],
    }

    # 决定 phase
    if not missing and constraint_result["passed"]:
        phase = Phase.COMPUTING
    elif state["force_override"]:
        phase = Phase.COMPUTING
    else:
        phase = Phase.COLLECTING

    return {
        "validate_result": validate_result,
        "phase": phase,
    }

def respond (state: MY_State) -> dict:
    validate_result = state["validate_result"]

    # 强制但缺核心参数 → 告知后果 + 给选择
    if state.get("force_override") and state["phase"] == Phase.COMPUTING:
        missing = validate_result.get("missing_fields", [])
        missing_str = "、".join(missing)
        response = {
            "phase": state["phase"],
            "missing_fields": missing,
            "warnings": f"以下参数缺失无法计算：{missing_str}",
            "calculate_result": None,
            "force_override": False,
            "need_decision": True,
        }
    else:
        response = {
        "phase": state["phase"],
        "missing_fields": validate_result.get("missing_fields", []),
        "warnings": validate_result.get("warnings", []),
        "calculate_result": state.get("calculate_result"),
        "force_override": state.get("force_override", False),
        "need_decision": True,
        }

    return {"response": response,}


def caculate (state: MY_State) -> dict:
    current_fields = state["fields"].model_dump()

    lattice_type = current_fields.get("lattice_type")
    if lattice_type is None:
        return {"calculate_result": "请先选择点阵类型（如Gyroid、BCC、Diamond等）"}
    aim_lattice = LATTICE_PARAMS.get(lattice_type.lower())

    aim_material = current_fields.get("material")
    error_1 = f"数据库暂时未收录{aim_material}"
    for i in db.search_materials(aim_material):
        if i.get("name") == aim_material:
            E_s = i.get("elastic_modulus")
            Y_s = i.get("yield_strength")
            break
    else:
        return {"calculate_result": error_1}
    if E_s is not None and Y_s is not None:
        E_1 = aim_lattice["C1"] * E_s * (current_fields.get("relative_density") ** aim_lattice["n"])
        Y_1 = Y_s * (current_fields.get("relative_density") ** aim_lattice["m"]) * aim_lattice["C2"]
        calculate_result = {"E_1": E_1, "Y_1": Y_1}
        return {"calculate_result": calculate_result}
    else:
        return {"calculate_result": error_1}

#graph
graph = StateGraph(MY_State)
#添加节点到图中
graph.add_node("recevied",received)
graph.add_node("validated",validate)
graph.add_node("responded",respond)
graph.add_node("caculated",caculate)

#添加边
graph.add_edge("recevied","validated")

def condition_edge1(state: MY_State):
    missing = state["validate_result"].get("missing_fields", [])
    if state["phase"] == Phase.COMPUTING:
        if not missing:  # 参数齐了，直接算，不管 force_override
            return "caculated"
        if state["force_override"]:  # 缺参数 + 强制 → 进 respond 告知
            return "responded"
        return "responded"  # 缺参数 + 非强制 → 正常追问
    return "responded"

graph.add_conditional_edges("validated",condition_edge1,)
graph.add_edge("caculated","responded")
graph.add_edge("responded",END)
graph.set_entry_point("recevied")

#短期记忆
import os
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db_path = os.path.join(PROJECT_ROOT, "output", "graph_checkpoints.db")
os.makedirs(os.path.dirname(db_path), exist_ok=True)
conn = sqlite3.connect(db_path, check_same_thread=False)
memory = SqliteSaver(conn=conn)

app = graph.compile(checkpointer=memory)


# result = app.invoke(
#     {"user_input": "我要设计一个钛合金的受压支架"},
#     config={"configurable": {"thread_id": "1"}}
# )
# print(result["response"])