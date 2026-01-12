# Storm 项目调研文档

## 1. 项目概况

**Project Name**: Stanford Storm (Synthesis of Topic Outlines through Retrieval and Multi-perspective Question Asking)
**Repository**: `stanford-oval/storm`
**核心理念**: 将长文写作过程分解为两个主要阶段：**预写作 (Pre-writing)** 和 **写作 (Writing)**。通过模拟专家与写作者的对话，从不同视角深入挖掘信息，从而生成高质量的大纲和文章。

---

## 2. 核心机制深度解析

### 2.1 预写作阶段 (Pre-writing Stage) - 知识策展

此阶段的目标是“不知道该问什么”时，通过多视角探索来构建知识库。

#### 2.1.1 视角发现 (Perspective Discovery)

**核心思想**: 为了打破单一视角的局限，系统首先寻找与当前主题相关的其他 Wikipedia 页面，从中提取灵感，生成多个具有特定立场或关注点的“角色” (Personas)。

**代码实现**: `knowledge_storm/storm_wiki/modules/persona_generator.py` -> `StormPersonaGenerator`

```mermaid
graph TD
    A[用户输入 Topic] --> B(FindRelatedTopic);
    B -- 查找相关Wiki页面 --> C[Related Topics & Implementation Examples];
    C --> D(GenPersona);
    D -- 基于相关主题生成 --> E[Personas List];
    E --> F{Filtered Personas};
    F --> G[Persona 1: Basic Fact Writer];
    F --> H[Persona N: Specific Perspective];

    style B fill:#f9f,stroke:#333,stroke-width:2px
    style D fill:#f9f,stroke:#333,stroke-width:2px
```

**关键 DSPy Signature**:
*   `FindRelatedTopic`: 寻找相关主题。
*   `GenPersona`: 基于相关主题，生成一组 Wikipedia 编辑者角色（例如“历史学家”、“技术专家”）。

#### 2.1.2 模拟对话 (Simulated Conversation)

**核心思想**: 针对每个 Persona，启动一轮多回合对话。对话双方是 **WikiWriter** (由该 Persona 驱动的提问者) 和 **TopicExpert** (基于搜索引擎的回答者)。

**代码实现**: `knowledge_storm/storm_wiki/modules/knowledge_curation.py` -> `ConvSimulator`

```mermaid
sequenceDiagram
    participant P as WikiWriter (Persona)
    participant E as TopicExpert (RAG)
    participant R as Retriever (Search Engine)

    Note over P, E: Round 1
    P->>E: 提出问题 (基于 Persona & 当前对话历史)
    Note right of P: AskQuestionWithPersona
    
    E->>E: Generate Queries (QuestionToQuery)
    E->>R: 执行搜索 (Search)
    R-->>E: 返回 Snippets
    E->>E: 综合生成回答 (AnswerQuestion)
    E-->>P: 返回 Answer + Citations

    Note over P, E: Round ... (Loop max_turn)
    
    P->>E: 提出追问 (Follow-up)
    E->>R: 搜索新信息
    E-->>P: 回答
```

**流程详解**:
1.  **WikiWriter**: 使用 `AskQuestionWithPersona` 模块，根据当前的角色设定和已有的对话上下文，提出下一个有深度的问题。如果觉得信息足够，会输出 "Thank you..." 结束对话。
2.  **TopicExpert**:
    *   **拆解问题**: 使用 `QuestionToQuery` 将自然语言问题拆解为搜索引擎可理解的 Query 列表。
    *   **检索**: 调用 `Retriever` (如 Bing/You.com) 获取 Top-K 网页片段。
    *   **生成回答**: 使用 `AnswerQuestion` 结合检索到的信息生成带引用的回答。
3.  **信息沉淀**: 所有对话轮次（Q&A对）及原始检索结果都被存入 `InformationTable`。

### 2.2 写作阶段 (Writing Stage) - 从大纲到文章

#### 2.2.1 大纲生成 (Outline Generation)

**核心思想**: 采用“先草稿，后修正”的双阶段生成策略，确保大纲既有逻辑性（依靠 LLM 内在知识），又有信息增量（依靠搜索到的知识）。

**代码实现**: `knowledge_storm/storm_wiki/modules/outline_generation.py` -> `StormOutlineGenerationModule`

```mermaid
graph TD
    A[Topic] --> B(Draft Outline Generation);
    B -- 仅利用 LLM 内部知识 --> C[Draft Outline];
    
    D[InformationTable] -- 所有的 Conversation Logs --> E(Refine Outline);
    C --> E;
    E -- 结合外部知识优化结构 --> F[Final Outline];

    style B fill:#bbf,stroke:#333,stroke-width:2px
    style E fill:#bbf,stroke:#333,stroke-width:2px
```

*   **Step 1 (Naive)**: 直接让 LLM 写一个大纲 (`WritePageOutline`)。这通常比较通用，但缺乏针对性。
*   **Step 2 (Refined)**: 将搜集到的所有对话历史 (`conv`) 输入给 LLM，要求它基于新知识改进草稿大纲 (`WritePageOutlineFromConv`)。

#### 2.2.2 文章生成与分节检索 (Article Generation)

**核心思想**: 对大纲中的每个章节独立进行 RAG 生成。

**代码实现**: `knowledge_storm/storm_wiki/modules/article_generation.py`

1.  **Section Query**: 对每个章节标题，生成具体的搜索 Query。
2.  **Fine-grained Retrieval**: 再次去 `InformationTable` (或者重新搜索，取决于实现配置) 中检索与该章节最相关的信息。
3.  **Section Writing**: 生成该章节的内容，并严格要求标注引用来源 (`WriteSection`)。

---

## 3. 技术架构总结

*   **框架**: 基于 **DSPy** 构建。所有的 LLM 调用都被封装为 `dspy.Signature` (定义输入输出格式) 和 `dspy.Module` (定义处理逻辑)，这使得 Prompt 工程非常模块化且易于维护。
*   **数据流**:
    *   `Topic` -> `Personas` -> `Conversations` -> `InformationTable` (知识库)
    *   `Topic` + `InformationTable` -> `Outline`
    *   `Outline` + `InformationTable` -> `Article`

## 4. 优缺点分析

### 优点
1.  **深度广度兼顾**: 通过 Persona 机制强制模型从不同角度思考，比单纯的 AutoGPT 或 ReAct 循环更能挖掘信息的广度。
2.  **结构清晰**: 先大纲后内容的模式符合人类写作习惯，生成的长文逻辑性强。
3.  **可解释性**: 所有的生成内容都基于对话历史和检索片段，引用来源清晰。

### 缺点
1.  **Token 消耗大**: 每个 Persona 都要进行多轮对话，且大纲生成阶段需要这就整个对话历史，Context Window 开销巨大。
2.  **速度较慢**: 串行的对话和检索过程导致生成一篇完整文章需要较长时间。
