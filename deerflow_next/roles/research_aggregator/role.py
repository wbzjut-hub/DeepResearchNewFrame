"""
research_aggregator 角色

负责将多个子任务的研究结果汇聚成高质量的单一回复。
"""

from typing import Dict, Any, List, Type
from deerflow_next.sdk import BaseRole, BaseAction, ActionInput, ActionOutput
from deerflow_next.core.infrastructure.llm import LLMProvider


# =============================================================================
# Action 定义
# =============================================================================

class MergeResultAction(BaseAction):
    """
    Action: 聚合子任务结果 (Synthesize & Consistency Check)
    
    Input: sub_reports (List[str]), original_query, rationale
    Output: search_answer
    """
    name = "merge_results"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        """
        聚合子任务结果，执行纺锤体汇聚
        """
        # 获取输入参数
        # 使用 model_dump() 获取所有字段（包括 extra 字段）
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        original_query = getattr(input, "original_query", None) or inputs.get("original_query")
        rationale = getattr(input, "rationale", None) or inputs.get("rationale", "")
        sub_reports_input = getattr(input, "sub_reports", None) or inputs.get("sub_reports")
        
        self.log(f"Input sub_reports type: {type(sub_reports_input)}")
        self.log(f"Input keys: {list(inputs.keys())}")
        
        # 1. Collect Sub-reports
        reports = []
        if isinstance(sub_reports_input, dict):
            reports = list(sub_reports_input.values())
        elif isinstance(sub_reports_input, list):
            reports = sub_reports_input
        else:
            reports = [str(sub_reports_input)] if sub_reports_input else []
            
        self.log(f"Parsed reports count: {len(reports)}")
        
        if not reports:
            self.log("Warning: No sub-reports found.")
            return self.make_output(data={"search_answer": "子任务未返回有效结果。"})
            
        combined_text = "\n---\n".join([str(r)[:2000] for r in reports])
        
        self.log(f"收到 {len(reports)} 份子报告，正在进行纺锤体汇聚 (Merge & Reconstruct)...")
        
        # 2. Re-construction Prompt (Synthesize & Check)
        prompt = f"""
        你是一名高级编辑。以下是针对问题 "{original_query}" 的多份分项调查报告。
        
        之前的调查是因为原报告存在以下缺陷（Rationale）而发起的：
        "{rationale}"
        
        任务：
        1. 将这些子报告整合成一段连贯、逻辑严密的综述。
        2. **自我检查 (Reconstruction Check)**: 整合后的内容是否完美填补了上述 Rationale 指出的空白？
        
        输入材料:
        {combined_text}
        
        请直接输出整合后的最终回答（Markdown格式）。
        如果发现未能完全解决 Rationale，请在末尾添加 "[WARNING: Partial Resolution] 说明原因"。
        """
        
        response = await LLMProvider.achat(prompt, system_prompt="You are a Synthesis Specialist.")
        
        # Check for self-correction flag
        if "[WARNING: Partial Resolution]" in response:
            self.log("⚠️ 聚合结果未通过一致性校验 (Partial Resolution).")
        else:
            self.log("✅ 聚合结果已通过重构一致性校验。")
             
        return self.make_output(data={"search_answer": response})


# =============================================================================
# Role 定义
# =============================================================================

class ResearchAggregator(BaseRole):
    """
    Role: 研究聚合器 (The Decoder)
    
    负责纺锤体流程中的汇聚阶段。
    """
    name = "research_aggregator"
    description = "负责将多个子任务的研究结果汇聚成高质量的单一回复。"
    category = "research"
    tags = ["aggregate", "merge", "synthesize", "spindle"]
    icon = "🎯"
    
    def define_actions(self) -> List[Type[BaseAction]]:
        return [MergeResultAction]
    
    def define_tools(self) -> List[str]:
        return []  # 不使用外部工具，依赖 LLM
