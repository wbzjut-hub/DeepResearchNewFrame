"""
outline_specialist 角色

负责通过多视角探索生成深度大纲 (Storm 模式)。
"""

from typing import Dict, Any, List, Type
from deerflow_next.sdk import BaseRole, BaseAction, ActionInput, ActionOutput
from deerflow_next.core.infrastructure.llm import LLMProvider
import asyncio
import json


# =============================================================================
# Action 定义
# =============================================================================

class GenerateOutlineAction(BaseAction):
    """
    Action: 生成 Storm 风格大纲
    
    通过多视角访谈模拟生成结构化大纲。
    """
    name = "generate_storm_outline"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        """
        执行大纲生成逻辑
        """
        # 获取 topic
        # 使用 model_dump() 获取所有字段（包括 extra 字段）
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        topic = getattr(input, "topic", None) or inputs.get("topic", "未知主题")
        
        # 1. 模拟 Perspective Discovery
        self.log(f"正在进行视角发现 (Perspective Discovery) 针对主题: {topic}...")
        personas = ["历史学家", "技术专家", "社会观察员"]
        self.log(f"生成关键视角: {', '.join(personas)}")
        
        # 2. 模拟 Conversation (Writer <-> Expert)
        self.log("启动多轮专家访谈 (Simulated Conversation)...")
        for persona in personas:
            self.emit_chunk(f"\n正在采访 {persona}...\n")
            await asyncio.sleep(0.5)  # Simulate latency
            self.log(f"{persona} 提供了关于 {topic} 的深度见解。")
            
        # 3. 生成真实大纲 (Real LLM Generation)
        prompt = f"""
        请为主题 "{topic}" 生成一份深度研究报告的大纲。
        采用 STORM 策略，确保包含多个维度的视角（如历史、技术、伦理、未来等）。
        
        输出格式要求 (JSON Only):
        {{
            "title": "报告标题",
            "chapters": [
                {{
                    "id": "ch1",
                    "title": "章节标题 (务必具体，包含主题词)", 
                    "description": "本章包含的具体内容...",
                    "requirements": "研究要求 (如引用数据、对比分析...)"
                }}
            ]
        }}
        请生成 2-3 个核心章节。数量不宜过多，重在深度。
        """
        
        self.log("正式请求 LLM 生成结构化大纲...")
        
        try:
            response = await LLMProvider.achat(prompt, system_prompt="You are a Lead Editor.")
            clean_json = response.replace("```json", "").replace("```", "").strip()
            outline = json.loads(clean_json)
        except Exception as e:
            self.log(f"生成失败: {e}，回退到基础大纲。")
            outline = {
                "title": f"{topic} 研究报告",
                "chapters": [
                    {"id": "c1", "title": f"{topic} 背景", "description": "简述背景", "requirements": "基础调研"},
                    {"id": "c2", "title": f"{topic} 核心机制", "description": "核心分析", "requirements": "深度解析"}
                ]
            }
        
        self.log(f"大纲生成完毕，包含 {len(outline.get('chapters', []))} 个章节。")
        
        # 输出用于 Context 的数据
        return self.make_output(data={
            "outline": outline,
            "meta": {"personas": personas, "mode": "storm"}
        })


# =============================================================================
# Role 定义
# =============================================================================

class OutlineSpecialist(BaseRole):
    """
    角色: 大纲专家 (Storm模式)
    
    通过多视角探索生成深度大纲。
    """
    name = "outline_specialist"
    description = "负责通过多视角探索生成深度大纲。"
    category = "planning"
    tags = ["outline", "storm", "perspective", "planning"]
    icon = "📋"
    
    def define_actions(self) -> List[Type[BaseAction]]:
        return [GenerateOutlineAction]
    
    def define_tools(self) -> List[str]:
        return []  # 使用 LLM，不需要外部工具
