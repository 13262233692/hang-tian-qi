from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.routes import router

app = FastAPI(
    title="航天器柔性薄膜帆太阳光压仿真系统",
    description="OrbitPropagator - 太阳光压对柔性薄膜帆的非线性形变和姿态干扰仿真",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.get("/")
async def root():
    return {"status": "running", "service": "航天器柔性薄膜帆太阳光压仿真系统"}
