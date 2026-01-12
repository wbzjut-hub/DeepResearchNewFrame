"""
Workflow Router: 工作流控制面路由模块

职责：
1. 提供 /run, /state, /structure, /resume 等控制接口
2. 从 main.py 剥离业务逻辑
3. 通过 get_graph_engine() 获取单例引擎
"""

from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Body
from pydantic import BaseModel

from deerflow_next.core.types import WorkflowState, Plan, Step
from deerflow_next.core.engine.graph_engine import get_graph_engine
# from deerflow_next.core.engine.registry import ServiceRegistry # Used implicitly by engine

router = APIRouter(prefix="/api", tags=["workflow"])

# --- API Models ---

class RunRequest(BaseModel):
    thread_id: str
    plan: Dict[str, Any] # Plan JSON
    context: Dict[str, Any] = {}

class InterceptRequest(BaseModel):
    context_updates: Optional[Dict[str, Any]] = None
    step_status_updates: Optional[Dict[str, str]] = None
    rebuild_plan: Optional[Dict[str, Any]] = None

# --- Endpoints ---

@router.post("/run")
async def run_workflow(req: RunRequest):
    """
    提交并运行新任务。
    """
    try:
        engine = get_graph_engine()
        
        # 1. 构造初始状态
        if "steps" in req.plan:
             steps = [Step(**s) for s in req.plan["steps"]]
             plan_obj = Plan(steps=steps, description=req.plan.get("description"))
        else:
             raise ValueError("Invalid Plan format")
        
        initial_state = WorkflowState(
            thread_id=req.thread_id,
            plan=plan_obj,
            context=req.context
        )
        
        # 2. 异步启动 (Fire-and-Forget 模式)
        print(f"[API] 接收任务: {req.thread_id}")
        config = {"configurable": {"thread_id": req.thread_id}}
        
        async def run_in_background():
            try:
                await engine.run_until_complete(initial_state, config=config)
                print(f"[API Background] 任务 {req.thread_id} 执行完毕。")
            except Exception as e:
                import traceback
                traceback.print_exc()
                print(f"[API Background] 任务 {req.thread_id} 失败: {e}")
        
        import asyncio
        asyncio.create_task(run_in_background())
        
        return {
            "status": "started",
            "thread_id": req.thread_id,
            "message": "工作流已在后台启动，请通过 /state 和 /structure 接口轮询进度。"
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/thread/{thread_id}/state")
async def get_thread_state(thread_id: str):
    """
    获取当前状态快照。
    """
    try:
        engine = get_graph_engine()
        graph, snapshot = await engine.load_state(thread_id)
        if not snapshot:
            return {"error": "Thread not found or state corrupted"}
        
        return {
            "values": snapshot.values,
            "next": snapshot.next,
            "created_at": snapshot.created_at
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/thread/{thread_id}/structure")
async def get_thread_structure(thread_id: str):
    """
    获取当前 DAG 结构 (静态 + 动态)。
    """
    try:
        engine = get_graph_engine()
        graph, snapshot = await engine.load_state(thread_id)
        if not graph:
            return {"error": "Thread not found"}
        
        state = snapshot.values
        if isinstance(state, dict):
            plan_data = state.get("plan", {})
        else:
            plan_data = state.plan
        
        if hasattr(plan_data, 'model_dump'):
            plan_dict = plan_data.model_dump()
        elif isinstance(plan_data, dict):
            plan_dict = plan_data
        else:
            plan_dict = {"steps": [], "description": "Unknown Plan Format"}
        
        return {"plan": plan_dict}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/thread/{thread_id}/resume")
async def resume_thread(thread_id: str, payload: Dict[str, Any] = Body({})):
    """
    恢复执行 (Resume).
    """
    try:
        engine = get_graph_engine()
        graph, snapshot = await engine.load_state(thread_id)
        if not graph:
            raise HTTPException(status_code=404, detail="Thread not found")
            
        print(f"[API] Resuming thread {thread_id}...")
        
        current_state_vals = snapshot.values
        if isinstance(current_state_vals, dict):
            current_state = WorkflowState(**current_state_vals)
        else:
            current_state = current_state_vals
            
        config = {"configurable": {"thread_id": thread_id}}
        
        final_state = await engine.run_until_complete(current_state, config=config)
        
        return {
            "status": "completed" if not final_state.is_interrupted else "suspended",
            "thread_id": thread_id,
            "step_status": final_state.step_status
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
