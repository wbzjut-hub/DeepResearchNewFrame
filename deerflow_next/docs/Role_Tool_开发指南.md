# Role & Tool 开发指南

本文档说明如何在 DeerFlow 框架中添加自定义 Role 和 Tool。

---

## 快速开始

### 通过管理台创建 (推荐)

1. 访问 `/admin` 管理控制台
2. 点击左下角 **"Create New"** 按钮
3. 填写名称和描述
4. 系统自动生成骨架代码
5. 编辑生成的文件，实现具体逻辑

---

## 添加新 Role

### 目录结构

```
deerflow_next/roles/
└── my_role/
    └── role.py     ← 角色实现文件
```

### 完整示例：天气查询角色

```python
# deerflow_next/roles/weather_assistant/role.py
"""
天气助手角色

根据用户输入的城市查询天气信息。
"""

from typing import List, Type
from deerflow_next.sdk import BaseRole, BaseAction, ActionInput, ActionOutput


# =============================================================================
# Action 1: 解析城市名
# =============================================================================

class ParseCityAction(BaseAction):
    """解析用户输入中的城市名称"""
    name = "parse_city"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        message = inputs.get("message", "")
        
        # 简单示例：提取城市名（实际可用 LLM）
        cities = ["北京", "上海", "广州", "深圳"]
        city = next((c for c in cities if c in message), "北京")
        
        self.log(f"解析到城市: {city}")
        return self.make_output(data={"city": city})


# =============================================================================
# Action 2: 查询天气
# =============================================================================

class FetchWeatherAction(BaseAction):
    """调用天气 API 获取数据"""
    name = "fetch_weather"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        city = inputs.get("city", "北京")
        
        # 使用依赖注入获取工具（如果需要调用外部 API）
        # weather_tool = self.get_tool("weather_api")
        # result = await weather_tool.run(city=city)
        
        # 示例：模拟返回
        weather_data = {
            "city": city,
            "temperature": "25°C",
            "condition": "晴",
            "humidity": "60%"
        }
        
        self.log(f"获取到天气数据: {weather_data}")
        return self.make_output(data={"weather": weather_data})


# =============================================================================
# Action 3: 生成回复
# =============================================================================

class GenerateResponseAction(BaseAction):
    """生成用户友好的天气回复"""
    name = "generate_response"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        weather = inputs.get("weather", {})
        
        response = f"""
{weather.get("city")} 天气预报:
- 温度: {weather.get("temperature")}
- 天气: {weather.get("condition")}
- 湿度: {weather.get("humidity")}
        """.strip()
        
        # 发送流式输出给前端
        self.emit_chunk(response)
        
        return self.make_output(data={"final_answer": response})


# =============================================================================
# Role 定义
# =============================================================================

class WeatherAssistant(BaseRole):
    """
    天气助手角色
    
    执行 3 步流水线: 解析城市 -> 查询天气 -> 生成回复
    """
    name = "weather_assistant"
    description = "根据城市查询天气信息"
    category = "assistant"
    tags = ["weather", "query", "utility"]
    
    def define_actions(self) -> List[Type[BaseAction]]:
        """定义 Action 执行顺序"""
        return [
            ParseCityAction,
            FetchWeatherAction,
            GenerateResponseAction,
        ]
    
    def define_tools(self) -> List[str]:
        """声明依赖的工具（可选）"""
        return []  # 如需调用工具: ["weather_api"]
```

### Role 关键点

| 项目 | 说明 |
|------|------|
| `name` | 角色唯一标识，小写下划线 |
| `description` | 角色功能描述 |
| `category` | 分类 (research, planning, assistant 等) |
| `tags` | 标签数组，用于搜索筛选 |
| `define_actions()` | 返回 Action 类列表，按执行顺序 |
| `define_tools()` | 返回依赖的工具名称列表 |

### Action 关键点

| 方法 | 说明 |
|------|------|
| `execute(input)` | 核心逻辑，必须实现 |
| `self.log(msg)` | 输出日志 |
| `self.emit_chunk(text)` | 流式输出给前端 |
| `self.get_tool(name)` | 获取工具实例 |
| `self.make_output(data)` | 创建输出对象 |

---

## 添加新 Tool

### 目录结构

```
deerflow_next/tools/
└── my_tool/
    └── tool.py     ← 工具实现文件
```

### 完整示例：翻译工具

```python
# deerflow_next/tools/translator/tool.py
"""
翻译工具

使用第三方 API 进行文本翻译。
"""

from typing import Dict, Any
from deerflow_next.sdk import tool
import httpx


@tool(
    name="translator",
    description="将文本翻译为指定语言",
    timeout=30.0,
    max_retries=2
)
async def translator(
    text: str,
    target_lang: str = "en",
    source_lang: str = "auto"
) -> Dict[str, Any]:
    """
    翻译文本
    
    Args:
        text: 要翻译的文本
        target_lang: 目标语言代码 (en, zh, ja, ko 等)
        source_lang: 源语言代码，默认自动检测
        
    Returns:
        Dict: {"translated_text": "...", "detected_lang": "..."}
    """
    # 示例：调用翻译 API
    # async with httpx.AsyncClient() as client:
    #     response = await client.post(
    #         "https://api.example.com/translate",
    #         json={"text": text, "target": target_lang}
    #     )
    #     return response.json()
    
    # 模拟返回
    return {
        "translated_text": f"[Translated to {target_lang}] {text}",
        "detected_lang": source_lang,
        "success": True
    }


# 设置工具元数据
translator.category = "utility"
translator.tags = ["translate", "language", "text"]
```

### Tool 关键点

| 装饰器参数 | 说明 |
|-----------|------|
| `name` | 工具唯一标识 |
| `description` | 功能描述，会展示给 Agent |
| `timeout` | 执行超时时间（秒） |
| `max_retries` | 失败重试次数 |

### 注册工具

工具创建后需要在 `tools/__init__.py` 中注册：

```python
# deerflow_next/tools/__init__.py
from .translator.tool import translator

REGISTERED_TOOLS = {
    "translator": translator,
    # ... 其他工具
}
```

---

## 在 Action 中调用 Tool

```python
class MyAction(BaseAction):
    async def execute(self, input: ActionInput) -> ActionOutput:
        # 获取工具实例（依赖注入）
        translator = self.get_tool("translator")
        
        # 调用工具
        result = await translator.run(
            text="你好世界",
            target_lang="en"
        )
        
        return self.make_output(data=result)
```

---

## 验证新角色

创建角色后，重启服务器：

```bash
./start_dev.sh
```

访问 `/admin` 管理台，确认新角色已显示在列表中。
