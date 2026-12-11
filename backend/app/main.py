from fastapi import FastAPI

app = FastAPI(
    title="PromptLens API",
    description="AI Product Evaluation Platform",
    version="1.0.0"
)

@app.get("/")
def root():
    return {
        "message": "Welcome to PromptLens!"
    }
