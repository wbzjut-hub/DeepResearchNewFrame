import os
import shutil
from pathlib import Path
from typing import Any, Optional
import datetime

# 默认存储根目录
STORAGE_ROOT = Path("storage").resolve()

class ArtifactStore:
    """
    资产存储层 (HDD for RAM).
    负责将大文本、文件等重资产写入本地文件系统，防止 Context 膨胀。
    """
    
    @staticmethod
    def initialize():
        """确保根目录存在"""
        STORAGE_ROOT.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def get_step_dir(thread_id: str, step_id: str) -> Path:
        """
        获取特定步骤的存储目录。
        格式: storage/{thread_id}/{step_id}/
        """
        # 注意: 如果支持多次 retry，可能需要用 {step_id}_{attempt}
        # 这里简化为 {step_id}，覆盖式写入或由 Engine 管理 attempt
        target_dir = STORAGE_ROOT / thread_id / step_id
        target_dir.mkdir(parents=True, exist_ok=True)
        return target_dir

    @classmethod
    def save_artifact(cls, thread_id: str, step_id: str, filename: str, content: str) -> str:
        """
        保存资产文件。
        Returns:
            file_uri (str): file:///abs/path/to/file
        """
        step_dir = cls.get_step_dir(thread_id, step_id)
        file_path = step_dir / filename
        
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
            
        print(f"[ArtifactStore] 已保存资产: {file_path}")
        return f"file://{file_path}"
    
    @classmethod
    def read_artifact(cls, file_uri: str) -> Optional[str]:
        """
        读取资产文件。
        Inputs:
            file_uri: file:///abs/path...
        """
        if not file_uri.startswith("file://"):
            return None
            
        path_str = file_uri.replace("file://", "")
        path = Path(path_str)
        
        if not path.exists():
            print(f"[ArtifactStore] 文件不存在: {path}")
            return None
            
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    @classmethod
    def cleanup_thread(cls, thread_id: str):
        """清除该会话的所有资产"""
        thread_dir = STORAGE_ROOT / thread_id
        if thread_dir.exists():
            shutil.rmtree(thread_dir)
