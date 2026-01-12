"""
section_writer 角色

负责撰写单个章节的内容。
"""

from typing import Dict, Any, List, Type
import asyncio
from deerflow_next.sdk import BaseRole, BaseAction, ActionInput, ActionOutput


# =============================================================================
# Action 定义
# =============================================================================

class WriteSectionAction(BaseAction):
    """
    Action: 撰写单章节内容
    """
    name = "write_section"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        """
        Input: topic (chapter title), requirements
        Output: content, references
        """
        # 使用 model_dump() 获取所有字段（包括 extra 字段）
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        topic = getattr(input, "topic", None) or inputs.get("topic", "未知主题")
        requirements = getattr(input, "requirements", None) or inputs.get("requirements", "")
        
        self.log(f"开始撰写章节: {topic}")
        if requirements:
            self.log(f"要求: {requirements}")
            
        # 1. 模拟 Research
        self.log("正在搜索相关资料...")
        await asyncio.sleep(1.0)
        
        # 2. 模拟 Writing
        self.emit_chunk(f"### {topic}\n\n")
        content_chunks = [
            f"关于 {topic} 的深入分析。\n",
            "根据最新研究显示，这是一个快速发展的领域。\n",
            "技术细节包括 A, B, C。\n",
            "未来前景广阔。\n"
        ]
        
        full_content = f"### {topic}\n\n"
        
        for chunk in content_chunks:
            self.emit_chunk(chunk)
            full_content += chunk
            await asyncio.sleep(0.5)
            
        self.log("章节撰写完成。")
        
        return self.make_output(data={
            "content": full_content,
            "references": ["Ref 1", "Ref 2"]
        })


# =============================================================================
# Role 定义
# =============================================================================

class SectionWriter(BaseRole):
    """
    角色: 章节撰写者
    
    负责撰写单个章节的内容。
    """
    name = "section_writer"
    description = "负责撰写单个章节的内容。"
    category = "writing"
    tags = ["write", "section", "content"]
    icon = "✍️"
    
    def define_actions(self) -> List[Type[BaseAction]]:
        return [WriteSectionAction]
    
    def define_tools(self) -> List[str]:
        return []  # 模拟实现，不使用外部工具
