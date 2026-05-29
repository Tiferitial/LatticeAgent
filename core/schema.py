"""
Pydantic schema 方法 ：结构化字段提取的数据模型
主要是通过人工定义schema类型来让 LLM的输出字段锁定在schema所编写的数据类型里，
在项目中主要是防止LLM在提取用户信息时，出现如多增字段、拼写错误，类型错误的问题
用optional来让未填写的字段NONE
"""

from typing import Optional, List,Literal
from pydantic import BaseModel,Field

class ClassifyResult(BaseModel):
    intent: list[Literal["design", "concept", "history", "chat"]]= Field(
        description="用户输入中包含的所有意图"
    )
    normalized_input: str = Field(
        description="将用户输入根据意图，改写为标准化描述，提取关键参数信息,改写时必须覆盖所有意图的关键信息，每个意图对应的内容都要保留"
    )
    class Config:
        # 不允许LLM编造额外字段
        extra = "forbid"


# 提取结构化字段
class DesignFields(BaseModel):
    # 必填字段
    load_type: Optional[str] = Field(
        None,
        description = "载荷类型，如: 压缩/拉伸/剪切/扭转/冲击/疲劳/多轴"
                                     )

    load_magnitude: Optional[float] = Field(
        None,
        description = "载荷大小，单位N或MPa，需结合load_unit一起理解"
    )

    load_direction: Optional[str] = Field(
        None,
        description="载荷方向，如: 轴向/径向/多向"
    )
    constraint: Optional[str] = Field(
        None,
        description="边界约束条件，如: 两端固定/悬臂/一端固定一端自由"
    )
    application: Optional[str] = Field(
        None,
        description="应用场景，如: 航空航天支架/医疗器械植入体/散热器/吸能结构"
    )

    # --- 可选字段（有助于推荐和校验） ---
    material: Optional[str] = Field(
        None,
        description="材料，如: Ti6Al4V/AlSi10Mg/316L/IN718"
    )
    lattice_type: Optional[str] = Field(
        None,
        description="点阵类型偏好，如: Gyroid/BCC/Diamond/IWP/FCC/Octet"
    )
    relative_density: Optional[float] = Field(
        None,
        description="目标相对密度(ρ/ρ_s)，范围0.05~0.6"
    )
    target_modulus: Optional[float] = Field(
        None,
        description="目标等效弹性模量，单位MPa或GPa"
    )
    target_strength: Optional[float] = Field(
        None,
        description="目标等效屈服强度，单位MPa"
    )
    cell_size: Optional[float] = Field(
        None,
        description="胞元尺寸，单位mm"
    )
    wall_thickness: Optional[float] = Field(
        None,
        description="壁厚/支柱直径，单位mm"
    )
    manufacturing_process: Optional[str] = Field(
        None,
        description="制造工艺，如: SLM/EBM/DMLS"
    )
    # --- 元数据 ---
    load_unit: Optional[str] = Field(
        None,
        description="载荷单位，如: N/kN/MPa/GPa"
    )

    class Config:
        # 不允许LLM编造额外字段
        extra = "forbid"

# 字段映射表 — 将自然语言转化为标准字段
FIELD_ALIASES = {
    "load_type": {
        "压": "压缩", "受压": "压缩", "抗压": "压缩", "compression": "压缩",
        "拉": "拉伸", "受拉": "拉伸", "抗拉": "拉伸", "tension": "拉伸",
        "剪": "剪切", "受剪": "剪切", "shear": "剪切",
        "扭": "扭转", "受扭": "扭转", "torsion": "扭转",
        "撞": "冲击", "碰撞": "冲击", "冲击": "冲击", "impact": "冲击",
        "疲劳": "疲劳", "循环": "疲劳", "fatigue": "疲劳",
    },
    "lattice_type": {
        "gyroid": "Gyroid", "螺旋": "Gyroid", "三重周期极小曲面": "Gyroid",
        "bcc": "BCC", "体心立方": "BCC",
        "bccz": "BCCZ", "体心立方加柱": "BCCZ",
        "fcc": "FCC", "面心立方": "FCC",
        "diamond": "Diamond", "金刚石": "Diamond",
        "iwp": "IWP", "neovius": "Neovius",
        "octet": "Octet", "八面体": "Octet",
        "p_surface": "Schwarz P", "schwarz": "Schwarz P",
        "kelvin": "Kelvin", "开尔文": "Kelvin",
    },
    "material": {
        "钛合金": "Ti6Al4V", "钛": "Ti6Al4V", "ti64": "Ti6Al4V", "ti6al4v": "Ti6Al4V",
        "铝合金": "AlSi10Mg", "铝": "AlSi10Mg", "alsi10mg": "AlSi10Mg",
        "不锈钢": "316L", "316l": "316L", "316ss": "316L",
        "高温合金": "IN718", "in718": "IN718", "inconel": "IN718",
        "钴铬": "CoCr", "cobalt chrome": "CoCr",
    },
    "constraint": {
        "两端固定": "两端固定", "fixed-fixed": "两端固定",
        "悬臂": "悬臂", "cantilever": "悬臂",
        "一端固定一端自由": "一端固定一端自由",
        "简支": "简支", "simply supported": "简支",
    },
    "manufacturing_process": {
        "slm": "SLM", "选区激光熔化": "SLM", "激光粉末床": "SLM",
        "ebm": "EBM", "电子束熔化": "EBM",
        "dmls": "DMLS", "直接金属激光烧结": "DMLS",
    },
}

def normalize_field (field_name: str, raw_value: str) -> str:
    if field_name not in FIELD_ALIASES:
        return raw_value

    aliases = FIELD_ALIASES[field_name]
    # 先精确匹配（小写化）
    key = raw_value.strip().lower()
    if key in aliases:
        return aliases[key]

    # 再做包含匹配（用户可能说"受压缩载荷"包含"压缩"）
    for alias_key, standard_val in aliases.items():
        if alias_key in key:
            return standard_val

    return raw_value

# 3. 必填字段定义 — DesignSession状态机使用
REQUIRED_FIELDS = [
    "load_type",
    "load_magnitude",
    "load_direction",
    "constraint",
    "material",
    "relative_density",
    "lattice_type",
]

# 字段中文名（用于追问提示）
FIELD_DISPLAY_NAMES = {
    "load_type": "载荷类型（压缩/拉伸/剪切等）",
    "load_magnitude": "载荷大小（多少N或MPa）",
    "load_direction": "载荷方向（轴向/径向/多向）",
    "constraint": "边界约束（两端固定/悬臂等）",
    "application": "应用场景（航空航天支架/医疗植入体等）",
    "material": "材料偏好（Ti6Al4V/AlSi10Mg等）",
    "lattice_type": "点阵类型偏好（Gyroid/BCC/Diamond等）",
    "relative_density": "目标相对密度",
    "target_modulus": "目标等效弹性模量",
    "target_strength": "目标等效屈服强度",
    "cell_size": "胞元尺寸",
    "wall_thickness": "壁厚/支柱直径",
    "manufacturing_process": "制造工艺（SLM/EBM等）",
    "load_unit": "载荷单位",
}

# 4. DesignParams — 完整计算输入（提取+补全后）
class DesignParams(BaseModel):
    """
    传递给计算函数的完整参数集。
    由 DesignFields 补全材料属性、C/n参数后生成。
    """
    # 材料属性（从数据库查询补全）
    material_name: str
    E_s: float = Field(description="基体弹性模量 (MPa)")
    sigma_s: float = Field(description="基体屈服强度 (MPa)")
    rho_s: float = Field(description="基体密度 (kg/m³)")

    # 点阵参数
    lattice_type: str
    C1: float = Field(description="Gibson-Ashby 刚度系数")
    n: float = Field(description="Gibson-Ashby 刚度指数")
    C2: float = Field(description="Gibson-Ashby 强度系数")
    m: float = Field(description="Gibson-Ashby 强度指数")

    # 设计参数
    relative_density: float = Field(ge=0.05, le=0.6, description="相对密度")
    cell_size: Optional[float] = Field(None, gt=0, description="胞元尺寸 (mm)")
    wall_thickness: Optional[float] = Field(None, gt=0, description="壁厚 (mm)")

    # 工况
    load_type: str
    load_magnitude: Optional[float] = None
    load_direction: Optional[str] = None
    constraint: Optional[str] = None

# 5. ValidationResult — 护栏校验结果
class ValidationIssue(BaseModel):
    """单条校验结果"""
    field: str
    level: str = Field(description="hard | warn")
    message: str
    constraint: str


class ValidationResult(BaseModel):
    """护栏校验结果"""
    passed: bool = True  # 无hard violation时为True
    issues: List[ValidationIssue] = []

    @property
    def hard_violations(self) -> List[ValidationIssue]:
        return [i for i in self.issues if i.level == "hard"]

    @property
    def warnings(self) -> List[ValidationIssue]:
        return [i for i in self.issues if i.level == "warn"]

    def add_issue(self, field: str, level: str, message: str, constraint: str):
        issue = ValidationIssue(
            field=field, level=level,
            message=message, constraint=constraint
        )
        self.issues.append(issue)
        if level == "hard":
            self.passed = False