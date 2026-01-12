# Core Infrastructure (基础设施)

该模块封装了所有外部 API 和底层服务的交互。

## 关键文件

### 1. `llm.py` (Model Gateway)
- **职责**: LLM 统一接口。
- **功能**:
    - 封装 `langchain_google_genai` 或其他 Provider。
    - 提供统一的 `get_llm()` 工厂方法。
    - 管理 Model Configuration (Temperature, Token limits)。

### 2. `storage.py` (Persistence)
- **职责**: 文件与持久化存储。
- **功能**:
    - 本地文件读写 (`LocalFileStorage`)。
    - Artifacts 管理（生成报告、保存中间产物）。
    - (WIP) 向量数据库连接。
