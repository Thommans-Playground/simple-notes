from fastapi import FastAPI

app = FastAPI(title="Simple Notes")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
