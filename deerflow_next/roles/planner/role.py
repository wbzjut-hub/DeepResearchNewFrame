"""
planner 角色

根据目标生成执行计划。
"""

from typing import Dict, Any, List, Type
import json
from deerflow_next.sdk import BaseRole, BaseAction, ActionInput, ActionOutput
from deerflow_next.core.infrastructure.llm import LLMProvider


# =============================================================================
# Action 定义
# =============================================================================

class GeneratePlanAction(BaseAction):
    """
    Action: 根据目标生成执行计划 (Generate Plan from Goal)
    
    输出符合 core/types.py 定义的 Plan JSON 结构。
    """
    name = "generate_plan"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        # 获取输入
        # 使用 model_dump() 获取所有字段（包括 extra 字段）
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        goal = getattr(input, "goal", None) or inputs.get("goal") or inputs.get("message") or inputs.get("input")
        
        if not goal:
            return self.make_output(data={"error": "No goal provided to Planner"}, success=False)

        # Prompt Design
        prompt = f"""
        你是一个高级任务规划专家 (Planner)。
        你的任务是将用户的目标分解为一系列可执行的步骤 (Step)，并生成一个 JSON 格式的执行计划。

        用户目标: "{goal}"

        ### 可用角色 (Role Types)
        目前系统中注册了以下角色，你只能使用这些角色类型：
        1. "researcher": 擅长信息搜索、总结。输入通常是 "query"，输出是 "search_answer"。
        2. "planner": (不用於子步骤，除非需要递归规划)。

        ### 输出格式要求 (Strict JSON)
        请返回一个 JSON 对象，结构如下：
        {{
            "description": "计划描述",
            "steps": [
                {{
                    "id": "unique_step_id",
                    "role_type": "researcher", 
                    "description": "步骤描述",
                    "dependencies": [],
                    "input_mapping": {{ "query": "具体的搜索问题" }},
                    "output_mapping": {{ "$.context.step_result": "search_answer" }},
                    "pause_after": false
                }},
                ...
            ]
        }}

        ### 注意事项
        1. 步骤 ID 必须唯一且具有描述性（如 "search_topic_status"）。
        2. 确保依赖关系逻辑正确（后置步骤依赖前置步骤的输出）。
        3. input_mapping 的值如果是字符串字面量，直接写；如果是引用上下文，请使用 JSONPath (以 $. 开头)。
        4. 只输出 JSON，不要包含 Markdown 格式化（如 ```json ... ```）。
        """
        
        system_prompt = "You are a precise Workflow Planner. Output only valid JSON."
        
        try:
            print(f"[Planner] Generating plan for: {goal}")

            response_str = await LLMProvider.achat(prompt, system_prompt=system_prompt)
            
            # 清理 Markdown 代码块标记
            cleaned_json = response_str.strip()
            if cleaned_json.startswith("```json"):
                cleaned_json = cleaned_json[7:]
            if cleaned_json.startswith("```"):
                cleaned_json = cleaned_json[3:]
            if cleaned_json.endswith("```"):
                cleaned_json = cleaned_json[:-3]
                
            plan_data = json.loads(cleaned_json)
            
            print(f"[Planner] Plan generated with {len(plan_data.get('steps', []))} steps.")
            
            return self.make_output(data={"output": plan_data})
            
        except json.JSONDecodeError as e:
            return self.make_output(
                data={"error": f"Failed to parse Plan JSON: {e}", "raw_response": response_str},
                success=False,
                error=f"JSON Parse Error: {e}"
            )
        except Exception as e:
            return self.make_output(data={"error": f"Planner Error: {e}"}, success=False, error=str(e))


# =============================================================================
# Role 定义
# =============================================================================

class Planner(BaseRole):
    """
    角色: 规划师
    
    将复杂目标分解为可执行的计划。
    """
    name = "planner"
    description = "将复杂目标分解为可执行的计划。"
    category = "planning"
    tags = ["plan", "decompose", "workflow"]
    icon = "📝"
    
    def define_actions(self) -> List[Type[BaseAction]]:
        return [GeneratePlanAction]
    
    def define_tools(self) -> List[str]:
        return []  # 使用 LLM，不需要外部工具


# 兼容旧代码
planner_role = Planner()
router = planner_role.router if hasattr(planner_role, 'router') else None
