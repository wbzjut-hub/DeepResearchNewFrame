from typing import Dict, Any, Optional
from jsonpath_ng import parse

# --- Variable Mapping Utility (变量映射引擎) ---

def apply_input_mapping(context: Dict[str, Any], mapping: Dict[str, str]) -> Dict[str, Any]:
    """
    输入:
      context: 全局共享内存 (WorkflowState.context)
      mapping: 映射规则 { "role_param": "$.context.json_path" }
    
    返回:
      准备传给 Role 执行的参数字典。
    """
    inputs = {}
    if not mapping:
        return inputs
        
    for param_name, json_path_str in mapping.items():
        # Heuristic: Only treat as JSONPath if it starts with '$'
        if not json_path_str.startswith("$"):
            inputs[param_name] = json_path_str
            continue
            
        try:
            jsonpath_expr = parse(json_path_str)
            matches = jsonpath_expr.find(context)
            if matches:
                 # Feature: Multi-match extraction (Wildcard Support)
                 if len(matches) > 1 or "*" in json_path_str:
                     extracted = [m.value for m in matches]
                     inputs[param_name] = extracted
                 else:
                     inputs[param_name] = matches[0].value
            else:
                inputs[param_name] = None
                
        except Exception as e:
            print(f"[Mapper] 解析输入路径出错 '{json_path_str}': {e}")
            inputs[param_name] = None
    
    print(f"[Mapper DEBUG] Input Mapping Result: {list(inputs.keys())}")
    return inputs

def apply_output_mapping(context: Dict[str, Any], mapping: Dict[str, str], role_result: Any) -> Dict[str, Any]:
    """
    根据 output_mapping 将 Role 的执行结果回写到 Context。
    
    输入:
      context: 全局上下文
      mapping: { "$.context.target_path": "result_field" }
      role_result: Role 返回的字典
      
    返回:
      更新后的 Context
    """
    import copy
    updated_context = copy.deepcopy(context)  # Deep copy to avoid mutation issues
    
    for target_path, source_field in mapping.items():
        # 1. 提取源数据 (Value Extraction)
        value_to_set = None
        if isinstance(role_result, dict):
             value_to_set = role_result.get(source_field)
        else:
             # 如果结果是标量，且 source_field 指定为 "output" (约定)
             value_to_set = role_result

        # 2. 注入目标位置 (Target Injection)
        # 去除 "$.context." 前缀
        clean_path = target_path.replace("$.", "").replace("context.", "")
        
        # 3. 创建嵌套字典结构 (Create Nested Structure)
        # 把 "chapters.3-1.content" 或 "chapters['3-1'].content" 解析为 keys list
        
        # Parse brackets to dots: ['key'] -> .key
        normalized_path = clean_path.replace("['", ".").replace("']", "").replace('["', ".").replace('"]', "")
        
        parts = [p for p in normalized_path.split(".") if p]
        
        current = updated_context
        for i, part in enumerate(parts[:-1]):  # 除最后一个 key 外
            if part not in current:
                current[part] = {}
            elif not isinstance(current[part], dict):
                # 如果已存在但不是字典，覆盖为字典
                current[part] = {}
            current = current[part]
        
        # 设置最终值
        final_key = parts[-1]
        print(f"[Mapper DEBUG] Setting context value: Path={parts} Key={final_key} Value={str(value_to_set)[:50]}...")
        current[final_key] = value_to_set
        
    return updated_context

