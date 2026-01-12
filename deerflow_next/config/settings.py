import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# Project Root
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Load .env explicitly
load_dotenv(PROJECT_ROOT / ".env")

class LLMConfig(BaseModel):
    base_url: str
    model: str
    api_key: str
    max_retries: int = 3

class Settings(BaseModel):
    """
    Global Settings
    """
    # 基础模型配置
    BasicModel: Optional[LLMConfig] = None
    
    # 智能体模型配置 (Master/Planner)
    SmartModel: Optional[LLMConfig] = None

    # 特性开关
    DEERFLOW_ENABLE_PARALLELISM: bool = Field(False, description="是否开启并发执行")
    ENABLE_STREAMING: bool = Field(True, description="是否开启 SSE 流式输出")
    
    _raw_config: Dict[str, Any] = {}

    def load(self):
        conf_path = PROJECT_ROOT / "conf.yaml"
        if not conf_path.exists():
            print(f"[Config] Warning: {conf_path} not found.")
            return

        try:
            with open(conf_path, "r", encoding="utf-8") as f:
                raw = yaml.safe_load(f) or {}
                self._raw_config = raw
                
                # Load Models
                if "BASIC_MODEL" in raw:
                    self.BasicModel = LLMConfig(**raw["BASIC_MODEL"])
                if "SMART_MODEL" in raw:
                    self.SmartModel = LLMConfig(**raw["SMART_MODEL"])
                
                # Load ENV Flags
                # Priority: ENV var > YAML > Default
                env_parallel = os.getenv("DEERFLOW_ENABLE_PARALLELISM")
                if env_parallel is not None:
                     self.DEERFLOW_ENABLE_PARALLELISM = (env_parallel.lower() == "true")
                elif "DEERFLOW_ENABLE_PARALLELISM" in raw:
                     self.DEERFLOW_ENABLE_PARALLELISM = raw["DEERFLOW_ENABLE_PARALLELISM"]

                env_streaming = os.getenv("ENABLE_STREAMING")
                if env_streaming is not None:
                    self.ENABLE_STREAMING = (env_streaming.lower() == "true")
                elif "ENABLE_STREAMING" in raw:
                    self.ENABLE_STREAMING = raw["ENABLE_STREAMING"]
                     
            # print(f"[Config] Loaded from {conf_path}")
        except Exception as e:
            print(f"[Config] Error loading {conf_path}: {e}")

    def get_llm_config(self) -> LLMConfig:
        return self.SmartModel or self.BasicModel

# Global Instance
settings = Settings()
settings.load()
