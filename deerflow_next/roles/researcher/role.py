"""
researcher 角色

执行深度研究的 4 步流水线: 分析 -> 搜索 -> 总结 -> 审查/裂变
"""

from typing import Dict, Any, List, Type
from deerflow_next.sdk import BaseRole, BaseAction, ActionInput, ActionOutput, ExtendedParams
from deerflow_next.core.infrastructure.llm import LLMProvider
import json


# =============================================================================
# Action 1: 需求分析 (Analyze & Extract)
# =============================================================================

class AnalyzeQueriesAction(BaseAction):
    """
    Step 1: 需求分析
    分两种情况 (Cold/Hot Start) 生成搜索关键词。
    """
    name = "analyze_queries"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        # 使用 model_dump() 获取所有字段（包括 extra 字段）
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        query = getattr(input, "query", None) or inputs.get("query") or inputs.get("message")
        
        if not query:
            return self.make_output(data={"error": "No query provided"}, success=False)
            
        context = inputs.get("context", "")
        rationale = inputs.get("rationale", "")  # From previous critique
        
        has_context = bool(context or rationale)
        
        if has_context:
            # Case 2: Hot Start (Gap Analysis)
            self.log("检测到已有上下文，正在进行差异分析 (Gap Analysis)...")
            prompt = f"""
            你是一名高级研究员。你需要根据已有的研究背景（Context），针对用户的新问题（Query）或拒稿理由（Rationale），
            找出还需要补充哪些具体信息。
            
            用户问题: {query}
            相关上下文/背景: {str(context)[:2000]}...
            拒稿/补充理由: {rationale}
            
            请分析：目前的上下文缺失了什么关键信息？
            请生成 1-3 个具体的搜索关键词，用于填补这些缺失。
            *严禁*生成已经包含在上下文中的内容的搜索词。
            
            只返回关键词列表，每行一个。
            """
        else:
            # Case 1: Cold Start (Initial Search)
            self.log("初始分析：生成广度优先搜索词...")
            prompt = f"""
            请从以下用户输入中提取最适合搜索引擎的关键词。
            为了全面回答问题，可以生成 1-3 个不同维度的搜索词。
            
            用户输入: {query}
            
            只返回关键词列表，每行一个。
            """
            
        response = await LLMProvider.achat(prompt, system_prompt="You are a Search Specialist.")
        queries = [line.strip().replace('-', '').replace('"', '') for line in response.split('\n') if line.strip()]
        
        self.log(f"生成搜索序列: {queries}")
        return self.make_output(data={"search_queries": queries})


# =============================================================================
# Action 2: 执行搜索 (Execute Search)
# =============================================================================

class SearchAction(BaseAction):
    """
    Step 2: 执行搜索
    执行上一轮生成的查询列表。
    """
    name = "search"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        # 使用 model_dump() 获取所有字段（包括 extra 字段）
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        search_queries = getattr(input, "search_queries", None) or inputs.get("search_queries", [])
        
        if not search_queries:
            return self.make_output(data={"warning": "No search queries provided"})
             
        all_results = []
        
        for q in search_queries:
            self.log(f"执行搜索: {q}")
            try:
                # 使用依赖注入获取 Tool
                search_tool = self.get_tool("tvly_search")
                res = await search_tool.run(query=q, max_results=3, include_answer=False)
                if not res.get("error") and res.get("results"):
                    all_results.extend(res["results"])
            except Exception as e:
                self.log(f"搜索 '{q}' 失败: {e}")
                
        # Deduplicate results by url
        unique_results = {r['url']: r for r in all_results}.values()
        unique_results_list = list(unique_results)[:5]  # Max 5 results
        
        self.log(f"搜索完成，共获取 {len(unique_results_list)} 条有效结果。")
        
        return self.make_output(data={"raw_search_results": unique_results_list})


# =============================================================================
# Action 3: 总结归纳 (Summarize)
# =============================================================================

class SummarizeAction(BaseAction):
    """
    Step 3: 总结归纳
    只负责总结，不进行裂变判断。
    """
    name = "summarize"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        # 使用 model_dump() 获取所有字段（包括 extra 字段）
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        raw_search_results = getattr(input, "raw_search_results", None) or inputs.get("raw_search_results", [])
        query = getattr(input, "query", None) or inputs.get("query", "")
        
        if not raw_search_results:
            return self.make_output(data={"current_answer": "未找到相关搜索结果。", "evidence_context": ""})
             
        # Prepare Context
        context_str = ""
        for i, r in enumerate(raw_search_results[:8], 1): 
            context_str += f"[{i}] {r.get('title')}: {r.get('content')[:300]}...\n"

        prompt = f"""
        基于以下搜索结果，回答用户问题。
        
        用户问题: {query}
        
        搜索结果证据:
        {context_str}
        
        请生成一份逻辑清晰、引用详实的回答（使用 Markdown）。
        重点：整合信息，回答问题。不要发表个人观点。
        """
        
        self.log("正在整合信息生成总结...")
        final_answer = ""
        async for chunk in LLMProvider.astream(prompt, system_prompt="You are a Research Assistant."):
            self.emit_chunk(chunk)
            final_answer += chunk
            
        return self.make_output(data={
            "current_answer": final_answer,
            "evidence_context": context_str
        })


# =============================================================================
# Action 4: 审查与裂变 (Review & Split)
# =============================================================================

class ReviewAction(BaseAction):
    """
    Step 4: 审查 (Review Only)
    只负责审查质量，不负责裂变。
    裂变决策已移交给 chapter_planner。
    """
    name = "review"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        current_answer = inputs.get("current_answer", "") or getattr(input, "current_answer", "")
        
        self.log("完成研究，提交审查结果。")
        return self.make_output(data={"search_answer": current_answer})


# =============================================================================
# Role 定义
# =============================================================================

class Researcher(BaseRole):
    """
    角色: 研究员
    
    执行深度研究的 4 步流水线: 分析 -> 搜索 -> 总结 -> 审查
    """
    name = "researcher"
    description = "执行深度研究任务的 4 步流水线: 分析 -> 搜索 -> 总结 -> 审查"
    category = "research"
    tags = ["search", "analyze", "summarize", "review"]
    icon = "🔬"
    
    def define_actions(self) -> List[Type[BaseAction]]:
        return [
            AnalyzeQueriesAction,
            SearchAction,
            SummarizeAction,
            ReviewAction
        ]
    
    def define_tools(self) -> List[str]:
        return ["tvly_search"]


# =============================================================================
# 兼容旧代码: 创建实例
# =============================================================================

researcher_role = Researcher()
router = researcher_role.router if hasattr(researcher_role, 'router') else None
