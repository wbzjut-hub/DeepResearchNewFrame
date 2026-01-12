# Graph 抽象层设计方案

> **日期**: 2026-01-11
> **状态**: ✅ 已评审 (v2.0)
> **目标**: 支持多种纵向场景（研究报告、代码生成、数据分析等）使用不同 Graph 实现
> **更新**: 整合专家评审意见，强化状态契约、ID生成控制、可观测性接口

---

## 1. 问题背景

### 1.1 当前架构缺陷

基于 `架构反思文档.md` 和代码审查，识别出以下问题：

| 问题 | 描述 | 影响 |
|------|------|------|
| Role 与引擎耦合 | 添加新 Role 需修改 Mapper/EventRelay/GraphLoader | 难以扩展 |
| 图扩展协议隐式 | GraphLoader 用启发式代码猜测叶子节点 | 不支持多种拓扑 |
| 缺少 Graph 抽象 | 只有一个 `GraphEngine`，无法支持多场景 | 无法工程化复用 |

### 1.2 核心原则

```
Graph 负责编排 (Orchestration) ← JSONPlan 控制
Role 负责执行 (Execution) ← 单一职责
```

---

## 2. Graph 抽象层设计

### 2.1 层级结构

```
┌─────────────────────────────────────────────────────────────┐
│                    Graph 层级设计                            │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│   BaseGraph (抽象基类)                                       │
│       ↑                                                     │
│   HybridGraph (通用报告生成)                                 │
│       ↑                                                     │
│   ResearchGraph (当前实现)                                   │
│                                                             │
│   预留字段: scenario_type                                    │
│   ┌────────────────────────────────────────┐                │
│   │ scenario_type = "general"   # 通用研究  │                │
│   │ scenario_type = "medical"   # 医疗(未来)│                │
│   │ scenario_type = "finance"   # 金融(未来)│                │
│   │ scenario_type = "legal"     # 法律(未来)│                │
│   └────────────────────────────────────────┘                │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

**当前阶段**：只实现 `ResearchGraph`（通用研究报告），通过 `scenario_type` 字段预留扩展能力。

### 2.2 BaseGraph 抽象类

```python
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional

class BaseGraph(ABC):
    """
    Graph 抽象基类
    
    双层架构设计：
    - L1 (Backbone): 主干骨架，由 define_backbone() 定义，结构固定
    - L2 (SubPlan):  子任务流程，由 JSONPlan 动态生成，可运行时扩展
    
    核心职责：
    1. 定义主干骨架拓扑 (L1)
    2. 声明允许动态扩展的节点 (L2 入口)
    3. 管理 Role 的调度顺序
    4. 管理数据在节点间的流转
    """
    # === 元信息 ===
    name: str = "base_graph"
    description: str = ""
    category: str = "default"
    version: str = "1.0.0"
    scenario_type: str = "general"
    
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
                Step(id="merge", role_type="editor"),  # 依赖由 L2 动态连接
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
    
    # 扩展模式枚举
    EXPANSION_NONE = "none"        # 不裂变：直接执行
    EXPANSION_LINEAR = "linear"    # 线性扩展：1→1 顺序执行
    EXPANSION_FISSION = "fission"  # 裂变扩展：1→N 并行执行 (纺锤体)
    
    def get_expansion_mode(self, step_id: str, step_result: Dict) -> str:
        """
        根据节点执行结果决定扩展模式
        
        子类可覆盖以实现条件裂变逻辑。
        
        Args:
            step_id: 节点 ID
            step_result: 节点执行结果
            
        Returns:
            str: EXPANSION_NONE | EXPANSION_LINEAR | EXPANSION_FISSION
            
        示例:
            def get_expansion_mode(self, step_id, step_result):
                if step_id == "decompose":
                    chapters = step_result.get("chapters", [])
                    if len(chapters) > 1:
                        return self.EXPANSION_FISSION  # 多章节裂变
                    elif len(chapters) == 1:
                        return self.EXPANSION_LINEAR   # 单章节线性
                return self.EXPANSION_NONE
        """
        # 默认逻辑：如果节点返回了 steps，则裂变
        if isinstance(step_result, dict) and step_result.get("steps"):
            steps = step_result.get("steps", [])
            if len(steps) > 1:
                return self.EXPANSION_FISSION
            elif len(steps) == 1:
                return self.EXPANSION_LINEAR
        return self.EXPANSION_NONE
    
    def on_expansion_request(self, parent_step_id: str, plan_data: Dict, mode: str) -> "Plan":
        """
        处理 L2 子任务扩展请求
        
        当 L1 骨架中的 expansion point 节点产生 JSONPlan 时调用。
        
        Args:
            parent_step_id: 触发扩展的父节点 ID
            plan_data: Role 返回的 JSONPlan 数据
            mode: 扩展模式 (EXPANSION_LINEAR | EXPANSION_FISSION)
            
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
    # 工具方法
    # =========================================================================
    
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
        }
```

### 2.3 三种 Graph 实现

#### StaticGraph (代码定义，流程固定)

```python
class StaticGraph(BaseGraph):
    """
    静态图 - 流程完全由代码定义
    适用于: 流程固定的场景（如 CI/CD Pipeline、固定流程审批）
    
    特点: 编译时确定，运行时不可变
    """
    
    def define_structure(self) -> Plan:
        # 代码中硬编码所有步骤和依赖
        return Plan(steps=[
            Step(id="step1", role_type="role_a", ...),
            Step(id="step2", role_type="role_b", dependencies=["step1"]),
            Step(id="step3", role_type="role_c", dependencies=["step2"]),
        ])
    
    def get_entry_point(self) -> str:
        return "step1"
```

#### DynamicGraph (JSONPlan 驱动)

```python
class DynamicGraph(BaseGraph):
    """
    动态图 - 结构由 JSONPlan 定义
    适用于: 需要动态扩展的场景（如研究报告、多章节生成）
    
    关键特性:
    - 支持运行时扩展 (is_graph_extension)
    - JSONPlan 控制 Role 的添加顺序
    - Role 不决定下一步执行什么，Graph 决定
    """
    
    def __init__(self, initial_plan: Plan):
        self.plan = initial_plan  # 从 JSONPlan 加载
    
    def define_structure(self) -> Plan:
        return self.plan
    
    def get_entry_point(self) -> str:
        # 找到没有依赖的节点作为入口
        for step in self.plan.steps:
            if not step.dependencies:
                return step.id
        return self.plan.steps[0].id
    
    def expand(self, new_steps: List[Step], parent_id: str) -> None:
        """
        动态扩展图结构
        
        由 GraphLoader.expand_graph() 调用
        """
        pass
```

#### HybridGraph (混合模式)

```python
class HybridGraph(BaseGraph):
    """
    混合图 - 主骨架固定 + 子任务动态
    适用于: 混合报告架构（L1 静态主干 + L2 动态子任务）
    
    示例流程:
    Outline(静态) -> Decompose(静态) -> [Writers...](动态) -> Merge(静态)
    """
    
    def define_static_backbone(self) -> List[Step]:
        """定义静态主干（由代码定义）"""
        return [
            Step(id="outline", role_type="outline_specialist"),
            Step(id="decompose", role_type="task_manager", dependencies=["outline"]),
            Step(id="merge", role_type="editor"),  # 依赖稍后重定向
        ]
    
    def allow_expansion_at(self) -> List[str]:
        """声明允许动态扩展的节点"""
        return ["decompose"]
    
    def define_structure(self) -> Plan:
        return Plan(steps=self.define_static_backbone())
```

---

## 3. 文件结构规划

```
deerflow_next/
├── sdk/
│   ├── graph_base.py      # [NEW] BaseGraph 抽象类
│   ├── role_base.py       # (已有) Role 抽象类
│   └── action_base.py     # (已有) Action 抽象类
│
├── graphs/                 # [NEW] Graph 实现目录
│   ├── __init__.py
│   ├── research_graph.py  # 研究报告 Graph (迁移当前功能)
│   ├── codegen_graph.py   # 代码生成 Graph (未来)
│   └── analysis_graph.py  # 数据分析 Graph (未来)
│
├── core/
│   ├── engine/
│   │   ├── graph_engine.py  # 重构为通用执行引擎
│   │   ├── graph_loader.py  # 扩展支持 ExtensionMeta
│   │   └── mapper.py        # 新增 ContextPath 支持
│   └── types.py              # 新增 ExtensionMeta 类型
```

---

## 4. 图扩展协议显式化

### 4.1 问题

当前 `graph_loader.py` 使用启发式代码判断叶子节点：

```python
# 隐式判断 - 易出错
leaf_ids = [s.id for s in new_plan.steps if s.id not in dependencies_in_new_plan]
```

### 4.2 解决方案

Role 显式声明扩展元信息：

```python
class ExtensionMeta(BaseModel):
    type: str = "linear"      # linear | spindle | parallel
    leaves: List[str] = []    # 显式声明叶子节点
    merge_point: str = ""     # 汇聚点（仅 spindle 需要）

# Role 返回格式
return {
    "output": {...},
    "extension": {
        "type": "spindle",
        "leaves": ["3-1-M"],  # 显式声明，无需推断
    },
    "steps": [...]
}
```

---

## 5. 实施计划

| 阶段 | 内容 | 改动量 | 优先级 |
|------|------|--------|--------|
| Phase 0-1 | 创建 `sdk/graph_base.py` | 小 | ✅ 高 |
| Phase 0-2 | 创建 `graphs/` 目录 + ResearchGraph | 中 | ✅ 高 |
| Phase 0-3 | 重构 `graph_engine.py` 使用 BaseGraph | 中 | ✅ 高 |
| Phase 1 | 新增 ExtensionMeta | 小 | 中 |
| Phase 2 | 新增 ContextPath 工具类 | 小 | 低 |
| Phase 3 | 事件协议升级 | 中 | 可延后 |

## 6. 专家评审结论

### 6.1 待讨论问题回答

#### Q1: BaseGraph 是否需要更多抽象方法？

**✅ 建议增加以下方法：**

| 方法 | 用途 |
|------|------|
| `validate()` | 执行前检查死循环、孤立节点、无效 role_type |
| `serialize() / deserialize()` | 支持断点续传，图状态持久化 |
| `get_required_context_keys()` | 定义所需的 Context 字段（状态契约） |
| `generate_next_id(parent_id)` | 统一 Step ID 生成逻辑 |
| `to_cytoscape_json() / to_mermaid()` | 可观测性接口，支持前端可视化 |

#### Q2: 管理台是否需要支持 Graph？

**✅ 非常有必要。**

管理价值：
1. **资产列表**：看到当前系统支持多少种业务场景
2. **可视化调试**：点击 `ResearchGraph` 即可预览它的 L1 骨架
3. **模拟运行**：支持 Dry Run 测试

#### Q3: ResearchGraph 是否需要保留 Hybrid 模式？

**✅ 必须保留。**

理由：纯 `DynamicGraph` 虽然灵活，但在工程上难以预测。对于"研究报告"这种严肃场景，`Outline -> Decompose -> Merge -> Polish` 这个骨架是经过验证的 SOP。

**结论**：`ResearchGraph` 应继承 `HybridGraph`。

---

### 6.2 深度优化建议

#### A. 强化 Graph 作为"状态契约"的角色

在 `BaseGraph` 中增加 **`ContextSchema`** 定义：

```python
class BaseGraph(ABC):
    # === 新增：状态契约 ===
    
    def get_required_context_keys(self) -> List[str]:
        """
        定义此 Graph 所需的 Context 字段
        
        示例：
        - ResearchGraph 需要: ["topic", "outline"]
        - CodeGenGraph 需要: ["repo_path", "task_description"]
        """
        return []
```

**理由**：引擎在启动前可以根据这个方法校验用户传入的初始数据是否完整。

#### B. 统一 Step ID 的生成控制权

将层级 ID 的生成逻辑实现在 `BaseGraph` 的工具方法中：

```python
class BaseGraph(ABC):
    # === 新增：ID 生成器 ===
    
    def generate_next_id(self, parent_id: str, index: int = 0) -> str:
        """
        生成子节点 ID，确保全局唯一性和层级可追溯性
        
        示例:
        - parent_id="3", index=1 -> "3-1"
        - parent_id="3-1", index=2 -> "3-1-2"
        """
        return f"{parent_id}-{index}" if parent_id else str(index)
```

**逻辑**：无论是静态还是动态扩展，所有的 ID 分配必须经过此方法。

#### C. 增加"可观测性"接口

为配合前端可视化，`BaseGraph` 提供 UI 友好格式转换：

```python
class BaseGraph(ABC):
    # === 新增：可观测性接口 ===
    
    def to_cytoscape_json(self) -> Dict:
        """转换为 Cytoscape.js 格式（用于前端可视化）"""
        nodes = [{"data": {"id": s.id, "label": s.role_type}} for s in self.plan.steps]
        edges = []
        for s in self.plan.steps:
            for dep in s.dependencies:
                edges.append({"data": {"source": dep, "target": s.id}})
        return {"nodes": nodes, "edges": edges}
    
    def to_mermaid(self) -> str:
        """转换为 Mermaid 格式（用于文档/调试）"""
        lines = ["graph LR"]
        for s in self.plan.steps:
            for dep in s.dependencies:
                lines.append(f"    {dep} --> {s.id}")
        return "\n".join(lines)
```

---

### 6.3 Engine 重构建议

重构后的 `GraphEngine` 应该更像一个 **VM (虚拟机)**：

```python
class GraphEngine:
    def __init__(self, graph: BaseGraph, thread_id: str):
        self.graph = graph
        self.thread_id = thread_id
        
    async def run(self, initial_inputs: Dict):
        # 1. 初始化
        plan = self.graph.define_structure()
        state = WorkflowState(thread_id=self.thread_id, plan=plan)
        state.context.update(initial_inputs)
        
        # 2. 执行前钩子
        state = self.graph.on_before_run(state)
        
        # 3. 进入循环逻辑 (虚拟机启动)
        # ... 原有的调度逻辑，但从 self.graph 获取拓扑信息 ...
        
        # 4. 执行后钩子
        state = self.graph.on_after_run(state)
```

---

### 6.4 ExtensionMeta 补充：数据合并策略

在 `ExtensionMeta` 中增加 **`data_merge_strategy`** 字段：

```python
class ExtensionMeta(BaseModel):
    type: str = "linear"              # linear | spindle | parallel
    leaves: List[str] = []            # 显式声明叶子节点
    merge_point: str = ""             # 汇聚点
    data_merge_strategy: str = "concat"  # 新增
```

**合并策略选项：**

| 策略 | 说明 |
|------|------|
| `spindle_concat` | 按顺序拼接所有章节 |
| `spindle_reduce` | 让模型对所有章节进行摘要提取 |
| `spindle_select` | 选出最好的一个结果 |

**作用**：指导 `Merge` 节点如何处理来自 `0-1-*` 的海量本地文件路径。

---

## 7. 更新后的 BaseGraph 完整定义

```python
from abc import ABC, abstractmethod
from typing import Dict, Any, List

class BaseGraph(ABC):
    """
    Graph 抽象基类 (v2.0)
    
    核心职责：
    1. 定义工作流拓扑结构
    2. 控制 Role 的调度顺序
    3. 管理数据在节点间的流转
    4. 提供状态契约和可观测性接口
    """
    # === 元信息 ===
    name: str = "base_graph"
    description: str = ""
    category: str = "default"
    version: str = "1.0.0"
    scenario_type: str = "general"  # 纵向场景: general | medical | finance | legal
    
    # === 抽象方法（子类必须实现）===
    
    @abstractmethod
    def define_structure(self) -> "Plan":
        """定义图结构"""
        pass
    
    @abstractmethod
    def get_entry_point(self) -> str:
        """定义入口节点 ID"""
        pass
    
    # === 状态契约 ===
    
    def get_required_context_keys(self) -> List[str]:
        """定义此 Graph 所需的 Context 字段"""
        return []
    
    def validate(self) -> bool:
        """验证图结构（检查死循环、孤立节点等）"""
        # TODO: 实现拓扑排序检测
        return True
    
    # === ID 管理 ===
    
    def generate_next_id(self, parent_id: str, index: int = 0) -> str:
        """生成子节点 ID"""
        return f"{parent_id}-{index}" if parent_id else str(index)
    
    # === 生命周期钩子 ===
    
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
        """错误处理回调"""
        return True
    
    # === 持久化 ===
    
    def serialize(self) -> Dict:
        """序列化图状态（用于断点续传）"""
        return {"name": self.name, "structure": self.define_structure().model_dump()}
    
    @classmethod
    def deserialize(cls, data: Dict) -> "BaseGraph":
        """反序列化图状态"""
        raise NotImplementedError
    
    # === 可观测性 ===
    
    def to_cytoscape_json(self) -> Dict:
        """转换为 Cytoscape.js 格式"""
        plan = self.define_structure()
        nodes = [{"data": {"id": s.id, "label": s.role_type}} for s in plan.steps]
        edges = []
        for s in plan.steps:
            for dep in s.dependencies:
                edges.append({"data": {"source": dep, "target": s.id}})
        return {"nodes": nodes, "edges": edges}
    
    def to_mermaid(self) -> str:
        """转换为 Mermaid 格式"""
        plan = self.define_structure()
        lines = ["graph LR"]
        for s in plan.steps:
            for dep in s.dependencies:
                lines.append(f"    {dep} --> {s.id}")
        return "\n".join(lines)
    
    def get_metadata(self) -> Dict[str, Any]:
        """获取 Graph 元信息"""
        return {
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "version": self.version,
            "required_context": self.get_required_context_keys(),
        }
```

---

## 8. 更新后的实施计划

| 阶段 | 内容 | 改动量 | 优先级 |
|------|------|--------|--------|
| Phase 0-1 | 创建 `sdk/graph_base.py` (含所有新增方法) | 中 | ✅ 高 |
| Phase 0-2 | 创建 `graphs/research_graph.py` (继承 HybridGraph) | 中 | ✅ 高 |
| Phase 0-3 | 重构 `graph_engine.py` 使用 BaseGraph | 中 | ✅ 高 |
| Phase 1 | 新增 ExtensionMeta (含 data_merge_strategy) | 小 | ✅ 高 |
| Phase 2 | 管理台 Graph 支持 | 中 | 中 |
| Phase 3 | 事件协议升级 | 中 | 可延后 |

---

*文档结束 - v2.0*

