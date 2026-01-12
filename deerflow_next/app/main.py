from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from deerflow_next.core.engine.registry import ServiceRegistry
from deerflow_next.core.infrastructure.storage import ArtifactStore

# Disable verbose uvicorn access logs
logging.getLogger("uvicorn.access").setLevel(logging.WARNING)

# --- 生命周期 (Lifecycle) ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    print("[System] 初始化系统...")
    ServiceRegistry.initialize_defaults()
    ArtifactStore.initialize()
    yield
    print("[System] 系统关闭。")

app = FastAPI(title="DeerFlow-Next Control Plane (v4.3)", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- 注册路由模块 ---
# 1. 数据流平面 (SSE Streaming)
from deerflow_next.app.stream_router import router as stream_router
app.include_router(stream_router)

# 2. 控制流平面 (Workflow Control)
from deerflow_next.app.workflow_router import router as workflow_router
app.include_router(workflow_router)

# 3. 管理台 API (Admin Console)
from deerflow_next.app.admin_router import router as admin_router
app.include_router(admin_router)

@app.get("/health")
def health():
    return {"status": "ok", "version": "4.3.0"}

if __name__ == "__main__":
    import uvicorn
    import os
    
    # 允许通过环境变量覆盖端口，默认 8000
    port = int(os.getenv("PORT", 8000))
    host = os.getenv("HOST", "0.0.0.0")
    
    print(f"[System] Starting DeerFlow-Next on {host}:{port}")
    uvicorn.run("deerflow_next.app.main:app", host=host, port=port, reload=True)

