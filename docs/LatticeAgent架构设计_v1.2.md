# LatticeAgent 架构设计文档 v1.2

> 文档版本：v1.2  
> 更新日期：2026年5月18日  
> 基于：v1.1（5月17日）+ Day18 架构设计讨论  
> 变更摘要：B1 意图路由方案落地（Two-Pass 分类 + 强制分发）、A1 记忆架构方案落地（JSON→SQLite + L1/L2/L3 分级 + search_design_history）、任务组精简合并

---

## 一、架构变更记录

### v1.0 → v1.1（5月17日）

| 模块 | v1.0 | v1.1 | 变更原因 |
|------|------|------|---------|
| 流程控制 | 方案B 代码状态机 | 方案C LangGraph 4节点 graph | agent 绕过工具问题严重，需要确定性控制流 |
| 设计入口 | 多个分立 tool | design_pipeline 统一入口 | 避免 LLM 自选工具绕过管线 |
| respond 节点 | 拼字符串返回用户 | 返回结构化 dict | 职责分离：graph 管数据，agent 管表达 |
| checkpointer | 无 | SqliteSaver（SQLite 持久化） | graph 内部状态需要跨轮次保持 |
| 记忆架构 | JSON 注入 prompt | 待重构（当前临时注释） | JSON 暴露参数导致 agent 绕过 pipeline |
| 强制放行 | 关键词触发 | need_decision 流程 | 缺核心参数时告知后果+用户选择 |
| 数据库 | 2种材料 | 10种材料（seed.sql） | 数据库扩充 |
| 旧工具 | calculate_stress/strain/modulus/yield_strength, validate_check, update_session | 已从 tools 列表移除 | 被 design_pipeline 替代 |

### v1.1 → v1.2（5月18日）

| 模块 | v1.1 | v1.2 | 变更原因 |
|------|------|------|---------|
| 意图路由 | 无（ReAct 自由选择） | B1 路由 Graph（Two-Pass 分类 + 强制分发） | agent 绕过 pipeline 是结构性问题，需要确定性路由 |
| 记忆存储 | design_history.json | materials.db 新增 design_history 表 | JSON 不支持索引查询、无并发保护、和数据库架构不统一 |
| 记忆查询 | 无（get_design_summary 全量注入 prompt） | search_design_history 工具（L1/L2/L3 分级返回） | 注入 prompt 导致 JSON 污染，改为 pull 模式按需查询 |
| Summary 注入 | 全量参数注入 prompt | L1 摘要行条件注入（设计类才注入，最多5条） | 暴露参数值导致 agent 绕过 pipeline |
| 上下文管理 | 无 | C3 预留（L1 注入条数 + 对话截断） | 后续零成本加入 |
| P0 任务组 | A1~A4 / B1~B2 / C1~C3 | 精简：A1(含A2A3) / B1 / C1~C3 | A2 校验合并进数据库 schema，A3 命名联动合并进 A1 字段 |

---

## 二、目标架构全景（v1.2）

```
┌─────────────────────────────────────────────────────────────────────┐
│                          用户输入                                    │
└────────────────────────────┬────────────────────────────────────────┘
                             ↓
┌─────────────────────────────────────────────────────────────────────┐
│                     B1 意图路由层（外层 Graph）                       │
│                                                                     │
│   ┌─────────────┐                                                   │
│   │ classify    │ ← user_input + L1 summary（按条件注入）            │
│   │ 分类节点     │    输出: intent + normalized_input                 │
│   └──────┬──────┘                                                   │
│          │                                                          │
│   condition_edge（强制分发）                                          │
│          │                                                          │
│   ┌──────┼───────────┬──────────────┬──────────┐                   │
│   ↓      ↓           ↓              ↓          │                   │
│ ┌──────┐ ┌──────┐ ┌──────┐   ┌──────────┐     │                   │
│ │设计类│ │概念类│ │历史类│   │闲聊/其他 │     │                   │
│ └──┬───┘ └──┬───┘ └──┬───┘   └────┬─────┘     │                   │
│    │        │        │             │            │                   │
│  强制调    强制调   强制调         直接          │                   │
│  pipeline  knowledge design_      LLM回复      │                   │
│    │        │       history                    │                   │
│    ↓        ↓        ↓                         │                   │
│ ┌──────────────────────────────────────────┐   │                   │
│ │  Agent 润色节点（受限工具集）              │   │                   │
│ │                                          │   │                   │
│ │  设计路径可用:                             │   │                   │
│ │    generate_stl / search_materials /     │   │                   │
│ │    get_material / design_summary         │   │                   │
│ │                                          │   │                   │
│ │  概念路径可用:                             │   │                   │
│ │    search_materials / list_materials     │   │                   │
│ │                                          │   │                   │
│ │  历史路径可用:                             │   │                   │
│ │    search_design_history (L2/L3)         │   │                   │
│ └──────────────────────────────────────────┘   │                   │
└─────────────────────────────────────────────────────────────────────┘
                             ↓
┌─────────────────────────────────────────────────────────────────────┐
│              LangGraph 4节点 Pipeline (graph.py，内层)               │
│                                                                     │
│   received → validate → [condition_edge1] → calculate              │
│                  ↓                              ↓                   │
│              respond ←──────────────────────────┘                   │
│                  ↓                                                   │
│                END                                                   │
│                                                                     │
│  Checkpointer: SqliteSaver (./output/graph_checkpoints.db)         │
└─────────────────────────────────────────────────────────────────────┘
                             ↓
┌─────────────────────────────────────────────────────────────────────┐
│                     A1 记忆 + 数据层                                 │
│                                                                     │
│  ┌───────────────────────────┐  ┌──────────────────────────────┐   │
│  │  materials.db             │  │  graph_checkpoints.db        │   │
│  │  ├─ materials 表（10种）   │  │  (LangGraph 流程状态)         │   │
│  │  └─ design_history 表     │  │                              │   │
│  │     (L1/L2/L3 分级字段)   │  │  - session_id 自动生成        │   │
│  │     session_id 续接       │  │  - need_decision 跨轮续接     │   │
│  └───────────────────────────┘  └──────────────────────────────┘   │
│                                                                     │
│  ┌───────────────────────────┐  ┌──────────────────────────────┐   │
│  │  Chroma 向量库             │  │  STL 输出                    │   │
│  │  (知识库 RAG)              │  │  ./output/                   │   │
│  │  search_knowledge 查询     │  │  命名: {design_name}_v{n}   │   │
│  └───────────────────────────┘  └──────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

**两层 Graph 结构：**

```
外层: B1 路由 Graph（classify → 强制分发 → agent 润色）
内层: design_pipeline Graph（received → validate → calculate → respond）
```

---

## 三、核心模块详解

### 3.1 B1 意图路由层

#### 3.1.1 设计目标

将 ReAct agent 的"自由选择权"变为"被调度权"，从根本上解决 agent 绕过 design_pipeline 的问题。

#### 3.1.2 Two-Pass 分类方案

**为什么不直接用 LLM 分类：** 我们之所以要加路由层，就是因为 LLM 有自由选择权会出错。如果分类器也用 LLM 直接输出标签，等于用另一个不确定层去补救第一个不确定层。

**Two-Pass 方案：LLM 做擅长的事（语义改写），规则做可靠的事（意图提取）。**

```
用户输入 → Step 0: 规则快检（硬关键词秒出，省延迟）
         → Step 1: 未命中 → LLM 标准化改写
         → Step 2: 规则从标准化文本提取意图
         → 输出: intent + normalized_input
```

**Step 0: 规则快检**

```python
DESIGN_KEYWORDS = ["Ti6Al4V", "AlSi10Mg", "Gyroid", "BCC", "Diamond",
                    "相对密度", "MPa", "载荷", "压缩", "拉伸", "设计",
                    "计算", "算一个", "必须算", "强制"]
CONCEPT_KEYWORDS = ["什么是", "区别", "对比", "哪个好", "原理", "特点"]
HISTORY_KEYWORDS = ["之前", "上次", "历史", "我做过"]

def quick_classify(user_input):
    if any(kw in user_input for kw in DESIGN_KEYWORDS):
        return "design", user_input  # 命中直接返回，不经过 LLM
    if any(kw in user_input for kw in HISTORY_KEYWORDS):
        return "history", user_input
    if any(kw in user_input for kw in CONCEPT_KEYWORDS):
        return "concept", user_input
    return None  # 未命中，走 Step 1
```

**Step 1: LLM 标准化改写**

```python
NORMALIZE_PROMPT = """
将用户的输入改写为标准化的意图描述，只改写不判断。
格式：[动作][对象][细节]
示例：
  "帮我整一个钛合金的" → "设计 钛合金点阵结构"
  "Gyroid和BCC哪个好" → "查询 Gyroid与BCC的对比知识"
  "上次算的那个呢" → "查询 历史设计记录"
  "必须算" → "强制设计计算（参数缺失）"
"""
```

**Step 2: 规则提取**

```python
def extract_intent(normalized_text):
    if "设计" in normalized_text or "计算" in normalized_text:
        return "design"
    if "查询" in normalized_text and "历史" in normalized_text:
        return "history"
    if "查询" in normalized_text:
        return "concept"
    return "design"  # 保守默认：宁走管线不放 agent 自由发挥
```

**保守默认策略：** 规则没命中 + LLM 拿不准时，默认走 design 路径。因为误走管线只是多一步验证，误放 agent 自由发挥才是真正的风险。

#### 3.1.3 标准化输出的额外价值

normalized_input 不仅用于分类，还直接传给 design_pipeline 作为 user_input，解决 extractor 吃关键词的问题：

```
用户: "帮我整一个钛合金的"
  ↓ Step 1 标准化
  "设计 钛合金点阵结构"
  ↓ 传给 design_pipeline
  extractor 更容易提取到 material="Ti6Al4V" + lattice_type=None
```

**一石二鸟：分类更准 + 参数提取更准。**

#### 3.1.4 路由分发与工具白名单

| 意图 | 主工具（强制调用） | 辅助工具（可选） | Summary 注入 |
|------|-------------------|-----------------|-------------|
| design | design_pipeline | generate_stl, search_materials, get_material, design_summary | ✅ L1 摘要行 |
| concept | search_knowledge | search_materials, list_materials | ❌ 不注入 |
| history | search_design_history | - | ❌ 不注入 |
| chat | 无（直接 LLM 回复） | - | ❌ 不注入 |

#### 3.1.5 面试话术

> "分类器用规则引擎优先、LLM 标准化兜底。原因是路由层的核心价值是确定性——如果分类器本身就不确定，整个路由的意义就打了折扣。LLM 不直接输出分类标签，而是做语义改写，然后用确定性规则从改写结果中提取意图。兜底时默认走设计管线，因为误走管线只是多一步验证，误放 agent 自由发挥才是真正的风险。"

---

### 3.2 A1 记忆架构

#### 3.2.1 设计原则

**记忆只告诉 agent "你做过什么"，不告诉它"应该怎么做"。**

- Pull 模式：agent 不被强制注入历史参数，按需查询
- 分级返回：不同场景需要不同详细度
- 条件注入：只有设计类意图才注入 L1 摘要

#### 3.2.2 存储结构：JSON → SQLite

**变更原因：**
- JSON 不支持索引查询，search_design_history 的过滤排序用 SQL 天然更优
- JSON 无并发保护，写入中断可能丢数据
- 和 materials.db / checkpoints.db 架构不统一
- 数据量增长后 JSON 全量 IO 成为瓶颈

**新增 design_history 表（在 materials.db 中）：**

```sql
CREATE TABLE design_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    design_name TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,

    -- L1 字段（摘要注入用）
    material TEXT NOT NULL,
    lattice_type TEXT NOT NULL,
    relative_density REAL NOT NULL,

    -- L2 字段（参数概要 + 计算结果）
    load_type TEXT,
    load_magnitude REAL,
    load_unit TEXT,
    load_direction TEXT,
    constraint_type TEXT,

    -- L3 字段（完整结果）
    calculate_result TEXT,         -- JSON: {"E_1": 5025.65, "Y_1": 30.77}
    stl_path TEXT,
    cell_size REAL,
    n_cells TEXT,                  -- JSON: [3, 3, 3]
    thickness_param REAL,

    -- 元数据
    session_id TEXT,               -- 续接对话用
    ai_filled_fields TEXT,         -- JSON: ["load_magnitude", "constraint"]
    design_status TEXT DEFAULT 'completed'  -- completed / failed / pending
);

CREATE INDEX idx_dh_material ON design_history(material);
CREATE INDEX idx_dh_lattice ON design_history(lattice_type);
CREATE INDEX idx_dh_timestamp ON design_history(timestamp DESC);
```

**字段说明：**
- L1/L2/L3 分层是逻辑概念，物理上在同一张表，查询时按 level 选择返回字段
- `session_id` 存入摘要，用于跨对话续接设计
- `ai_filled_fields` 记录 need_decision 流程中 AI 补填的字段，可溯源
- `calculate_result` 和 `n_cells` 用 JSON string 存嵌套结构，避免拆多表
- `constraint_type` 避开 SQL 关键字 `constraint`

#### 3.2.3 L1/L2/L3 分级返回定义

```
┌──────────────────────────────────────────────────────────┐
│ L1: 摘要行（注入 prompt，由 B1 路由决定是否注入）          │
│                                                          │
│ 格式: {material}-{lattice_type}-rd{relative_density}     │
│       v{version} ({date})                                │
│                                                          │
│ 示例: "Ti6Al4V-Gyroid-rd0.2 v1 (05-17)"                │
│                                                          │
│ 特点: 只有名称+版本+日期，没有参数值，没有推荐逻辑        │
│ 用途: 让 agent 知道"做过什么"                             │
│ 控制: C3 上下文管理控制注入条数上限（默认5条）            │
└──────────────────────────────────────────────────────────┘
         ↓ agent 需要详情时主动调用查询工具
┌──────────────────────────────────────────────────────────┐
│ L2: 参数概要 + 计算结果（按需查询，不注入 prompt）        │
│                                                          │
│ 返回:                                                    │
│   材料: Ti6Al4V                                          │
│   点阵: Gyroid, 相对密度 0.2                             │
│   载荷: 压缩 500MPa 轴向 两端固定                        │
│   结果: E*=5025.65 MPa, Y*=30.77 MPa                    │
│   AI补填: 载荷大小, 边界约束                              │
│                                                          │
│ 用途: agent 帮用户回顾"上次做了什么设计"                  │
└──────────────────────────────────────────────────────────┘
         ↓ 需要完整数据时
┌──────────────────────────────────────────────────────────┐
│ L3: 完整记录（按需查询，不注入 prompt）                   │
│                                                          │
│ 返回: 全部字段 + STL 路径 + session_id                   │
│                                                          │
│ 用途: 续接对话、参数对比、导出文件                        │
└──────────────────────────────────────────────────────────┘
```

**为什么 L2 带计算结果：** 用户回顾历史时 99% 会问"上次算出来多少"，E*/Y* 就两个数，不带反而要多查一次 L3。

#### 3.2.4 search_design_history 工具（新建）

```python
@tool
def search_design_history(
    query: str = None,
    level: str = "L2",
    material: str = None,
    lattice_type: str = None,
    limit: int = 5
) -> str:
    """查询历史设计记录，按需返回不同详细级别。
    
    只在以下情况调用：
    1. 用户明确问历史记录（"之前做过什么"）
    2. 需要参考历史参数做新设计（用户说"像上次那个"）
    3. B1 路由判定为历史类意图时强制调用
    
    参数：
    :param query: 自然语言查询（模糊匹配 design_name，接收 B1 标准化后的文本）
    :param level: 返回级别 L1(摘要)/L2(概要+结果)/L3(完整)，默认 L2
    :param material: 按材料过滤，如 "Ti6Al4V"
    :param lattice_type: 按点阵类型过滤，如 "Gyroid"
    :param limit: 最多返回几条，默认 5
    """
```

**查询实现：**

```python
def _search(query, level, material, lattice_type, limit):
    conn = sqlite3.connect(DB_PATH)
    sql = "SELECT * FROM design_history WHERE 1=1"
    params = []
    
    if material:
        sql += " AND material = ?"
        params.append(material)
    if lattice_type:
        sql += " AND lattice_type = ?"
        params.append(lattice_type.lower())
    if query:
        sql += " AND design_name LIKE ?"
        params.append(f"%{query}%")
    
    sql += " ORDER BY timestamp DESC LIMIT ?"
    params.append(limit)
    
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    
    return _format_by_level(rows, level)
```

**和 B1 的耦合：** search_design_history 的 query 参数接收 B1 Two-Pass 标准化后的文本，不是用户原话。比如用户说"那个太软的"，B1 标准化为"查询 历史设计记录（强度不足）"，search_design_history 拿到后按关键词匹配。

#### 3.2.5 design_summary 工具（重写）

原版基于 JSON 文件写入，改为写入 SQLite design_history 表。

**主要变更：**
- 存储介质：JSON 文件 → SQLite design_history 表
- 输入参数：从 cell_size/n_cells/thickness_param 扩展为接收 design_pipeline 返回的完整参数 + 计算结果
- 自动生成 stl_path 字段（命名联动，合并原 A3）
- 写入 ai_filled_fields 标记（合并原 A2 的溯源需求）
- 写入 session_id（合并 A4 的续接需求）

#### 3.2.6 Summary 注入机制

```python
def build_summary_injection(intent: str, max_lines: int = 5) -> str:
    """只在设计类意图时注入 L1 摘要"""
    if intent != "design":
        return ""
    
    records = _query_recent(limit=max_lines)
    if not records:
        return ""
    
    lines = [_format_l1(r) for r in records]
    return f"历史设计记录：\n" + "\n".join(f"  {i+1}. {l}" for i, l in enumerate(lines))
```

**注入效果：**

```
# 设计类请求的 prompt 里出现：
历史设计记录：
  1. Ti6Al4V-Gyroid-rd0.2 v1 (05-17)
  2. AlSi10Mg-Diamond-rd0.3 v1 (05-16)

# 概念类/历史类/闲聊：不出现
```

---

### 3.3 LangGraph Pipeline（内层，不变）

**4个节点**：

| 节点 | 职责 | 输入 | 输出 |
|------|------|------|------|
| received | 提取参数 + 关键词检测 + 重复请求计数 | user_input, fields | 更新后的 fields, force_count, force_override |
| validate | 缺失字段检查 + 硬约束校验 | fields | validate_result (missing_fields, hard_constraint_passed, warnings) |
| calculate | 查数据库 + Gibson-Ashby 计算 | fields | calculate_result (E_1, Y_1) 或错误信息 |
| respond | 整理结构化数据返回 | 全部 state | response dict |

**条件边 condition_edge1**：

```python
def condition_edge1(state):
    missing = state["validate_result"].get("missing_fields", [])
    if state["phase"] == Phase.COMPUTING:
        if not missing:          # 参数齐了，直接算
            return "caculated"
        if state["force_override"]:  # 缺参数 + 强制 → 告知
            return "responded"
        return "responded"       # 缺参数 + 非强制 → 追问
    return "responded"
```

**MY_State 定义**：

```python
class MY_State(TypedDict):
    user_input: str
    fields: DesignFields
    phase: Phase              # COLLECTING / COMPUTING
    validate_result: dict
    calculate_result: Optional[Union[dict, str]]
    response: dict            # 结构化返回
    force_count: int
    force_override: bool
    force_action: str
    last_request_action: dict
```

### 3.4 design_pipeline Tool（不变）

```python
@tool
def design_pipeline(user_input: str, session_id: str = None) -> dict:
    """唯一的点阵结构设计计算入口。必须将用户原话完整传入，不要改写、总结或省略，
    包括'必须''强制'等关键词，系统需要原话来判断用户意图。
    当上一次返回的 need_decision 为 True 且用户同意继续时，
    将 AI 建议的缺失参数拼成补全语句传入 user_input，
    session_id 使用上一次的值，以便续接状态。"""
```

**返回结构**：

```python
{
    "phase": "COLLECTING" | "COMPUTING",
    "missing_fields": [...],       # 缺失的必填字段
    "warnings": [...],             # 约束警告
    "calculate_result": {...},     # 计算结果（可能为 None）
    "force_override": bool,        # 是否强制放行
    "need_decision": bool,         # 缺核心参数+强制，需用户决策
}
```

### 3.5 强制放行流程（need_decision，不变）

```
用户说"必须算" → force_override=True
    ↓
validate 发现缺核心参数（relative_density/lattice_type/material）
    ↓
condition_edge1: force_override=True + missing → 进 respond
    ↓
respond: need_decision=True, 告知缺失项+无法计算原因
    ↓
agent 向用户说明，提供 AI 建议值
    ↓
用户同意 → agent 拼建议值作为 user_input + 同 session_id 再调 design_pipeline
    ↓
参数齐了 → condition_edge1: missing=[] → 进 calculate → 正常计算
```

### 3.6 Agent Tools 列表

| 工具 | 用途 | 状态 | 变更 |
|------|------|------|------|
| design_pipeline | 设计计算（唯一入口） | ✅ 活跃 | 无变化 |
| search_knowledge | 知识库语义检索 | ✅ 活跃 | 无变化 |
| search_materials | 材料数据库搜索 | ✅ 活跃 | 无变化 |
| get_material | 获取单个材料详情 | ✅ 活跃 | 无变化 |
| list_materials | 列出所有材料 | ✅ 活跃 | 无变化 |
| generate_lattice_stl | 生成 STL 模型 | ✅ 活跃 | 无变化 |
| design_summary | 记录设计摘要 | ✅ 待重写 | JSON→SQLite，扩展参数 |
| search_design_history | 查询历史设计记录 | 🆕 新增 | L1/L2/L3 分级返回 |

**已移除**：calculate_stress, calculate_strain, calculate_modulus_agent, calculate_yield_strength_agent, validate_check, update_session

---

## 四、已知问题与风险

### 4.1 ReAct Agent 绕过 Pipeline → 已有根本解法

**v1.1 状态**：结构性问题，prompt 打补丁不可持续

**v1.2 解法**：B1 结构化路由——Two-Pass 分类 + 强制分发 + 工具白名单

**残留风险**：classify 节点分类错误时仍可能走错路径。保守默认策略（拿不准走 design）将此风险降到最低。

### 4.2 JSON 历史污染 → 已有根本解法

**v1.1 状态**：临时注释 get_design_summary()，冷启动丢失

**v1.2 解法**：A1 记忆架构重构——SQLite 存储 + L1 摘要条件注入 + search_design_history 按需查询

### 4.3 extractor 吃掉关键词 → 已有根本解法

**v1.1 状态**：docstring 要求"原话完整传入"，agent 仍可能改写

**v1.2 解法**：B1 Two-Pass 标准化输出直接传给 design_pipeline，替代用户原话。标准化文本比口语更容易被 extractor 提取。

### 4.4 checkpointer 状态残留 → 已解决

session_id 改为 uuid 自动生成，每次新对话一个 ID。

---

## 五、P0 任务组（v1.2 精简版）

### A. 记忆架构（A1 统一，原 A2/A3/A4 合并入）

| # | 子任务 | 描述 | 优先级 | 状态 |
|---|--------|------|--------|------|
| A1 | 存储结构 + 查询接口 | JSON→SQLite design_history 表 + search_design_history 新工具 + design_summary 重写 + L1/L2/L3 分级 + session_id 存入 + stl_path 命名联动 | 最高 | 待实现 |

**A1 内含（原单独任务，已合并）：**
- ~~A2 Summary 校验~~ → validate 节点已校验，数据源头守住了，不需要额外 Python 校验
- ~~A3 STL 命名联动~~ → design_summary 写入时自动生成 stl_path 字段
- ~~A4 Session 隔离~~ → uuid 已改，session_id 存入 design_history 表

### B. 结构化路由

| # | 子任务 | 描述 | 优先级 | 状态 |
|---|--------|------|--------|------|
| B1 | 意图路由层 | Two-Pass 分类（规则快检 + LLM 标准化 + 规则提取）+ 强制分发 + 工具白名单 | 最高 | 方案已定，待实现 |
| B2 | force_count 分级 | 第 1 次追问，第 2 次自动填值 | 高 | 搁置（功能已跑通，轮次优化后续做） |

### C. 数据与知识层

| # | 子任务 | 描述 | 优先级 | 状态 |
|---|--------|------|--------|------|
| C1 | RAG 质量提升 | metadata 过滤 + re-ranking + chunk 策略 + pdfplumber | 高 | 待实现 |
| C2 | 数据库和向量库联动 | 材料名/点阵类型名做桥接 | 中 | 待实现 |
| C3 | 上下文管理 | L1 注入条数控制 + 对话历史截断 | 高 | 方案已定，后续零成本加入 |

**C3 说明：** C3 和 A1/B1 耦合很轻。A1 已定了 L1 格式和"设计类才注入"，B1 已定了路由逻辑，C3 后续只需补两个参数：max_lines（注入几条 L1）和 max_rounds（对话保留几轮）。不影响 A1/B1 的任何代码结构。

---

## 六、实现依赖与顺序

```
B1 意图路由层 ← 调度枢纽，决定信息流走向
  ↓
A1 记忆架构   ← B1 路由决定 summary 注不注入、search_design_history 什么时候被调
  ↓
C3 上下文管理 ← 依赖 A1 的 L1 格式 + B1 的意图，只补参数级别改动
  ↓
C1/C2        ← 相对独立的数据层优化
```

**建议实现顺序：B1 → A1 → C3 → C1/C2**

---

## 七、数据库设计

### 7.1 当前表结构

**materials 表**（已填充 10 种材料）：

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER PK | 自增 |
| name | TEXT | 材料名称 |
| category | TEXT | 金属/聚合物/陶瓷 |
| density | REAL | 密度 g/cm³ |
| elastic_modulus | REAL | 弹性模量 MPa |
| yield_strength | REAL | 屈服强度 MPa |
| thermal_conductivity | REAL | 导热系数 W/(m·K) |
| notes | TEXT | 备注 |
| created_at | DATETIME | 创建时间 |

**design_history 表**（待实现）：

见 3.2.2 节。

**lattice_types 表**（未填充，数据在 LATTICE_PARAMS 字典中）：

**process_params 表**（未填充，暂不需要）：

### 7.2 数据库与 Graph 的字段映射

| Graph 字段 | 数据库字段 | 说明 |
|-----------|-----------|------|
| E_s | materials.elastic_modulus | 弹性模量 |
| Y_s | materials.yield_strength | 屈服强度 |

---

## 八、validate_design 护栏（不变）

### 8.1 硬约束（必须满足）

| 约束 | 规则 | 说明 |
|------|------|------|
| 相对密度范围 | `0.05 ≤ relative_density ≤ 0.6` | 低于 0.05 无法自支撑，高于 0.6 不属于轻量化 |
| 最小壁厚 | `wall_thickness ≥ 0.3mm` | SLM 最小可打印壁厚 |
| None 守门 | `relative_density is not None` | 缺失时返回 False |

### 8.2 警告约束（建议满足）

| 约束 | 规则 | 说明 |
|------|------|------|
| 低密度警告 | `relative_density < 0.1` | 自支撑能力弱 |

---

## 九、P1 任务（不变）

| # | 任务 | 描述 |
|---|------|------|
| 1 | 工具错误恢复 | fallback + 重试装饰器 + 状态码 |
| 2 | search_knowledge 单例模式 | 每次重载向量库性能浪费 |
| 3 | 工具参数范围检查 | 输入校验 |
| 4 | 单位统一 | MPa 统一 |
| 5 | logging 模块 | 错误处理日志 |
| 6 | 外行友好通俗解释层 | 降低使用门槛 |
| 7 | 可解释性 | 推荐理由 + 决策依据 |

---

## 十、P2 学术仿真模块（不变）

| # | 任务 | 描述 | 备注 |
|---|------|------|------|
| 1 | 功能梯度点阵设计 | 密度随位置变化 | 工程需求 |
| 2 | FEA 仿真集成 | 与仿真软件对接 | 学术研究空间大 |
| 3 | STL 网格质量检查 | 网格质量报告 | 仿真前置 |
| 4 | Gibson-Ashby 制造缺陷折减系数 | 表面粗糙度 30-60% 折减 | 计算精度 |
| 5 | 知识库补充量化参数层 | C/n 值及参考来源 | RAG 质量 |
| 6 | 知识库补充决策知识层 | 推荐规则 | RAG 质量 |
| 7 | 综述报告撰写 | 资料已收集 | 论文产出 |
| 8 | 系统设计论文框架 | 投稿 SMO/CMAME | 论文产出 |

---

## 十一、P2 评估与扩展（不变）

| # | 任务 | 描述 |
|---|------|------|
| 1 | 评估体系 | benchmark 测试集 + 自动化评估 |
| 2 | MCP 协议支持 | 扩展工具生态 |
| 3 | 多 Agent 协作 | v2 架构升级 |

---

## 十二、关键文件索引

| 文件 | 路径 | 说明 |
|------|------|------|
| graph.py | agent/graph.py | LangGraph 4节点 pipeline（内层） |
| router.py | agent/router.py | 🆕 B1 路由 Graph（外层，待实现） |
| design_pipeline.py | tools/design_pipeline.py | @tool 包装，agent 唯一计算入口 |
| database.py | core/database.py | MaterialDatabase 类 |
| validator.py | core/validator.py | validate_design 函数 |
| seed.sql | core/seed.sql | 材料种子数据（10种）+ 🆕 design_history 建表 |
| extractor.py | core/extractor.py | 结构化字段提取 |
| search.py | tools/search.py | search_knowledge/search_materials |
| stl_generator.py | tools/stl_generator.py | generate_lattice_stl |
| summary.py | tools/summary.py | design_summary（待重写：JSON→SQLite） |
| history.py | tools/history.py | 🆕 search_design_history（待实现） |
| lattice_agent.py | agent/lattice_agent.py | Agent 创建和 prompt |
| main.py | main.py | 启动入口 |

---

## 十三、方案对比记录（面试用）

### 13.1 流程控制方案对比

| 维度 | 方案A 提示词控制 | 方案B 代码状态机 | 方案C LangGraph | 方案D 多Agent |
|------|-----------------|------------------|-----------------|---------------|
| **可靠性** | ⭐ 不稳定 | ⭐⭐⭐⭐ 确定 | ⭐⭐⭐⭐ 确定 | ⭐⭐⭐ 依赖通信 |
| **实现成本** | ⭐ 无代码 | ⭐⭐⭐ 适中 | ⭐⭐⭐ 适中 | ⭐⭐⭐⭐ 复杂 |
| **可调试性** | ⭐⭐ 黑盒 | ⭐⭐⭐⭐ 白盒 | ⭐⭐⭐ 白盒 | ⭐⭐ 黑盒 |
| **可扩展性** | ⭐ 差 | ⭐⭐⭐ 中 | ⭐⭐⭐⭐ 好 | ⭐⭐⭐⭐ 好 |
| **适用场景** | PoC演示 | 线性流程 | 复杂分支/循环 | 多角色协作 |

**v1.0 决策**：方案B  
**v1.1 决策**：方案C（LangGraph）  
**变更原因**：ReAct agent 绕过工具是结构性问题，方案B 无法解决。LangGraph 的确定性控制流能强制 agent 走管线。

### 13.2 意图路由方案对比

| 维度 | 纯规则 | 纯 LLM 分类 | Two-Pass（v1.2 选用） |
|------|--------|-------------|----------------------|
| **确定性** | ⭐⭐⭐⭐ 完全确定 | ⭐ 黑盒 | ⭐⭐⭐⭐ 改写+规则提取 |
| **语义理解** | ⭐ 弱 | ⭐⭐⭐⭐ 强 | ⭐⭐⭐⭐ LLM 改写补位 |
| **延迟** | ⭐⭐⭐⭐ ≈0ms | ⭐⭐ +200-500ms | ⭐⭐⭐ 典型输入0ms，非典型+LLM |
| **可审计** | ⭐⭐⭐⭐ 白盒 | ⭐ 黑盒 | ⭐⭐⭐⭐ 改写结果可追溯 |
| **副作用** | 无 | 无 | 标准化文本可复用给 extractor |

**v1.2 决策**：Two-Pass  
**理由**：LLM 不直接输出分类标签（避免引入新的不确定性），而是做语义改写，用确定性规则从改写结果提取意图。标准化输出同时解决 extractor 吃关键词问题。

### 13.3 记忆架构方案对比

| 维度 | JSON 全量注入（v1.0） | Pull + SQLite + 分级（v1.2） |
|------|----------------------|----------------------------|
| agent 干扰 | ⭐ 严重（暴露参数导致绕过 pipeline） | ⭐⭐⭐⭐ L1 只有名称，不影响决策 |
| 查询灵活性 | ⭐ 全量 IO | ⭐⭐⭐⭐ SQL 索引 + 过滤 + 排序 |
| 冷启动 | ⭐⭐⭐ 有摘要但污染 | ⭐⭐⭐⭐ L1 条件注入，不污染 |
| 数据安全 | ⭐ JSON 无保护 | ⭐⭐⭐⭐ SQLite 事务保护 |

**面试话术**：  
"最初把设计历史 JSON 全量注入 prompt，结果 agent 拿到历史参数后绕过 pipeline 自己判断。根因是记忆不应该告诉 agent '应该怎么做'，只应该告诉它 '做过什么'。所以改成 pull 模式：prompt 里只注入一行摘要（名称+版本+日期），参数细节走查询工具按需拉取，用 SQLite 替代 JSON 做存储支持索引查询。"

### 13.4 Agent 架构演进路径

```
v0: 纯提示词控制（已废弃）
  ↓ 发现 LLM 不听话
v1.0: 代码状态机 + 分立 tool（已废弃）
  ↓ 发现 LLM 绕过工具
v1.1: LangGraph pipeline + design_pipeline 统一入口（当前运行版本）
  ↓ agent 仍可绕过 pipeline（ReAct 固有缺陷）
v1.2: 结构化路由 + 记忆架构重构（设计完成，待实现）
  ↓ 远期
v2.0: 多 Agent 协作（设计 Agent + 验证 Agent + 优化 Agent）
```
