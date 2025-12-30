#!/usr/bin/env python3

import os
import sys
from pathlib import Path

# Add current directory to Python path
sys.path.insert(0, str(Path(__file__).parent))

# Very simple imports
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# Create simple app
app = FastAPI(title="PCB Routing AI Agent")

# Add CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"message": "PCB Routing AI Agent", "status": "running"}

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.post("/api/v1/test")
def test():
    return {"message": "Backend connected!", "status": "success"}

if __name__ == "__main__":
    print("Starting simple server...")
    try:
        uvicorn.run(
            "simple_working_server:app",
            host="127.0.0.1", 
            port=3010, 
            reload=False,
            log_level="info"
        )
    except Exception as e:
        print(f"Error: {e}")
        # Try different port
        uvicorn.run(
            "simple_working_server:app",
            host="127.0.0.1", 
            port=3011, 
            reload=False,
            log_level="info"
        )