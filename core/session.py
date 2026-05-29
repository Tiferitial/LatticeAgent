"""
DesignSession 状态机与工具门控
前者用于描述当前会话进行的状态，后者对当前状态进行不同的处理
session ： collecting / computing / generating
"""
from enum import Enum
from typing import Optional
from core.schema import DesignFields, REQUIRED_FIELDS, FIELD_DISPLAY_NAMES

# 阶段设置
class Phase(str, Enum):
    COLLECTING = "collecting"   # 收集用户需求
    COMPUTING = "computing"     # 计算参数/性能
    GENERATING = "generating"   # 生成STL/报告

# 强制放行（提高用户体验）
FORCE_KEYWORDS = ["必须", "强制", "不管", "不要问", "直接算", "跳过"]
FORCE_TRIGGER_COUNT = 2  # 连续两次请求同一操作也触发放行

#状态机
class DesignSession:
    def __init__(self, session_id: str) :
        self.session_id = session_id
        self.phase = Phase.COLLECTING
        self.fields = DesignFields()
        self.force_count : int = 0
        self.force_override : bool = False
        self.last_request_action : Optional[str] = None

    # 阶段轮转
    def try_advance(self) -> bool:
        """
        尝试推进到下一阶段。
        collecting → computing: 必填字段齐全
        computing → generating: 计算已完成
        """
        if self.phase == Phase.COLLECTING:
            if self.can_compute() :
                self.phase = Phase.COMPUTING
                return True
            return False

        if self.phase == Phase.COMPUTING:
            self.phase = Phase.GENERATING
            return True
        return False

    def reset_to_collecting (self):
        """
        回退到colleting 阶段：用户提出了要修改参数的请求
        """
        self.phase = Phase.COLLECTING
        #初始化强制执行
        self.force_override = False
        self.force_count = 0

    #传入参数
    def update_fields (self, new_fields: DesignFields):
        merged = self.fields.model_dump()
        new_merged = new_fields.model_dump()

        for k,v in new_merged.items():
            if v is not None :
                merged[k] = v
        self.fields = DesignFields(**merged)

        #如果用户提出了修改参数的请求
        if self.phase == Phase.COMPUTING or self.phase == Phase.GENERATING:
            critical_changed = any(
                new_merged.get(k) is not None and k in REQUIRED_FIELDS
                for k in REQUIRED_FIELDS
            )

            if critical_changed:
                self.reset_to_collecting()


    #门锁条件
    def can_compute(self) -> bool:
        if self.force_override:
            return True
        return len(self.get_missing_fields()) == 0

    def get_missing_fields(self) -> list[str]:
        missing_fields = []
        for fname in REQUIRED_FIELDS:
            val = getattr(self.fields, fname, None)
            if val is None:
                missing_fields.append(fname)
        return missing_fields

    def get_missing_prompt(self) -> str:
        """生成缺失字段的追问提示"""
        missing = self.get_missing_fields()
        if not missing:
            return ""
        items = [f"- {FIELD_DISPLAY_NAMES.get(f, f)}" for f in missing]
        return "还需要以下信息才能开始计算：\n" + "\n".join(items)

    # 强制放行
    def check_force_trigger (self,user_input : str,request_action : str = "computing") -> bool:
        for kw in FORCE_KEYWORDS:
            if kw in user_input:
                self.force_override = True
                return True

        if request_action == self.last_request_action:
            self.force_count += 1
        else:
            self.force_count = 1
            self.last_request_action = request_action

        if self.force_count >= FORCE_TRIGGER_COUNT:
            self.force_override = True
            return True
        return False

    def get_force_warning (self)-> str:
        missing_fields = self.get_missing_fields()
        if missing_fields is None:
            return ""
        IMPACT_MAP = {
            "load_type": "无法判断点阵变形机制（弯曲/拉伸主导），C/n参数选取可能不准确",
            "load_magnitude": "无法校核结构是否满足强度要求，设计结果缺乏安全裕度验证",
            "load_direction": "无法判断点阵各向异性是否适配载荷方向，可能导致非保守设计",
            "constraint": "无法评估边界条件对结构性能的影响，实际承载可能低于计算值",
            "application": "无法推荐最适合的点阵类型和材料，使用通用默认值",
        }

        lines = ["⚠️ 强制放行提醒：以下信息缺失，设计结果可能不可靠："]
        for f in missing_fields:
            impact = IMPACT_MAP.get(f, "该参数缺失可能影响设计准确性")
            display = FIELD_DISPLAY_NAMES.get(f, f)
            lines.append(f"  - {display}：{impact}")
        lines.append("\n建议后续补充以上信息以优化设计。")

        return "\n".join(lines)

    # --- 状态快照 ---

    def snapshot(self) -> dict:
        """生成状态快照（用于持久化）"""
        return {
            "session_id": self.session_id,
            "phase": self.phase.value,
            "fields": self.fields.model_dump(),
            "force_override": self.force_override,
        }

    @classmethod
    def from_snapshot(cls, data: dict) -> "DesignSession":
        """从快照恢复状态"""
        session = cls(session_id=data["session_id"])
        session.phase = Phase(data["phase"])
        session.fields = DesignFields(**data["fields"])
        session.force_override = data.get("force_override", False)
        return session

    def __repr__(self):
        missing = len(self.get_missing_fields())
        return f"DesignSession(id={self.session_id}, phase={self.phase.value}, missing={missing}/5)"

current_session = DesignSession(session_id="default")