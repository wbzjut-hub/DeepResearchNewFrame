from typing import List, Dict, Union, Optional, Tuple
import json
from deerflow_next.core.types import Plan, Step, ExtensionMeta

class GraphLoader:
    """
    动态图加载器 (Dynamic Graph Loader).
    负责解析新的子计划 (Sub-Plan) 并将其安全地合并到当前的执行图中。
    
    支持 ExtensionMeta 显式声明扩展模式。
    """

    @staticmethod
    def expand_graph(
        current_plan: Plan, 
        new_plan_data: Union[str, Dict, Plan], 
        parent_step_id: str,
        extension_meta: Optional[ExtensionMeta] = None
    ) -> Plan:
        """
        将新生成的 Plan 挂载到当前 Plan 中。
        
        Args:
            current_plan: 当前正在执行的 Plan。
            new_plan_data: 新的 Plan 数据 (JSON string, Dict, or Plan objects).
            parent_step_id: 产生此新 Plan 的 Step ID (父节点)。
            extension_meta: 可选的扩展元信息，用于显式声明叶子节点和汇聚点。
            
        Returns:
            updated_plan: 合并后的新 Plan。
        """
        # 1. 解析新 Plan 和 ExtensionMeta
        new_plan, parsed_meta = GraphLoader._parse_plan_with_meta(new_plan_data)
        
        # 优先使用传入的 extension_meta，否则使用解析出的
        meta = extension_meta or parsed_meta
        
        if not new_plan.steps:
            print(f"[GraphLoader] 新增 Plan 为空，跳过扩展。")
            return current_plan

        print(f"[GraphLoader] 正在扩展图... 新增步骤数: {len(new_plan.steps)} (From: {parent_step_id})")
        if meta:
            print(f"  - ExtensionMeta: type={meta.type}, leaves={meta.leaves}, merge_point={meta.merge_point}")

        # 2. 检查 ID 冲突 (ID Conflict Check)
        existing_ids = {s.id for s in current_plan.steps}
        for step in new_plan.steps:
            if step.id in existing_ids:
                raise ValueError(f"[GraphLoader] 步骤 ID 冲突: {step.id} 已存在于图中。")

        # 3. 自动连线 (Auto Wiring)
        for step in new_plan.steps:
            if not step.dependencies:
                step.dependencies = [parent_step_id]

        # 4. 确定叶子节点
        if meta and meta.leaves:
            # 显式声明模式：使用 ExtensionMeta 中的 leaves
            leaf_ids = meta.leaves
            print(f"  - 使用显式叶子节点: {leaf_ids}")
        else:
            # 隐式推断模式（向后兼容）
            dependencies_in_new_plan = set()
            for s in new_plan.steps:
                for dep in s.dependencies:
                    dependencies_in_new_plan.add(dep)
            leaf_ids = [s.id for s in new_plan.steps if s.id not in dependencies_in_new_plan]
            print(f"  - 推断叶子节点: {leaf_ids}")
        
        # 5. 确定汇聚节点
        merge_target = parent_step_id  # 默认汇聚到父节点的后继
        if meta and meta.merge_point:
            merge_target = meta.merge_point
            print(f"  - 使用显式汇聚点: {merge_target}")
        
        # 6. 依赖重定向 (Dependency Rewiring - Fan-In)
        if leaf_ids:
            print(f"  - 检测到动态子图叶子节点: {leaf_ids}")
            rewired_existing_steps = []
            for step in current_plan.steps:
                if step.dependencies and parent_step_id in step.dependencies:
                    print(f"  - 重定向依赖: {step.id} 从依赖 {parent_step_id} -> {leaf_ids}")
                    new_deps = [d for d in step.dependencies if d != parent_step_id]
                    new_deps.extend(leaf_ids)
                    
                    # Deduplicate dependencies to prevent edge explosion/frontend errors
                    new_deps = sorted(list(set(new_deps)))
                    
                    if hasattr(step, "model_copy"):
                        new_step = step.model_copy(update={"dependencies": new_deps})
                    else:
                        new_step = step.copy(update={"dependencies": new_deps})
                    rewired_existing_steps.append(new_step)
                else:
                    rewired_existing_steps.append(step)
            
            updated_steps = rewired_existing_steps + new_plan.steps
        else:
             updated_steps = current_plan.steps + new_plan.steps

        from deerflow_next.core.types import Plan # Import locally to avoid circle if needed
        updated_plan = Plan(steps=updated_steps, description=current_plan.description)
        
        return updated_plan

    @staticmethod
    def _parse_plan_with_meta(data: Union[str, Dict, Plan]) -> Tuple[Plan, Optional[ExtensionMeta]]:
        """
        解析 Plan 数据，同时提取 ExtensionMeta（如果存在）。
        
        支持的数据格式:
        1. Plan 对象
        2. JSON 字符串
        3. Dict 格式:
           - {"steps": [...]}  (标准 Plan)
           - {"steps": [...], "extension": {...}}  (带 ExtensionMeta)
           - [...]  (直接是 steps 列表)
           
        Returns:
            (Plan, ExtensionMeta or None)
        """
        extension_meta = None
        
        try:
            if isinstance(data, Plan):
                return data, None
            
            if isinstance(data, str):
                # 尝试解析 JSON 字符串
                cleaned_data = data.replace("```json", "").replace("```", "").strip()
                data_dict = json.loads(cleaned_data)
            else:
                data_dict = data
                
            # 兼容 data_dict 是 list 的情况 (直接是 steps)
            if isinstance(data_dict, list):
                steps = [Step(**s) for s in data_dict]
                return Plan(steps=steps), None
            
            # 提取 extension 字段（如果存在）
            if isinstance(data_dict, dict) and "extension" in data_dict:
                ext_data = data_dict.pop("extension")
                if ext_data:
                    extension_meta = ExtensionMeta(**ext_data)
            
            # 标准 Plan 结构
            # 处理可能的嵌套结构
            if "steps" in data_dict:
                plan = Plan(**data_dict)
            elif "output" in data_dict and isinstance(data_dict.get("output"), dict):
                # Role 返回 {"output": {"steps": [...]}} 格式
                output = data_dict["output"]
                if "steps" in output:
                    plan = Plan(**output)
                else:
                    plan = Plan(steps=[])
            else:
                plan = Plan(steps=[])
                
            return plan, extension_meta
            
        except Exception as e:
            raise ValueError(f"[GraphLoader] Plan 解析失败: {e}")
    
    @staticmethod
    def _parse_plan(data: Union[str, Dict, Plan]) -> Plan:
        """向后兼容的 Plan 解析方法"""
        plan, _ = GraphLoader._parse_plan_with_meta(data)
        return plan

