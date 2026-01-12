"""
chapter_planner 角色

负责管理单个章节的研究流程：
1. 规划初始研究策略
2. 评估研究结果
3. 决定是否需要进一步研究（返回 JSONPlan）
"""

from typing import List, Type, Dict, Any, Optional
from deerflow_next.sdk import BaseRole, BaseAction, ActionInput, ActionOutput


# =============================================================================
# Action 定义
# =============================================================================

class PlanChapterAction(BaseAction):
    """
    规划章节研究策略
    
    输入: 章节主题、大纲
    输出: 初始研究查询列表
    """
    name = "plan_chapter"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        
        topic = inputs.get("chapter_topic", inputs.get("query", ""))
        outline = inputs.get("chapter_outline", "")
        max_iterations = inputs.get("max_iterations", 3)
        
        self.log(f"规划章节研究: {topic}")
        
        # 调用 LLM 生成研究计划
        prompt = f"""你是一个研究规划专家。请为以下章节规划研究策略。

章节主题: {topic}
章节大纲: {outline}

请生成 2-4 个具体的研究查询，用于收集该章节所需的信息。
每个查询应该具体、可操作，适合搜索引擎使用。

以 JSON 格式输出:
{{"queries": ["查询1", "查询2", "查询3"]}}
"""
        
        result = await self.call_llm(prompt)
        
        # 解析结果
        queries = []
        try:
            import json
            # 尝试从 LLM 输出中提取 JSON
            content = result.content if hasattr(result, 'content') else str(result)
            # 清理 markdown 代码块
            content = content.replace("```json", "").replace("```", "").strip()
            parsed = json.loads(content)
            queries = parsed.get("queries", [])
        except:
            # 如果解析失败，使用默认查询
            queries = [topic]
        
        self.emit_chunk(f"生成 {len(queries)} 个研究查询")
        
        return self.make_output(
            queries=queries,
            max_iterations=max_iterations,
            iteration=1
        )


class DecideNextAction(BaseAction):
    """
    评估研究结果并决定后续步骤
    
    输入: 当前研究结果、迭代次数
    输出: JSONPlan (包含后续步骤) 或 空 Plan (表示完成)
    """
    name = "decide_next"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        
        current_result = inputs.get("research_result", inputs.get("result", ""))
        iteration = inputs.get("iteration", 1)
        max_iterations = inputs.get("max_iterations", 3)
        topic = inputs.get("chapter_topic", inputs.get("query", ""))
        
        self.log(f"评估研究结果 (轮次 {iteration}/{max_iterations})")
        
        # 调用 LLM 评估研究完整性
        prompt = f"""你是一个研究质量评估专家。请评估以下研究结果是否足够完整。

章节主题: {topic}
当前迭代: {iteration}/{max_iterations}
研究结果:
{current_result[:3000]}  # 限制长度

请评估:
1. 内容是否充分覆盖了主题？
2. 是否有明显的信息缺口？
3. 是否需要进一步研究？

以 JSON 格式输出:
{{
    "is_complete": true/false,
    "rationale": "评估理由",
    "missing_aspects": ["缺失方面1", "缺失方面2"],
    "followup_queries": ["补充查询1", "补充查询2"]  // 仅当 is_complete=false 时
}}
"""
        
        result = await self.call_llm(prompt)
        
        # 解析评估结果
        evaluation = {"is_complete": True, "followup_queries": []}
        try:
            import json
            content = result.content if hasattr(result, 'content') else str(result)
            content = content.replace("```json", "").replace("```", "").strip()
            evaluation = json.loads(content)
        except:
            pass
        
        is_complete = evaluation.get("is_complete", True)
        reached_max = iteration >= max_iterations
        
        if is_complete or reached_max:
            # 研究完成，返回空 Plan
            self.log(f"研究完成: {'达到最大轮次' if reached_max else '内容充分'}")
            return self.make_output(
                decision="complete",
                rationale=evaluation.get("rationale", "研究充分"),
                plan={"steps": []}  # 空 Plan 表示完成
            )
        else:
            # 需要继续研究，返回 JSONPlan 包含:
            # 1. 多个并行 Researcher (针对补充问题)
            # 2. 一个 Gather/Decide 节点 (递归评估)
            
            followup = evaluation.get("followup_queries", [])
            rationale = evaluation.get("rationale", "需要补充信息")
            
            self.log(f"需要进一步研究: {len(followup)} 个补充查询")
            
            new_steps = []
            research_ids = []
            
            # 1. 生成 researcher 步骤 (并行)
            for i, query in enumerate(followup[:3]):
                step_id = f"research-{iteration}-{i+1}"
                research_ids.append(step_id)
                
                new_steps.append({
                    "id": step_id,
                    "role_type": "researcher",
                    "description": f"补充研究 ({iteration+1}): {query}",
                    "dependencies": [],  # 默认依赖父节点
                    "input_mapping": {
                        "query": query,
                        "context": current_result,  # 传入已有成果作为上下文
                        "rationale": rationale
                    },
                    "output_mapping": {
                        # 将结果追加到 supplements，或者覆盖 content? 
                        # 策略: 存入 input_mapping 动态生成的 key，由下一个 decide 聚合
                        "search_answer": "output" 
                    },
                    "is_graph_extension": True
                })
            
            # 2. 生成下一轮 decide_next 步骤 (聚合 + 递归)
            # 注意: 这里简化处理，下一轮 decide 需要聚合所有 research_ids 的结果
            # 但目前 GraphEngine 的 input_mapping 只支持单一来源或 list
            # 我们使用一个中间变量或者让 researcher 写入 context
            
            next_iteration = iteration + 1
            decide_id = f"decide-{next_iteration}"
            
            new_steps.append({
                "id": decide_id,
                "role_type": "chapter_planner",
                "action": "decide_next",
                "description": f"评估章节 (轮次 {next_iteration})",
                "dependencies": research_ids,
                "input_mapping": {
                    "chapter_topic": topic,
                    # 聚合所有并行研究的结果 (这里简化，假设 researcher 写入了 context)
                    # 实际上我们需要一个 aggregator，或者让 decide_next 能读取多个输入
                    # 临时方案: 传入上一轮结果 + "新的一轮研究已完成，请检查上下文"
                    "research_result": f"Previous: {current_result[:500]}... \nNew findings available in context.",
                    "iteration": str(next_iteration),
                    "max_iterations": str(max_iterations)
                },
                "is_graph_extension": True
            })
            
            return self.make_output(
                decision="continue",
                rationale=rationale,
                iteration=next_iteration,
                plan={"steps": new_steps}
            )


# =============================================================================
# Role 定义
# =============================================================================

class ChapterPlanner(BaseRole):
    """
    章节规划者
    
    管理单个章节的迭代研究流程：
    - 规划初始研究策略
    - 评估研究结果质量
    - 决定是否需要进一步研究
    - 通过返回 JSONPlan 动态添加后续任务
    """
    name = "chapter_planner"
    description = "章节规划者 - 管理单个章节的迭代研究流程"
    category = "orchestration"
    icon = "📋"
    
    def define_actions(self) -> List[Type[BaseAction]]:
        return [PlanChapterAction, DecideNextAction]
    
    def define_tools(self) -> List[str]:
        return []  # 不需要工具，主要依赖 LLM 决策
