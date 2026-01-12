# Config (配置中心)

管理全局配置和环境变量。

## 关键文件

### 1. `settings.py`
- **职责**: 统一配置入口。
- **功能**:
    - 加载 `.env` 文件。
    - 读取 `conf.yaml` (如有)。
    - 定义 `Settings` Pydantic Model，提供类型安全的配置访问。
    - 核心配置项: `GOOGLE_API_KEY`, `TAVILY_API_KEY`, `ENABLE_STREAMING`.

## 约定
所有代码中严禁直接使用 `os.getenv`，必须通过 `from config import settings` 访问配置。
