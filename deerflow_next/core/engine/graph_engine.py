import asyncio
from typing import Dict, Any, List, Optional, TYPE_CHECKING
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.base import BaseCheckpointSaver

from deerflow_next.core.types import WorkflowState, Step, Plan
from deerflow_next.core.engine.registry import ServiceRegistry
from deerflow_next.core.engine.mapper import apply_input_mapping, apply_output_mapping
from deerflow_next.config import settings
from deerflow_next.core.engine.graph_loader import GraphLoader
from deerflow_next.core.events.event_relay import get_event_relay, EventType, StatusPayload
from deerflow_next.core.events.role_event_emitter import create_role_emitter
from langgraph.errors import NodeInterrupt

if TYPE_CHECKING:
    from deerflow_next.sdk import BaseGraph


class GraphEngine:
    """
    分布式任务图虚拟机 (Distributed Task-Graph VM)
    内核 v5.0。支持 BaseGraph 抽象层。
    
    特性:
    - 支持 BaseGraph 实例 (新架构)
    - 向后兼容 Plan-Only 模式 (旧架构)
    - 支持 ExpansionMode 条件裂变
    """
    def __init__(
        self, 
        checkpointer: BaseCheckpointSaver = None,
        graph: Optional["BaseGraph"] = None
    ):
        self.checkpointer = checkpointer
        self.graph = graph  # 可选的 BaseGraph 实例

    async def run_until_complete(self, initial_state: WorkflowState, config: Dict = None):
        """
        运行引擎直到完结。包含 Recompilation Loop 逻辑。
        
        如果设置了 self.graph (BaseGraph 实例)，会调用其生命周期钩子。
        """
        current_state = initial_state
        recursion_limit = 10  # 防止无限递归生成
        loop_count = 0
        last_rebuild_count = initial_state.rebuild_count
        next_input_delta = {} # Delta specific for next iteration (e.g. RESET signals)

        # Ensure inner recursion limit is high enough
        config = config or {}
        if "recursion_limit" not in config:
            config["recursion_limit"] = 100
        
        # === BaseGraph 生命周期钩子: on_before_run ===
        if self.graph:
            current_state = self.graph.on_before_run(current_state)
            print(f"[Engine] Using BaseGraph: {self.graph.name}")

        while loop_count < recursion_limit:
            loop_count += 1
            print(f"=== [Engine] Loop {loop_count}: 构建并执行图 ===")
            
            # 1. 构建图
            graph = self.build_graph(current_state)
            
            # 2. 执行图
            # 注意: 如果图被中断 (pause_after), ainvoke 会返回中断前的状态
            # Loop 1 使用 initial_state 初始化。
            # Loop > 1 使用 next_input_delta，触发新的一轮调度。
            input_state = current_state if loop_count == 1 else next_input_delta
            
            final_snapshot = await graph.ainvoke(input_state, config=config)
            
            # 3. 检查重构信号
            current_rebuild_count = 0
            if isinstance(final_snapshot, dict):
                current_rebuild_count = final_snapshot.get("rebuild_count", 0)
                current_state_dict = final_snapshot
                current_state = WorkflowState(**current_state_dict)
            else:
                current_rebuild_count = final_snapshot.rebuild_count
                current_state = final_snapshot
                
            # Delta Check: If count increased, we need to rebuild
            should_continue = False
            if current_rebuild_count > last_rebuild_count:
                should_continue = True
                print(f"[Engine] 检测到重构信号 (Count: {last_rebuild_count} -> {current_rebuild_count})。准备重建图...")
                
                # ... (existing pending extensions logic) ...
                # 3.5 处理 Pending Extensions (Serial Application)
                pending_exts = current_state_dict.get("pending_extensions", []) if isinstance(final_snapshot, dict) else getattr(final_snapshot, "pending_extensions", [])
                
                if pending_exts and len(pending_exts) > 0:
                    print(f"[Engine] 处理并发图扩展请求: {len(pending_exts)} 个...")
                    current_plan = current_state.plan
                    
                    for ext in pending_exts:
                        parent_id = ext.get("parent_id")
                        plan_data = ext.get("plan_data")
                        try:
                            current_plan = GraphLoader.expand_graph(
                                current_plan, plan_data, parent_step_id=parent_id
                            )
                        except Exception as e:
                            print(f"[Engine] 应用扩展失败 (Parent: {parent_id}): {e}")
                    
                    # 更新 State 中的 Plan
                    current_state.plan = current_plan
                    
                    # 记录 Last Rebuild Count
                    last_rebuild_count = current_rebuild_count
                
                # 为下一轮准备 Input Delta (Loop > 1)
                # 我们必须显式重置 pending_extensions，否则它们还会留在那里
                # CRITICAL: 必须将更新后的 Plan 传入下一轮 Input，否则从 Checkpoint 加载的使得是旧 Plan
                next_input_delta = {
                    "pending_extensions": "__RESET__",
                    "plan": current_state.plan
                }
            else:
                next_input_delta = {}
            
            # Check if we need to continue the loop (Rebuild happened)
            if should_continue:
                # Reset interruption (if any) and continue
                if hasattr(current_state, "model_copy"):
                     current_state = current_state.model_copy(update={"is_interrupted": False})
                elif isinstance(current_state, dict):
                     current_state["is_interrupted"] = False
                continue
            
            # 增加了完成度检查 (Completion Check)
            # 即使没有发生重构 (should_continue=False)，如果还有步骤没跑完（比如只是停在了 Breakpoint），
            # 我们也必须继续循环，让 LangGraph Resume 执行。
            is_complete = False
            if isinstance(current_state, WorkflowState):
                total = len(current_state.plan.steps)
                done = len([k for k,v in current_state.step_status.items() if v == "success"])
                if done >= total:
                    is_complete = True
                else:
                    print(f"[Engine] 任务未完成 ({done}/{total})，继续执行 (Resume)...")
            
            if is_complete:
                print(f"[Engine] 执行完毕 (Loop {loop_count})。")
                
                # Debug Check
                if isinstance(current_state, WorkflowState):
                     total = len(current_state.plan.steps)
                     done = len([k for k,v in current_state.step_status.items() if v == "success"])
                     print(f"[Engine DEBUG] Final Status: {done}/{total} steps completed.")

                # === BaseGraph 生命周期钩子: on_after_run ===
                if self.graph:
                    current_state = self.graph.on_after_run(current_state)
                
                # 发送完成事件
                relay = get_event_relay()
                thread_id = getattr(current_state, "thread_id", None) or current_state.get("thread_id") or "unknown"
                await relay.emit_complete(thread_id)
                return current_state
            
            # If not complete and not inconsistent, we continue loop (Resume)
            continue

                
        print(f"[Engine] 达到最大重构次数限制 ({recursion_limit})。停止。")
        return current_state

    async def load_state(self, thread_id: str) -> Any:
        """
        从 Checkpoint 加载状态并重建图对象。
        用于 API 获取状态或 Resume。
        Returns:
            (graph, snapshot)
        """
        if not self.checkpointer:
            raise ValueError("Checkpointer not initialized")
            
        config = {"configurable": {"thread_id": thread_id}}
        checkpoint = self.checkpointer.get(config)
        
        if not checkpoint:
            # Only log occasionally to reduce spam
            return None, None
            
        values = checkpoint.get("channel_values", {})
        
        try:
            state = WorkflowState(**values)
        except Exception as e:
            print(f"[Engine] State reconstruction error: {e}")
            return None, None
            
        # Rebuild Graph (quiet mode for polling)
        try:
            graph = self.build_graph(state, verbose=False)
        except Exception as e:
             print(f"[Engine] Build Graph error: {e}")
             raise e
        
        # Get actual snapshot object
        snapshot = await graph.aget_state(config)
        
        return graph, snapshot

    def build_graph(self, initial_state: WorkflowState, verbose: bool = True):
        """
        根据 State 中的 Plan 构建动态 LangGraph。
        每次 resume 时都可能重新构建（如果 Plan 发生了改变）。
        
        Args:
            initial_state: The current workflow state
            verbose: If True, print debug logs. False during polling to reduce log spam.
        """
        workflow = StateGraph(WorkflowState)
        plan = initial_state.plan
        
        if verbose:
            print(f"[Engine DEBUG] build_graph called. Plan has {len(plan.steps)} steps:")
            for step in plan.steps:
                print(f"  - Step {step.id} ({step.role_type}): deps={step.dependencies}")
        
        # 1. 注册节点 (Register Nodes)
        for step in plan.steps:
            # 使用闭包绑定 step_id
            node_func = self._create_node_func(step)
            workflow.add_node(step.id, node_func)

        # 2. 注册连线 (Register Edges)
        if verbose:
            print(f"[Engine DEBUG] Registering edges...")
        for step in plan.steps:
            if not step.dependencies:
                if verbose:
                    print(f"  - Entry point: {step.id}")
                workflow.set_entry_point(step.id)
            for dep_id in step.dependencies:
                if verbose:
                    print(f"  - Edge: {dep_id} -> {step.id}")
                workflow.add_edge(dep_id, step.id)
        
        # 3. 收集断点配置 (Collect Breakpoints)
        # Fix: Only interrupt if the step is NOT already completed. 
        # This allows Fast-Forwarding through completed steps during Resume loops.
        # CRITICAL: Also interrupt after is_graph_extension nodes to allow graph rebuild!
        interrupt_nodes = [
            step.id for step in plan.steps 
            if (step.pause_after or step.is_graph_extension) and initial_state.step_status.get(step.id) != "success"
        ]
        if interrupt_nodes and verbose:
            print(f"[Engine] 已配置中断点 (Breakpoints): {interrupt_nodes}")
        
        return workflow.compile(
            checkpointer=self.checkpointer,
            interrupt_after=interrupt_nodes
        )

    def _create_node_func(self, step: Step):
        """工厂函数：为每个 Step 生成标准的执行函数。"""
        
        async def execute_node(state: WorkflowState) -> Dict[str, Any]:
            step_id = step.id
            thread_id = state.thread_id or "unknown"
            relay = get_event_relay()
            
            # 0. 幂等检查
            if state.step_status.get(step_id) == "success":
                print(f"[Engine] 节点 {step_id} 已完成，跳过执行。")
                return {}
            
            print(f"[Engine] 开始执行节点: {step_id} ({step.role_type})")
            await self._emit_status(relay, thread_id, step, StatusPayload.START)
            
            # 1. 获取 Role
            role_config = ServiceRegistry.get(step.role_type)
            if not role_config:
                return self._handle_failure(state, step, f"找不到角色类型: {step.role_type}")
            
            # 2. 输入映射
            try:
                role_inputs = self._prepare_inputs(state, step)
            except Exception as e:
                return self._handle_failure(state, step, f"变量映射失败: {e}")
            
            # 3. 执行 Role
            try:
                result = await self._execute_role(role_config, role_inputs, thread_id, step)
                print(f"[Engine] {step_id} 执行成功。")
                await self._emit_status(relay, thread_id, step, StatusPayload.FINISH, data=result)
            except Exception as e:
                await self._emit_status(relay, thread_id, step, StatusPayload.ERROR)
                return self._handle_failure(state, step, f"Role 执行异常: {e}")
            
            # 4. 输出映射 + 图扩展
            new_context = apply_output_mapping(state.context, step.output_mapping, result) if result else state.context
            new_plan, rebuild_delta = self._try_graph_expansion(state, step, result)
            
            # 5. 构建返回状态
            return self._build_result_state(state, step, new_context, new_plan, rebuild_delta)
        
        return execute_node
    
    # ============ 私有辅助方法 ============
    
    async def _emit_status(self, relay, thread_id: str, step: Step, status: StatusPayload, data: dict = None):
        """发送状态事件"""
        await relay.emit_status(
            thread_id=thread_id,
            step_id=step.id,
            step_name=step.id,
            role=step.role_type,
            status=status,
            data=data
        )
    
    def _prepare_inputs(self, state: WorkflowState, step: Step) -> Dict[str, Any]:
        """准备 Role 输入参数"""
        print(f"[Engine DEBUG] Preparing inputs for step {step.id}. input_mapping = {step.input_mapping}")
        state_dict = state.model_dump()
        role_inputs = apply_input_mapping(state_dict, step.input_mapping)
        role_inputs["_meta"] = {"thread_id": state.thread_id, "step_id": step.id}
        return role_inputs
    
    async def _execute_role(self, role_config, role_inputs: Dict, thread_id: str, step: Step) -> Dict:
        """执行 Role 并返回结果"""
        if role_config.role_instance:
            emitter = create_role_emitter(
                thread_id=thread_id,
                step_id=step.id,
                step_name=step.id,
                role=step.role_type
            )
            return await role_config.role_instance.react(inputs=role_inputs, event_emitter=emitter)
        else:
            # TODO: Sidecar 远程调用
            print(f"[Engine] 远程调用尚未实现: {role_config.endpoint_url}")
            return {"output": "Remote Mock Result"}
    
    def _try_graph_expansion(self, state: WorkflowState, step: Step, result: Dict) -> tuple:
        """
        尝试动态图扩展。
        
        如果设置了 BaseGraph，会使用 get_expansion_mode() 判断扩展模式。
        
        Returns: (plan_data, rebuild_delta)
        """
        if not (step.is_graph_extension and result):
            return None, 0
        
        # === 使用 BaseGraph 的 ExpansionMode ===
        if self.graph:
            from deerflow_next.sdk import ExpansionMode
            mode = self.graph.get_expansion_mode(step.id, result)
            
            if mode == ExpansionMode.NONE:
                print(f"[Engine] 节点 {step.id} 不扩展 (ExpansionMode.NONE)")
                return None, 0
            
            print(f"[Engine] 节点 {step.id} 扩展模式: {mode}")
            
            # 调用 BaseGraph 的回调获取节点完成通知
            self.graph.on_node_complete(step.id, result)
        
        # 提取 plan_data
        if isinstance(result, dict):
            plan_data = result.get("output")
            # Fallback: Check if result itself contains steps (Direct Mapping)
            if not plan_data and "steps" in result:
                plan_data = result
        else:
            plan_data = result

        if not plan_data:
            return None, 0
        
        print(f"[Engine] 节点 {step.id} 触发图扩展 (Pending Extension)...")
        # 返回原始数据，由 Engine 主循环串行处理
        return plan_data, 1
    
    def _build_result_state(self, state: WorkflowState, step: Step, new_context: Dict, 
                            new_plan, rebuild_delta: int) -> Dict[str, Any]:
        """构建节点执行后的返回状态"""
        new_step_status = state.step_status.copy()
        new_step_status[step.id] = "success"
        
        is_interrupted = state.is_interrupted
        if step.pause_after:
            print(f"[Engine] 触发断点 (Breakpoint): {step.id}。内核将挂起。")
            is_interrupted = True
        
        result = {
            "context": new_context,
            "step_status": new_step_status,
            "is_interrupted": is_interrupted,
            "rebuild_count": rebuild_delta
        }
        
        if rebuild_delta > 0 and new_plan: # Here new_plan is actually plan_data
            # Log pending extension
            result["pending_extensions"] = [{"parent_id": step.id, "plan_data": new_plan}]
        
        return result

    def _handle_failure(self, state: WorkflowState, step: Step, error_msg: str) -> Dict[str, Any]:
        """
        统一错误处理：分支防火墙逻辑 (Branch Firewall).
        """
        print(f"[Engine] 节点 {step.id} 失败: {error_msg}")
        
        new_step_status = state.step_status.copy()
        
        if step.continue_on_failure:
            print(f"[Engine] 分支防火墙生效: 标记为 FAILED_SKIPPED，继续执行后续分支。")
            new_step_status[step.id] = "failed_skipped"
            # 即使失败，也返回当前状态，不抛出异常，让图继续流转到下一节点
            return {
                "step_status": new_step_status,
                "error_trace": state.error_trace + [{"step_id": step.id, "error": error_msg}]
            }
        else:
            print(f"[Engine] 严格模式: 抛出异常，熔断工作流。")
            new_step_status[step.id] = "failed_stop"
            # 抛出异常，LangGraph 会捕获并停止
            raise RuntimeError(f"Workflow Halted at {step.id}: {error_msg}")


# --- Singleton Pattern ---
_engine_instance = None

def get_graph_engine() -> GraphEngine:
    """获取全局图引擎实例"""
    global _engine_instance
    if _engine_instance is None:
        from langgraph.checkpoint.memory import MemorySaver
        # 默认使用内存 Checkpointer
        # TODO: 支持 Redis/Postgres Checkpointer 配置
        _engine_instance = GraphEngine(checkpointer=MemorySaver())
    return _engine_instance
