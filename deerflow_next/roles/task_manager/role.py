"""
task_manager 角色

负责将大纲拆解为具体的执行计划。
"""

from typing import Dict, Any, List, Type
from deerflow_next.sdk import BaseRole, BaseAction, ActionInput, ActionOutput


# =============================================================================
# Action 定义
# =============================================================================

class DecomposeAction(BaseAction):
    """
    Action: 将大纲拆解为执行计划 (Step -> SubTaskPlan)
    
    每个章节生成:
    1. chapter_planner (plan_chapter) - 规划研究策略
    2. researcher - 执行研究
    3. chapter_planner (decide_next) - 评估并决定后续
    """
    name = "decompose_outline"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        """
        Input: outline context object
        Output: standard Plan object (dict)
        """
        # 使用 model_dump() 获取所有字段（包括 extra 字段）
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        outline = getattr(input, "outline", None) or inputs.get("outline", {})
        
        self.log("接收到大纲，开始拆解任务...")
        
        chapters = outline.get("chapters", []) if isinstance(outline, dict) else []
        if not chapters:
            self.log("警告: 大纲为空！")
            return self.make_output(data={"output": None})
            
        parent_id = "3"  # Dispatch Node ID defined in Blueprint
        sub_steps = []
        
        # Prepare literal values for sub-tasks
        outline_title = outline.get("title", "Research Topic")
        max_iterations = "3"  # 最大迭代次数 (必须为字符串)
        
        for idx, chapter in enumerate(chapters):
            chapter_base_id = f"{parent_id}-{idx+1}"
            
            # Context-aware Query
            chapter_title = chapter.get('title', f"Chapter {idx+1}")
            full_query = f"{outline_title} - {chapter_title}"
            requirements = chapter.get('requirements', '')
            chapter_outline = chapter.get('outline', chapter.get('description', ''))
            
            # Step 1: chapter_planner (plan_chapter)
            plan_step = {
                "id": f"{chapter_base_id}-plan",
                "role_type": "chapter_planner",
                "action": "plan_chapter",
                "description": f"规划章节: {chapter_title}",
                "dependencies": [parent_id],
                "input_mapping": {
                    "chapter_topic": full_query,
                    "chapter_outline": chapter_outline,
                    "max_iterations": max_iterations
                },
                "is_graph_extension": True
            }
            sub_steps.append(plan_step)
            
            # Step 2: researcher (initial research)
            research_step = {
                "id": f"{chapter_base_id}-research",
                "role_type": "researcher",
                "description": f"研究: {chapter_title}",
                "dependencies": [f"{chapter_base_id}-plan"],
                "input_mapping": {
                    "query": full_query,
                    "requirements": requirements
                },
                "output_mapping": {
                    f"$.context.chapters['{chapter_base_id}'].content": "search_answer",
                    f"$.context.chapters['{chapter_base_id}'].refs": "search_results"
                },
                "is_graph_extension": True
            }
            sub_steps.append(research_step)
            
            # Step 3: chapter_planner (decide_next)
            decide_step = {
                "id": f"{chapter_base_id}-decide",
                "role_type": "chapter_planner",
                "action": "decide_next",
                "description": f"评估章节: {chapter_title}",
                "dependencies": [f"{chapter_base_id}-research"],
                "input_mapping": {
                    "chapter_topic": full_query,
                    "research_result": f"${{$.context.chapters['{chapter_base_id}'].content}}",
                    "iteration": "1",
                    "max_iterations": max_iterations
                },
                "is_graph_extension": True
            }
            sub_steps.append(decide_step)
            
        plan = {
            "description": "执行子任务 (SubTasks Execution with Chapter Planning)",
            "steps": sub_steps
        }
        
        self.log(f"已拆解为 {len(chapters)} 个章节，每章节 3 个步骤 (plan → research → decide)。")
        self.emit_tool_result("plan_generator", f"Generated {len(sub_steps)} steps for {len(chapters)} chapters")
        
        return self.make_output(data={
            "subtask_plan": plan
        })


# =============================================================================
# Role 定义
# =============================================================================

class TaskManager(BaseRole):
    """
    角色: 任务拆解经理
    
    负责将大纲拆解为具体的执行计划。
    """
    name = "task_manager"
    description = "负责将大纲拆解为具体的执行计划。"
    category = "orchestration"
    tags = ["decompose", "task", "plan", "outline"]
    icon = "📊"
    
    def define_actions(self) -> List[Type[BaseAction]]:
        return [DecomposeAction]
    
    def define_tools(self) -> List[str]:
        return []  # 不使用外部工具
