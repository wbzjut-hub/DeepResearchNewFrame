"""
ServiceRegistry - 服务注册中心

负责将抽象的 route_key (如 'researcher') 映射到具体的执行实体。
支持自动发现机制和手动注册。
"""

from typing import Dict, Optional, Any, List
from pydantic import BaseModel
import os
import importlib
import inspect


class RoleConfig(BaseModel):
    """
    已注册角色的配置 (Configuration for a registered role).
    """
    name: str
    description: str
    endpoint_url: Optional[str] = None  # 远程 (Sidecar)
    role_instance: Optional[Any] = None  # 本地 Role 实例


class ServiceRegistry:
    """
    服务注册中心 (Service Registry)
    
    支持两种模式:
    1. 自动发现: 扫描 roles 目录中的所有 Role 类
    2. 手动注册: 通过 register() 方法显式注册
    """
    _registry: Dict[str, RoleConfig] = {}
    _initialized: bool = False

    @classmethod
    def register(cls, role_type: str, config: RoleConfig):
        """手动注册角色"""
        cls._registry[role_type] = config
        print(f"[Registry] Registered role: {role_type} -> {config.name}")

    @classmethod
    def get(cls, role_type: str) -> Optional[RoleConfig]:
        """获取已注册的角色配置"""
        return cls._registry.get(role_type)
    
    @classmethod
    def get_all(cls) -> Dict[str, RoleConfig]:
        """获取所有已注册角色"""
        return cls._registry.copy()
    
    @classmethod
    def get_role_names(cls) -> List[str]:
        """获取所有已注册角色名称"""
        return list(cls._registry.keys())

    @classmethod
    def initialize_defaults(cls):
        """
        自动发现并加载 roles 目录中的所有角色
        
        扫描策略:
        1. 遍历 deerflow_next/roles/ 下的所有子目录
        2. 尝试加载 role.py 模块
        3. 查找继承自 BaseRole 的类并实例化
        4. 自动注册
        """
        if cls._initialized:
            return
            
        from deerflow_next.sdk.role_base import BaseRole
        
        # 获取 roles 目录路径
        roles_base = os.path.dirname(__file__)
        roles_dir = os.path.abspath(os.path.join(roles_base, '..', '..', 'roles'))
        
        if not os.path.exists(roles_dir):
            print(f"[Registry] Warning: Roles directory not found: {roles_dir}")
            return
            
        # 扫描 roles 目录
        discovered_roles = []
        
        for entry in os.listdir(roles_dir):
            entry_path = os.path.join(roles_dir, entry)
            
            # 跳过非目录和特殊目录
            if not os.path.isdir(entry_path):
                continue
            if entry.startswith('_') or entry.startswith('.'):
                continue
            if entry == '__pycache__':
                continue
                
            # 检查是否存在 role.py
            role_file = os.path.join(entry_path, 'role.py')
            if not os.path.exists(role_file):
                continue
                
            discovered_roles.append(entry)
        
        print(f"[Registry] Auto-discovery found roles: {discovered_roles}")
        
        # 加载发现的角色
        for role_key in discovered_roles:
            try:
                module_path = f"deerflow_next.roles.{role_key}.role"
                module = importlib.import_module(module_path)
                
                role_instance = None
                role_class = None
                
                # Strategy 1: 查找已导出的实例 (e.g. 'researcher_role')
                instance_name = f"{role_key}_role"
                if hasattr(module, instance_name):
                    role_instance = getattr(module, instance_name)
                
                # Strategy 2: 查找 BaseRole 子类并实例化
                if not role_instance:
                    for name, obj in inspect.getmembers(module):
                        if (isinstance(obj, type) 
                            and issubclass(obj, BaseRole) 
                            and obj != BaseRole
                            and not name.startswith('_')):
                            role_class = obj
                            break
                    
                    if role_class:
                        role_instance = role_class()
                
                if role_instance:
                    # 使用 Role 的 name 属性作为注册键（如果不同于目录名）
                    register_key = role_instance.name or role_key
                    
                    cls.register(register_key, RoleConfig(
                        name=role_instance.name,
                        description=role_instance.description or "",
                        role_instance=role_instance
                    ))
                else:
                    print(f"[Registry] Warning: No valid role found in {module_path}")
                    
            except ImportError as e:
                print(f"[Registry] Error importing role '{role_key}': {e}")
            except Exception as e:
                print(f"[Registry] Error loading role '{role_key}': {e}")
        
        cls._initialized = True
        print(f"[Registry] Initialization complete. {len(cls._registry)} roles registered.")
    
    @classmethod
    def reset(cls):
        """重置注册表（用于测试）"""
        cls._registry.clear()
        cls._initialized = False
