from fastapi import FastAPI

app = FastAPI(
    title="DocVault API",
    description="Secure document sharing and permission management",
    version="1.0.0"
)

@app.get("/")
async def root():
    return {
        "message": "Welcome to DocVault API",
        "status": "running"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy"}