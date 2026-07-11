from fastapi import FastAPI

app = FastAPI(title="Jewelry Concierge Agent API")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
