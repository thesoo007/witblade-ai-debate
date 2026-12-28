"""启动脚本：python run.py  （默认 http://127.0.0.1:8000）

支持环境变量：
- HOST / PORT     监听地址
- MOCK=1          离线 mock 模式（不调用真实 API）
"""
from __future__ import annotations

import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        reload=False,
    )
