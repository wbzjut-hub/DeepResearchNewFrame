"""
Tavily 搜索工具 (Tavily Search Tool)

使用 Tavily API 进行网络搜索。
命名约定: 以 `tvly_` 开头，以便区分不同的搜索源。
"""

import os
import httpx
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

from deerflow_next.sdk.tool_sdk import tool


class TvlySearchResult(BaseModel):
    """单条搜索结果"""
    title: str
    url: str
    content: str
    score: float = 0.0


class TvlySearchResponse(BaseModel):
    """搜索响应"""
    query: str
    results: List[TvlySearchResult] = Field(default_factory=list)
    answer: Optional[str] = None  # Tavily 可以返回一个概括性回答


# --- 核心搜索函数 (Core Search Function) ---

async def _tvly_search_impl(
    query: str,
    max_results: int = 5,
    search_depth: str = "basic",
    include_answer: bool = True
) -> Dict[str, Any]:
    """
    使用 Tavily API 进行网络搜索的内部实现。
    """
    api_key = os.getenv("TVLY_API_KEY")
    
    # 优先使用函数参数，如果参数未指定(或为默认值)，则尝试从环境变量读取
    # 这里处理 max_results 的默认值逻辑比较微妙，因为函数签名已有默认值。
    # 简单的做法是：如果调用者传了特定值则用调用者的，否则用环境变量覆盖默认值。
    # 但为了简化，我们在这里设定：环境变量仅改变默认行为。
    
    env_max_results = os.getenv("TVLY_MAX_RESULTS")
    if env_max_results and max_results == 1: # 用户修改了代码中的默认为1，这里做个兼容
         try:
             max_results = int(env_max_results)
         except ValueError:
             pass
    
    if not api_key:
        return {
            "error": "Missing TVLY_API_KEY environment variable",
            "query": query,
            "results": []
        }
    
    # Tavily API Endpoint
    url = "https://api.tavily.com/search"
    
    payload = {
        "api_key": api_key,
        "query": query,
        "max_results": max_results,
        "search_depth": search_depth,
        "include_answer": include_answer
    }
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
        
        # 解析结果
        results = []
        for item in data.get("results", []):
            results.append(TvlySearchResult(
                title=item.get("title", ""),
                url=item.get("url", ""),
                content=item.get("content", ""),
                score=item.get("score", 0.0)
            ))
        
        return {
            "query": query,
            "answer": data.get("answer"),
            "results": [r.model_dump() for r in results],
            "result_count": len(results)
        }
        
    except httpx.HTTPStatusError as e:
        return {
            "error": f"Tavily API Error: {e.response.status_code}",
            "query": query,
            "results": []
        }
    except Exception as e:
        return {
            "error": f"Request Failed: {str(e)}",
            "query": query,
            "results": []
        }


# --- 装饰器封装版本 (For Agent Use) ---

@tool(
    name="tvly_search", 
    description="使用 Tavily API 进行网络搜索，支持深度搜索和快速摘要",
    timeout=30.0,
    max_retries=2
)
async def tvly_search(
    query: str,
    max_results: int = 5,
    search_depth: str = "basic",
    include_answer: bool = True
) -> Dict[str, Any]:
    """
    使用 Tavily API 进行网络搜索。
    
    Args:
        query: 搜索查询
        max_results: 最大返回结果数 (默认 5)
        search_depth: 搜索深度 "basic" 或 "advanced"
        include_answer: 是否返回概括性回答
        
    Returns:
        Dict: 包含 query, answer, results 的搜索结果
    """
    return await _tvly_search_impl(query, max_results, search_depth, include_answer)

# 设置工具元数据 (用于管理台展示)
tvly_search.category = "search"
tvly_search.tags = ["web", "search", "tavily", "research"]
tvly_search.icon = "🔍"


# --- 便捷函数 (用于 Action 调用) ---

async def tvly_quick_search(query: str) -> str:
    """
    快速搜索：返回 Tavily 的概括性回答。
    适合在 Action 中快速获取信息。
    """
    result = await tvly_search(query, max_results=3, include_answer=True)
    if result.get("error"):
        return f"搜索失败: {result['error']}"
    
    answer = result.get("answer")
    if answer:
        return answer
    
    # 如果没有 answer，拼接前几条结果
    snippets = [r["content"][:200] for r in result.get("results", [])[:3]]
    return "\n---\n".join(snippets) if snippets else "无搜索结果"


# --- 独立测试入口 (Standalone Test) ---
# Removed: Moved to tests/manual/tools/test_tvly_search.py
