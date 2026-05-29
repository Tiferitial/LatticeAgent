# LatticeAgent 架构设计文档 v1.1

> 文档版本：v1.1  
> 更新日期：2026年5月17日  
> 基于：v1.0（5月10日）+ Day15-17 开发进展  
> 变更摘要：流程控制升级为 LangGraph、新增 design_pipeline 强制管线、记忆架构重设计、任务优先级重组

---

## 一、架构变更记录（v1.0 → v1.1）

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

---

## 二、当前架构全景

```
┌─────────────────────────────────────────────────────────────┐
│                        用户输入                              │
└─────────────────────┬───────────────────────────────────────┘
                      ↓
┌─────────────────────────────────────────────────────────────┐
│                   LangChain ReAct Agent                     │
│                                                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │design_pipeline│  │search_knowledge│ │search_materials│   │
│  │  (唯一计算入口) │  │  (概念查询)    │ │  (材料查询)    │   │
│  └──────┬───────┘  └──────────────┘  └──────────────┘      │
│         │                              ┌──────────────┐      │
│         │                              │list_materials │     │
│         │                              │get_material   │     │
│         │                              └──────────────┘      │
│         │                              ┌──────────────┐      │
│         │                              │generate_stl   │     │
│         │                              │design_summary │     │
│         │                              └──────────────┘      │
└─────────┼───────────────────────────────────────────────────┘
          ↓
┌─────────────────────────────────────────────────────────────┐
│              LangGraph 4节点 Pipeline (graph.py)             │
│                                                             │
│   received → validate → [condition_edge1] → calculate       │
│                  ↓                              ↓            │
│              respond ←──────────────────────────┘            │
│                  ↓                                           │
│                END                                          │
│                                                             │
│  Checkpointer: SqliteSaver (./output/graph_checkpoints.db)  │
└─────────────────────────────────────────────────────────────┘
          ↓
┌─────────────────────────────────────────────────────────────┐
│                     数据层                                   │
│                                                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ materials.db │  │ Chroma 向量库 │  │design_history│      │
│  │  (10种材料)   │  │  (知识库RAG)  │  │  .json       │     │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
```

---

## 三、核心模块详解

### 3.1 LangGraph Pipeline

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

### 3.2 design_pipeline Tool

**定位**：agent 的唯一设计计算入口，所有涉及点阵结构参数/计算的请求必须走此工具。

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

### 3.3 强制放行流程（need_decision）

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

**核心原则**：force_override 只拦缺参数的情况。参数齐了（missing_fields=[]），不管 force_override 是什么，直接进计算。

### 3.4 Agent Tools 列表（7个）

| 工具 | 用途 | 状态 |
|------|------|------|
| design_pipeline | 设计计算（唯一入口） | ✅ 活跃 |
| search_knowledge | 知识库语义检索 | ✅ 活跃 |
| search_materials | 材料数据库搜索 | ✅ 活跃 |
| get_material | 获取单个材料详情 | ✅ 活跃 |
| list_materials | 列出所有材料 | ✅ 活跃 |
| generate_lattice_stl | 生成 STL 模型 | ✅ 活跃 |
| design_summary | 记录设计摘要 | ✅ 活跃（注入已临时关闭） |

**已移除**：calculate_stress, calculate_strain, calculate_modulus_agent, calculate_yield_strength_agent, validate_check, update_session

---

## 四、已知问题与风险

### 4.1 ReAct Agent 绕过 Pipeline（结构性问题）

**现象**：LLM 有时自己回答设计问题，不调 design_pipeline，尤其当它从 search_knowledge 或 JSON 历史中获取了足够信息时。

**根因**：ReAct agent 让 LLM 自主决定调不调工具，LLM 永远有绕过的可能。

**当前缓解**：
- design_pipeline docstring 强调"唯一入口"
- prompt 规则约束
- JSON 历史注入已临时关闭

**根本解法**：结构化路由——在 agent 前加一层意图分类，设计类请求强制走 pipeline，不经过 LLM 选择。属于 P0 任务组 B。

### 4.2 JSON 历史污染

**现象**：get_design_summary() 把具体参数值注入 prompt，agent 拿历史参数绕过 pipeline 或自作主张判断。

**临时方案**：已注释掉 get_design_summary() 注入。

**根本解法**：记忆架构重构，只注入摘要行不暴露参数。属于 P0 任务组 A。

### 4.3 checkpointer 状态残留

**现象**：session_id 硬编码时，不同对话共享状态。

**已解决**：session_id 改为 uuid 自动生成，每次新对话一个 ID。

### 4.4 extractor 吃掉关键词

**现象**：用户说"必须算"，extractor 处理后变成干净参数文本，"必须"被过滤。

**当前缓解**：docstring 要求"原话完整传入"。

**遗留风险**：agent 仍可能改写用户输入。

---

## 五、记忆架构（待重构）

### 5.1 v1.0 设计（三层体系）

```
运行时缓存（LangChain Memory）→ SQLite（长期记忆）→ 冷启动恢复（JSON注入prompt）
```

### 5.2 v1.0 实现现状

| 层 | 实现 | 问题 |
|----|------|------|
| 运行时缓存 | LangChain agent 自带 | ✅ 正常 |
| graph 内状态 | SqliteSaver checkpointer | ✅ 正常，自动生成 session_id |
| 设计历史 | design_history.json | ❌ 注入时暴露参数，污染 agent |
| 冷启动恢复 | get_design_summary() | ❌ 已临时注释 |

### 5.3 v1.1 重构方向

**核心原则：记忆只告诉 agent"你做过什么"，不告诉它"应该怎么做"**

| 记忆类型 | 存储位置 | 注入内容 | 不注入内容 |
|----------|---------|---------|-----------|
| 设计历史摘要 | design_history.json | "Ti6Al4V-Gyroid v1" | 具体参数值、推荐逻辑 |
| graph 流程状态 | graph_checkpoints.db | 不注入（graph 内部用） | - |
| 对话上下文 | agent conversation | 自然保留 | - |
| 知识判断 | 不存储 | - | 什么类型支持、推荐什么参数 |

**Summary 校验机制**（待实现）：
- 代码校验关键字段是否在 summary 中保留
- 校验用代码不用 LLM，避免循环依赖
- summary 只做命名和叙事摘要，不作为检索入口

**STL 与 summary 命名联动**（待实现）：
- STL 文件名从 design_summary 的 design_name + version 自动生成
- 不再独立命名

---

## 六、数据库设计

### 6.1 当前表结构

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

**lattice_types 表**（未填充，数据在 LATTICE_PARAMS 字典中）：

**process_params 表**（未填充，暂不需要）：

**sessions / design_forms 表**（v1.0 设计，未实现）：

### 6.2 数据库与 Graph 的字段映射

| Graph 字段 | 数据库字段 | 说明 |
|-----------|-----------|------|
| E_s | elastic_modulus | 弹性模量 |
| Y_s | yield_strength | 屈服强度 |

---

## 七、validate_design 护栏

### 7.1 硬约束（必须满足）

| 约束 | 规则 | 说明 |
|------|------|------|
| 相对密度范围 | `0.05 ≤ relative_density ≤ 0.6` | 低于 0.05 无法自支撑，高于 0.6 不属于轻量化 |
| 最小壁厚 | `wall_thickness ≥ 0.3mm` | SLM 最小可打印壁厚 |
| None 守门 | `relative_density is not None` | 缺失时返回 False |

### 7.2 警告约束（建议满足）

| 约束 | 规则 | 说明 |
|------|------|------|
| 低密度警告 | `relative_density < 0.1` | 自支撑能力弱 |

---

## 八、P0 任务组

### A. 记忆架构重构

| # | 子任务 | 描述 | 优先级 |
|---|--------|------|--------|
| A1 | JSON 注入策略重设计 | 只注入摘要行，不暴露参数值和领域判断 | 最高 |
| A2 | Summary 校验机制 | 代码校验关键字段，防 LLM 编造 | 高 |
| A3 | STL 与 summary 命名联动 | 文件名从 design_name + version 自动生成 | 中 |
| A4 | Session 隔离完善 | session_id 的管理和传递机制 | 高 |

### B. 结构化路由

| # | 子任务 | 描述 | 优先级 |
|---|--------|------|--------|
| B1 | 意图路由层 | 设计类请求强制走 pipeline，概念类走 search_knowledge | 最高 |
| B2 | force_count 分级 | 第 1 次追问，第 2 次自动填值 | 高 |

### C. 数据与知识层

| # | 子任务 | 描述 | 优先级 |
|---|--------|------|--------|
| C1 | RAG 质量提升 | metadata 过滤 + re-ranking + chunk 策略 + pdfplumber | 高 |
| C2 | 数据库和向量库联动 | 材料名/点阵类型名做桥接 | 中 |
| C3 | 上下文管理 | 对话历史截断 + 关键信息压缩 | 高 |

---

## 九、P1 任务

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

## 十、P2 学术仿真模块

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

## 十一、P2 评估与扩展

| # | 任务 | 描述 |
|---|------|------|
| 1 | 评估体系 | benchmark 测试集 + 自动化评估 |
| 2 | MCP 协议支持 | 扩展工具生态 |
| 3 | 多 Agent 协作 | v2 架构升级 |

---

## 十二、关键文件索引

| 文件 | 路径 | 说明 |
|------|------|------|
| graph.py | agent/graph.py | LangGraph 4节点 pipeline |
| design_pipeline.py | tools/design_pipeline.py | @tool 包装，agent 唯一计算入口 |
| database.py | core/database.py | MaterialDatabase 类 |
| validator.py | core/validator.py | validate_design 函数 |
| seed.sql | core/seed.sql | 材料种子数据（10种） |
| extractor | core/extractor.py | 结构化字段提取 |
| search.py | tools/search.py | search_knowledge/search_materials |
| stl_generator.py | tools/stl_generator.py | generate_lattice_stl |
| summary.py | tools/summary.py | design_summary |
| lattice_agent.py | agent/lattice_agent.py | Agent 创建和 prompt |
| main.py | main.py | 启动入口 |

---

## 十三、方案对比记录（面试用）

### 13.1 流程控制方案对比（v1.1 更新）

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

**面试话术**：  
"最初用代码状态机做门控，但发现 LLM 会绕过工具自己回答。这是 ReAct 架构的固有缺陷——LLM 有选择权就有绕过的可能。所以用 LangGraph 把执行流程确定化，agent 只能通过 design_pipeline 触发计算，不能自己编结果。"

### 13.2 Agent 架构演进路径

```
v0: 纯提示词控制（已废弃）
  ↓ 发现 LLM 不听话
v1.0: 代码状态机 + 分立 tool（已废弃）
  ↓ 发现 LLM 绕过工具
v1.1: LangGraph pipeline + design_pipeline 统一入口（当前）
  ↓ 计划
v1.2: 结构化路由（意图分类 → 强制分发）
  ↓ 远期
v2.0: 多 Agent 协作（设计 Agent + 验证 Agent + 优化 Agent）
```

### 13.3 design_pipeline 定位对比

| | 分立 tool（v1.0） | design_pipeline（v1.1） |
|--|-------------------|------------------------|
| LLM 选择权 | 自由选择调哪个 | 必须调 pipeline |
| 流程控制 | 提示词引导 | graph 条件边强制 |
| 参数验证 | 各 tool 各自验证 | validate 节点统一验证 |
| 状态管理 | 无 | checkpointer 持久化 |
| 可靠性 | 低（LLM 可能跳步） | 高（流程确定） |
