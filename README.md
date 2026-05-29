# LatticeAgent

LatticeAgent 是一个面向点阵结构概念设计场景的 LLM 工程助手。项目支持通过自然语言完成设计需求理解、知识库检索、结构化参数提取、力学性能估算、STL 模型生成和设计历史记录。

## 核心功能

- **意图路由**：区分设计计算、概念问答、历史查询和普通对话。
- **结构化参数提取**：使用 Pydantic 定义材料、点阵类型、相对密度、载荷、约束等字段，并支持多轮增量合并。
- **确定性设计管线**：通过 LangGraph 编排 `received -> validate -> calculate -> respond` 流程，降低 LLM 跳过工具或编造计算结果的风险。
- **RAG 知识库问答**：基于点阵结构 Markdown 知识库构建 Chroma 向量库，并结合 BM25、RRF 融合和来源引用控制幻觉。
- **力学性能估算**：基于 Gibson-Ashby 模型计算点阵等效弹性模量和屈服强度。
- **STL 生成**：支持 Gyroid、Diamond、Primitive、IWP 等 TPMS 点阵结构的 STL 文件生成。
- **设计历史记录**：使用 SQLite 保存设计摘要、计算结果、模型路径和 AI 补全字段，支持历史查询和方案复用。

## 技术栈

- Python
- LangChain / LangGraph
- ChromaDB / BM25 / RRF
- Pydantic
- SQLite
- HuggingFace Embeddings
- DeepSeek API
- NumPy / scikit-image / numpy-stl

## 项目结构

```text
MAIN/
  agent/        # 意图分类、上下文管理、路由图、设计图、Agent 创建
  config/       # 配置项
  core/         # schema、数据库、校验、计算、会话状态
  data/         # 点阵结构知识库和材料种子数据
  docs/         # 架构演进、典型对话、RAG 评测集等文档
  rag/          # embedding、向量库构建、BM25/RRF 检索
  tools/        # design_pipeline、search、summary、STL 生成工具
  main.py       # 命令行入口
```

## 架构演进

项目围绕 Agent 可控性进行了多版演进：

1. **v1.0：代码状态机 + 分立工具**  
   早期使用 ReAct 风格工具调用，验证了材料查询、参数计算、STL 生成和设计摘要链路，但发现 LLM 可能跳过计算工具或自行生成结果。

2. **v1.1：LangGraph 管线 + `design_pipeline` 统一入口**  
   将点阵设计计算收敛为统一入口，并用 LangGraph 管理参数提取、校验、计算和响应。

3. **v1.2：外层意图路由 + 分级记忆设计**  
   进一步设计外层路由 Graph 和工具白名单，将 Agent 从“自由选择工具”改为“按意图被调度执行”；同时设计 SQLite + L1/L2/L3 分级历史查询，避免历史参数污染 prompt。

更完整的架构复盘见 [docs/架构演进摘要.md](docs/架构演进摘要.md)。

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env`，并填入自己的 API Key：

```text
OPENAI_API_KEY=your_api_key_here
```

当前项目使用 `langchain-openai` 连接 DeepSeek 的 OpenAI-compatible 接口。

如果需要离线加载本地 embedding 模型，可额外设置：

```text
HF_HUB_OFFLINE=1
HF_EMBEDDING_MODEL_PATH=path/to/local/bge-large-zh-v1.5
```

### 3. 初始化材料数据库

```bash
python data/seed.py
```

### 4. 构建或加载知识库向量库

如需重新构建 Chroma 向量库，可运行：

```bash
python -m rag.vectorstore
```

当前仓库默认不提交本地 Chroma 缓存，运行时会在 `rag/chroma_db/` 下生成。

### 5. 启动

```bash
python main.py
```

输入 `q` 退出。

## 典型对话

示例对话见 [docs/典型对话Demo.md](docs/典型对话Demo.md)。

## 当前优化方向

主体闭环已经跑通，后续主要优化方向包括：

- 扩充点阵结构知识库，提高回答厚度。
- 改造父子块检索，补充 Header 2 summary chunk。
- 引入 Query Rewrite / Multi-query。
- 使用 RAG 检索评测集对比向量检索、BM25、RRF 和 Reranker 的 Recall@K。

评测集草案见 [docs/RAG检索评测集.md](docs/RAG检索评测集.md)。

## 注意

仓库不包含 `.env`、虚拟环境、本地数据库、Chroma 缓存和生成的 STL 文件。运行前需要自行配置 API Key，并按需生成本地数据。
