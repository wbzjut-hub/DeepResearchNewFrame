from typing import List, Dict, Optional, Any, Annotated
from pydantic import BaseModel, Field
import operator

# --- Reducers for LangGraph ---
def merge_dict(a: Dict, b: Dict) -> Dict:
    """
    Deep merges two dictionaries.
    Nested dicts are recursively merged instead of overwritten.
    This is critical for parallel nodes that update different keys in nested structures.
    """
    a = a or {}
    b = b or {}
    
    result = a.copy()
    for key, value in b.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            # Recursively merge nested dicts
            result[key] = merge_dict(result[key], value)
        else:
            result[key] = value
    return result

def append_list(a: List, b: List) -> List:
    """Appends to a list."""
    a = a or []
    b = b or []
    return a + b

# --- 1. Graph Protocol (指令集) ---

class Step(BaseModel):
    """
    图的最基本执行单元。
    代表一个原子任务，对应一个 Role 的执行。
    """
    id: str = Field(..., description="步骤唯一ID")
    role_type: str = Field(..., description="执行角色的类型，用于Registry查找")
    description: str = Field(..., description="任务描述，供人工审阅")

    # --- 1.1 数据流 (Data Edges) ---
    input_mapping: Dict[str, str] = Field(
        default_factory=dict, 
        description="输入映射。Key: Role输入参数名, Value: Context中的JSONPath"
    )
    output_mapping: Dict[str, str] = Field(
        default_factory=dict,
        description="输出映射。Key: Context中的JSONPath, Value: Role输出结果的提取路经"
    )
    
    dependencies: List[str] = Field(
        default_factory=list, 
        description="前置依赖的Step ID列表，定义DAG结构"
    )

    # --- 1.2 动态图展开 (Graph Expansion) ---
    is_graph_extension: bool = Field(
        False, 
        description="若为True，Engine会将该步骤的输出解析为新的Plan，并动态挂载到图中"
    )


    # --- 1.3 调度控制 (Orchestration) --- [TODO: Phase 2]
    # 以下字段已声明但尚未在 Engine 中实现
    is_parallel: bool = Field(False, description="逻辑并行标志")
    aggregation_strategy: str = Field("best_effort", description="收缩策略")
    timeout: int = Field(300, description="超时控制(秒)")

    # --- 1.4 中断与调试 (Interrupt / Breakpoint) ---
    pause_after: bool = Field(
        False, 
        description="内核断点。执行完此步骤后，强行挂起工作流等待人工信号"
    )

    # --- 1.5 容错隔离 (Branch Firewall) ---
    continue_on_failure: bool = Field(
        True, 
        description="分支防火墙。若失败，是否允许跳过此节点继续执行后续无强依赖的分支"
    )

class Plan(BaseModel):
    """
    完整的指令集。
    Engine 运行时的唯一真理。
    """
    steps: List[Step] = Field(..., description="构成DAG的所有步骤")
    description: Optional[str] = None


class ExtensionMeta(BaseModel):
    """
    图扩展元信息
    
    让 Role 显式声明扩展模式，而非让 GraphLoader 隐式推断。
    
    扩展类型:
    - linear: 线性扩展 (1→1)
    - fission: 裂变扩展 (1→N，纺锤体模式)
    - parallel: 并行扩展 (无汇聚)
    
    数据合并策略 (仅 fission 模式):
    - concat: 按顺序拼接所有结果
    - reduce: 对所有结果进行摘要提取
    - select: 选出最好的一个结果
    """
    type: str = Field("linear", description="扩展类型: linear | fission | parallel")
    leaves: List[str] = Field(default_factory=list, description="显式声明的叶子节点 ID")
    merge_point: Optional[str] = Field(None, description="汇聚节点 ID (仅 fission 需要)")
    data_merge_strategy: str = Field("concat", description="数据合并策略: concat | reduce | select")

# --- 2. Runtime State (运行时状态) ---

class WorkflowState(BaseModel):
    """
    Engine 维护的全局状态总线。
    Annotated 字段用于 LangGraph 的状态合并 (Reducer)。
    """
    thread_id: str = Field(..., description="课题/会话ID，用于持久化和隔离")
    
    # 指令集 (Plan 也可以是 Managed 的，但通常是全量替换或 append，Phase 3 再细化)
    plan: Plan 
    
    # 上下文总线 (Context Bus)
    # 使用 merge_dict 策略
    context: Annotated[Dict[str, Any], merge_dict] = Field(default_factory=dict)
    
    # 运行时元数据 (Step Status)
    # 使用 merge_dict 策略
    step_status: Annotated[Dict[str, str], merge_dict] = Field(default_factory=dict)
    
    # 内核挂起标志 (覆盖策略，latest wins) -> 修正为 OR Reducer，任一节点请求中断即中断
    is_interrupted: Annotated[bool, operator.or_] = False
    
    # 错误追踪栈
    # 使用 append_list 策略
    error_trace: Annotated[List[Dict], append_list] = Field(default_factory=list)

    # 实时日志流 (Real-time Logs for Frontend)
    # 使用 append_list 策略，每个 Action 可以追加日志条目
    logs: Annotated[List[str], append_list] = Field(default_factory=list)

    # 图重构信号 (Graph Recompilation Signal)
    # 计数器模式 (Monotonic Counter)，避免 Boolean 无法 Reset 的问题
    # 每次动态扩展成功，rebuild_count += 1
    rebuild_count: Annotated[int, operator.add] = 0

    # 待处理的图扩展请求 (Pending Graph Extensions)
    # 解决并行节点同时扩展图时的 Race Condition
    # 使用自定义 Reducer 支持 RESET
    def extensions_reducer(current, update):
        if update == "__RESET__":
            return []
        return (current or []) + (update or [])

    pending_extensions: Annotated[List[Dict[str, Any]], extensions_reducer] = Field(default_factory=list)

# Note: SSE Event types are defined in core/events/event_relay.py
