"""
Admin API - Role/Tool/Graph 管理台接口

提供 Role、Tool 和 Graph 的查询、脚手架创建功能。
"""

import os
from typing import List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/api/admin", tags=["admin"])


# =============================================================================
# 请求/响应模型
# =============================================================================

class RoleSummary(BaseModel):
    name: str
    description: str
    category: str
    icon: str
    is_enabled: bool
    action_count: int
    tool_count: int


class ToolSummary(BaseModel):
    name: str
    description: str
    category: str
    icon: str
    is_enabled: bool


class GraphSummary(BaseModel):
    """Graph 摘要信息"""
    name: str
    description: str
    category: str
    scenario_type: str
    backbone_nodes: List[str]
    expansion_points: List[str]


class ScaffoldRoleRequest(BaseModel):
    name: str
    description: str = ""
    category: str = "custom"
    icon: str = "🤖"
    actions: List[str] = ["DefaultAction"]


class ScaffoldToolRequest(BaseModel):
    name: str
    description: str = ""
    category: str = "custom"
    icon: str = "🔧"
    params: List[str] = ["query: str"]


# =============================================================================
# Role 查询 API
# =============================================================================

@router.get("/roles", response_model=List[RoleSummary])
async def list_roles():
    """获取所有 Role 摘要"""
    from deerflow_next.core.engine.registry import ServiceRegistry
    
    roles = []
    for role_type, config in ServiceRegistry.get_all().items():
        role = config.role_instance
        if role:
            roles.append(RoleSummary(
                name=role.name,
                description=role.description or "",
                category=getattr(role, "category", "default"),
                icon=getattr(role, "icon", "🤖"),
                is_enabled=getattr(role, "is_enabled", True),
                action_count=len(role.define_actions()) if hasattr(role, "define_actions") else 0,
                tool_count=len(role.define_tools()) if hasattr(role, "define_tools") else 0,
            ))
    
    return roles


@router.get("/roles/{name}")
async def get_role_detail(name: str):
    """获取单个 Role 详情"""
    from deerflow_next.core.engine.registry import ServiceRegistry
    
    config = ServiceRegistry.get(name)
    if not config or not config.role_instance:
        raise HTTPException(status_code=404, detail=f"Role '{name}' not found")
    
    role = config.role_instance
    return role.get_metadata() if hasattr(role, "get_metadata") else {
        "name": role.name,
        "description": role.description
    }


# =============================================================================
# Tool 查询 API
# =============================================================================

@router.get("/tools", response_model=List[ToolSummary])
async def list_tools():
    """获取所有 Tool 摘要"""
    from deerflow_next.tools import get_all_tools
    
    tools = []
    for tool in get_all_tools():
        tools.append(ToolSummary(
            name=tool.name,
            description=tool.description or "",
            category=getattr(tool, "category", "default"),
            icon=getattr(tool, "icon", "🔧"),
            is_enabled=getattr(tool, "is_enabled", True),
        ))
    
    return tools


@router.get("/tools/{name}")
async def get_tool_detail(name: str):
    """获取单个 Tool 详情"""
    from deerflow_next.tools import get_tool
    
    tool = get_tool(name)
    if not tool:
        raise HTTPException(status_code=404, detail=f"Tool '{name}' not found")
    
    return tool.get_metadata() if hasattr(tool, "get_metadata") else {
        "name": tool.name,
        "description": tool.description
    }


# =============================================================================
# 脚手架 API
# =============================================================================

@router.post("/scaffold/role")
async def scaffold_role(request: ScaffoldRoleRequest):
    """
    创建新 Role 骨架代码
    
    生成文件: roles/{name}/role.py
    """
    # 计算路径
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    role_dir = os.path.join(base_dir, "roles", request.name)
    role_file = os.path.join(role_dir, "role.py")
    
    # 检查是否已存在
    if os.path.exists(role_file):
        raise HTTPException(status_code=400, detail=f"Role '{request.name}' already exists")
    
    # 创建目录
    os.makedirs(role_dir, exist_ok=True)
    
    # 生成 Action 类代码
    action_classes = []
    for action_name in request.actions:
        class_name = "".join(word.capitalize() for word in action_name.split("_")) + "Action"
        action_classes.append(f'''
class {class_name}(BaseAction):
    """Action: {action_name}"""
    name = "{action_name}"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        
        # TODO: 在此实现具体逻辑
        self.log("执行 {action_name}...")
        
        return self.make_output(data={{"result": "..."}})
''')
    
    # 生成 Role 类名
    role_class_name = "".join(word.capitalize() for word in request.name.split("_"))
    
    # 生成完整代码
    code = f'''"""
{request.name} 角色

{request.description or '(请添加描述)'}
"""

from typing import List, Type
from deerflow_next.sdk import BaseRole, BaseAction, ActionInput, ActionOutput


# =============================================================================
# Action 定义
# =============================================================================
{"".join(action_classes)}

# =============================================================================
# Role 定义
# =============================================================================

class {role_class_name}(BaseRole):
    """
    角色: {request.name}
    """
    name = "{request.name}"
    description = "{request.description or '(请添加描述)'}"
    category = "{request.category}"
    icon = "{request.icon}"
    
    def define_actions(self) -> List[Type[BaseAction]]:
        return [{", ".join("".join(word.capitalize() for word in a.split("_")) + "Action" for a in request.actions)}]
    
    def define_tools(self) -> List[str]:
        return []  # TODO: 添加依赖的工具
'''
    
    # 写入文件
    with open(role_file, "w", encoding="utf-8") as f:
        f.write(code)
    
    return {
        "success": True,
        "message": f"Role '{request.name}' created successfully",
        "path": role_file
    }


@router.post("/scaffold/tool")
async def scaffold_tool(request: ScaffoldToolRequest):
    """
    创建新 Tool 骨架代码
    
    生成文件: tools/{name}/tool.py
    """
    # 计算路径
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tool_dir = os.path.join(base_dir, "tools", request.name)
    tool_file = os.path.join(tool_dir, "tool.py")
    
    # 检查是否已存在
    if os.path.exists(tool_file):
        raise HTTPException(status_code=400, detail=f"Tool '{request.name}' already exists")
    
    # 创建目录
    os.makedirs(tool_dir, exist_ok=True)
    
    # 生成参数字符串
    params_str = ", ".join(request.params)
    
    # 生成代码
    code = f'''"""
{request.name} 工具

{request.description or '(请添加描述)'}
"""

from typing import Dict, Any
from deerflow_next.sdk import tool


@tool(
    name="{request.name}",
    description="{request.description or '(请添加描述)'}",
    timeout=30.0,
    max_retries=1
)
async def {request.name}({params_str}) -> Dict[str, Any]:
    """
    {request.description or '工具功能描述'}
    
    Args:
        {chr(10).join("        " + p.split(":")[0] + ": " + p.split(":")[1].strip() if ":" in p else p for p in request.params)}
        
    Returns:
        Dict: 执行结果
    """
    # TODO: 在此实现具体逻辑
    
    return {{
        "result": "...",
        "success": True
    }}


# 设置工具元数据 (管理台展示用)
{request.name}.category = "{request.category}"
{request.name}.tags = []
{request.name}.icon = "{request.icon}"
'''
    
    # 写入文件
    with open(tool_file, "w", encoding="utf-8") as f:
        f.write(code)
    
    return {
        "success": True,
        "message": f"Tool '{request.name}' created successfully",
        "path": tool_file
    }


# =============================================================================
# Graph 查询 API
# =============================================================================

def _get_all_graphs():
    """获取所有已注册的 Graph 实例"""
    from deerflow_next.graphs import GeneralReportGraph
    
    # 目前只有 GeneralReportGraph，后续可扩展为自动发现机制
    graphs = [
        GeneralReportGraph(),
    ]
    return graphs


@router.get("/graphs", response_model=List[GraphSummary])
async def list_graphs():
    """获取所有 Graph 摘要"""
    graphs = _get_all_graphs()
    
    result = []
    for graph in graphs:
        try:
            backbone = graph.define_backbone()
            result.append(GraphSummary(
                name=graph.name,
                description=graph.description or "",
                category=getattr(graph, "category", "default"),
                scenario_type=getattr(graph, "scenario_type", "general"),
                backbone_nodes=[s.id for s in backbone],
                expansion_points=graph.get_expansion_points(),
            ))
        except Exception as e:
            print(f"[Admin] Error loading graph: {e}")
    
    return result


@router.get("/graphs/{name}")
async def get_graph_detail(name: str):
    """获取单个 Graph 详情"""
    graphs = _get_all_graphs()
    
    for graph in graphs:
        if graph.name == name:
            return graph.get_metadata() if hasattr(graph, "get_metadata") else {
                "name": graph.name,
                "description": graph.description
            }
    
    raise HTTPException(status_code=404, detail=f"Graph '{name}' not found")


@router.get("/graphs/{name}/mermaid")
async def get_graph_mermaid(name: str):
    """获取 Graph 的 Mermaid 可视化代码"""
    graphs = _get_all_graphs()
    
    for graph in graphs:
        if graph.name == name:
            mermaid = graph.to_mermaid() if hasattr(graph, "to_mermaid") else ""
            return {
                "name": graph.name,
                "mermaid": mermaid
            }
    
    raise HTTPException(status_code=404, detail=f"Graph '{name}' not found")


@router.get("/graphs/{name}/validate")
async def validate_graph(name: str):
    """验证 Graph 结构"""
    graphs = _get_all_graphs()
    
    for graph in graphs:
        if graph.name == name:
            is_valid = graph.validate() if hasattr(graph, "validate") else True
            return {
                "name": graph.name,
                "valid": is_valid,
                "required_context": graph.get_required_context_keys() if hasattr(graph, "get_required_context_keys") else []
            }
    
    raise HTTPException(status_code=404, detail=f"Graph '{name}' not found")

