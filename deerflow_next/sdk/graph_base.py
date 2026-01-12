"""
DeerFlow SDK Graph 抽象基类

定义 Graph 的标准化接口和基础实现。
支持双层架构：L1 主干骨架 + L2 JSONPlan 动态扩展。
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from deerflow_next.core.types import Plan, Step, WorkflowState


# =============================================================================
# 扩展模式常量
# =============================================================================

class ExpansionMode:
    """JSONPlan 扩展模式"""
    NONE = "none"        # 不裂变：直接执行
    LINEAR = "linear"    # 线性扩展：1→1 顺序执行
    FISSION = "fission"  # 裂变扩展：1→N 并行执行 (纺锤体)


# =============================================================================
# BaseGraph 抽象基类
# =============================================================================

class BaseGraph(ABC):
    """
    Graph 抽象基类
    
    双层架构设计：
    - L1 (Backbone): 主干骨架，由 define_backbone() 定义，结构固定
    - L2 (SubPlan):  子任务流程，由 Role 返回的 JSONPlan 动态生成
    
    扩展决策权分配：
    - Graph: 定义哪些节点是扩展点 (get_expansion_points)
    - Role:  决定是否扩展、扩展内容 (输出 JSONPlan)
    - Engine: 执行扩展 (调用 GraphLoader)
    
    核心职责：
    1. 定义主干骨架拓扑 (L1)
    2. 声明允许动态扩展的节点 (L2 入口)
    3. 验证 Role 返回的 JSONPlan
    4. 管理数据在节点间的流转
    
    使用示例:
        class ResearchGraph(BaseGraph):
            name = "research_graph"
            
            def define_backbone(self):
                return [
                    Step(id="outline", role_type="outline_specialist"),
                    Step(id="decompose", role_type="task_manager", dependencies=["outline"]),
                    Step(id="merge", role_type="editor"),
                    Step(id="polish", role_type="editor", dependencies=["merge"]),
                ]
            
            def get_expansion_points(self):
                return ["decompose"]  # 此节点的 Role 可返回 JSONPlan 触发扩展
    """
    
    # === 元信息 ===
    name: str = "base_graph"
    description: str = ""
    category: str = "default"
    version: str = "1.0.0"
    scenario_type: str = "general"  # 纵向场景: general | medical | finance | legal
    
    # =========================================================================
    # L1: 主干骨架 (Backbone) - 子类必须实现
    # =========================================================================
    
    @abstractmethod
    def define_backbone(self) -> List["Step"]:
        """
        定义 L1 主干骨架 (静态结构)
        
        这是图的核心骨架，结构固定，不可运行时修改。
        
        Returns:
            List[Step]: 骨架节点列表
            
        示例:
            return [
                Step(id="outline", role_type="outline_specialist"),
                Step(id="decompose", role_type="task_manager", dependencies=["outline"]),
                Step(id="merge", role_type="editor"),
                Step(id="polish", role_type="editor", dependencies=["merge"]),
            ]
        """
        pass
    
    @abstractmethod
    def get_expansion_points(self) -> List[str]:
        """
        声明允许 L2 动态扩展的节点 ID
        
        这些节点执行后可能产生 JSONPlan，触发子任务图扩展。
        
        Returns:
            List[str]: 允许扩展的节点 ID 列表
            
        示例:
            return ["decompose"]  # decompose 节点可产生多个 writer 子任务
        """
        pass
    
    # =========================================================================
    # L2: 子任务流程 (SubPlan) - 由 JSONPlan 动态管理
    # =========================================================================
    
    def get_expansion_mode(self, step_id: str, step_result: Dict) -> str:
        """
        根据 Role 输出判断扩展模式
        
        注意：Role 通过输出 JSONPlan 来决定是否扩展以及扩展内容。
        此方法只是根据输出格式判断扩展类型，不做实际决策。
        
        Args:
            step_id: 节点 ID
            step_result: Role 执行结果 (可能包含 steps 字段)
            
        Returns:
            str: ExpansionMode.NONE | LINEAR | FISSION
        """
        # Role 输出中包含 steps 则表示需要扩展
        if isinstance(step_result, dict):
            steps = step_result.get("steps") or step_result.get("plan", {}).get("steps", [])
            if steps:
                if len(steps) > 1:
                    return ExpansionMode.FISSION
                elif len(steps) == 1:
                    return ExpansionMode.LINEAR
        return ExpansionMode.NONE
    
    def on_expansion_request(
        self, 
        parent_step_id: str, 
        plan_data: Dict, 
        mode: str
    ) -> "Plan":
        """
        处理 Role 返回的 JSONPlan 扩展请求
        
        此方法负责验证和转换 Role 输出的 JSONPlan。
        Graph 可覆盖此方法添加额外验证或转换逻辑。
        
        Args:
            parent_step_id: 触发扩展的父节点 ID
            plan_data: Role 返回的 JSONPlan 数据
            mode: 扩展模式
            
        Returns:
            Plan: 解析后的子任务计划
        """
        from deerflow_next.core.engine.graph_loader import GraphLoader
        return GraphLoader._parse_plan(plan_data)
    
    def get_merge_point_for(self, expansion_point_id: str) -> Optional[str]:
        """
        获取扩展点对应的汇聚节点
        
        纺锤体模式下，子任务完成后需要重新汇聚到 L1 骨架的某个节点。
        
        Args:
            expansion_point_id: 扩展点节点 ID
            
        Returns:
            str: 汇聚节点 ID，None 表示不需要汇聚
            
        示例:
            if expansion_point_id == "decompose":
                return "merge"  # decompose 扩展的子任务汇聚到 merge
        """
        return None
    
    # =========================================================================
    # 组合方法 (Engine 调用)
    # =========================================================================
    
    def define_structure(self) -> "Plan":
        """
        生成完整的初始 Plan (L1 骨架)
        
        Engine 启动时调用，返回初始图结构。
        """
        from deerflow_next.core.types import Plan
        return Plan(steps=self.define_backbone())
    
    def get_entry_point(self) -> str:
        """获取入口节点 ID"""
        backbone = self.define_backbone()
        for step in backbone:
            if not step.dependencies:
                return step.id
        return backbone[0].id if backbone else ""
    
    def is_expansion_point(self, step_id: str) -> bool:
        """检查节点是否是扩展点"""
        return step_id in self.get_expansion_points()
    
    # =========================================================================
    # 状态契约
    # =========================================================================
    
    def get_required_context_keys(self) -> List[str]:
        """
        定义此 Graph 所需的 Context 字段
        
        子类可覆盖以声明必需的输入字段。
        引擎在启动前可以校验这些字段是否存在。
        
        Returns:
            List[str]: 必需的 context 键名列表
            
        示例:
            return ["topic"]  # ResearchGraph 需要 topic 字段
        """
        return []
    
    def validate(self) -> bool:
        """
        验证图结构
        
        检查死循环、孤立节点、无效 role_type 等。
        
        Returns:
            bool: 验证是否通过
        """
        backbone = self.define_backbone()
        if not backbone:
            return False
        
        # 检查入口点
        has_entry = any(not s.dependencies for s in backbone)
        if not has_entry:
            return False
        
        # 检查扩展点是否在骨架中
        backbone_ids = {s.id for s in backbone}
        for ep in self.get_expansion_points():
            if ep not in backbone_ids:
                return False
        
        return True
    
    # =========================================================================
    # ID 管理
    # =========================================================================
    
    def generate_next_id(self, parent_id: str, index: int = 0) -> str:
        """
        生成子节点 ID
        
        确保全局唯一性和层级可追溯性。
        
        Args:
            parent_id: 父节点 ID
            index: 子节点索引
            
        Returns:
            str: 生成的节点 ID
            
        示例:
            generate_next_id("3", 1) -> "3-1"
            generate_next_id("3-1", 2) -> "3-1-2"
        """
        return f"{parent_id}-{index}" if parent_id else str(index)
    
    # =========================================================================
    # 生命周期钩子
    # =========================================================================
    
    def on_before_run(self, state: "WorkflowState") -> "WorkflowState":
        """执行前钩子"""
        return state
    
    def on_after_run(self, state: "WorkflowState") -> "WorkflowState":
        """执行后钩子"""
        return state
    
    def on_node_complete(self, step_id: str, result: Dict) -> None:
        """节点完成回调"""
        pass
    
    def on_error(self, step_id: str, error: Exception) -> bool:
        """错误处理回调，返回 True 继续执行"""
        return True
    
    # =========================================================================
    # 持久化
    # =========================================================================
    
    def serialize(self) -> Dict:
        """序列化图状态（用于断点续传）"""
        return {
            "name": self.name,
            "version": self.version,
            "scenario_type": self.scenario_type,
            "backbone": [s.model_dump() for s in self.define_backbone()],
            "expansion_points": self.get_expansion_points(),
        }
    
    @classmethod
    def deserialize(cls, data: Dict) -> "BaseGraph":
        """反序列化图状态"""
        raise NotImplementedError("子类需实现 deserialize 方法")
    
    # =========================================================================
    # 可观测性
    # =========================================================================
    
    def to_mermaid(self) -> str:
        """转换为 Mermaid 格式（用于文档/调试）"""
        lines = ["graph LR"]
        for step in self.define_backbone():
            for dep in step.dependencies:
                lines.append(f"    {dep} --> {step.id}")
        return "\n".join(lines)
    
    def get_metadata(self) -> Dict[str, Any]:
        """获取 Graph 元信息"""
        return {
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "version": self.version,
            "scenario_type": self.scenario_type,
            "backbone_nodes": [s.id for s in self.define_backbone()],
            "expansion_points": self.get_expansion_points(),
            "required_context": self.get_required_context_keys(),
        }
    
    def get_summary(self) -> Dict[str, Any]:
        """获取 Graph 摘要信息（用于列表展示）"""
        return {
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "scenario_type": self.scenario_type,
        }


# =============================================================================
# 导出
# =============================================================================

__all__ = [
    "BaseGraph",
    "ExpansionMode",
]
