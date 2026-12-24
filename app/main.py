import math
import os
import socket

from fastapi import FastAPI, Header, HTTPException

VERSION = "1.0"

# Settings come from environment variables
APP_MESSAGE = os.getenv("APP_MESSAGE", "Hello from my local machine")
API_KEY = os.getenv("API_KEY", "local-test-key")

app = FastAPI(title="Kubernetes Autoscaling API")


@app.get("/")
def home():
    return {
        "message": APP_MESSAGE,
        "version": VERSION,
        "served_by": socket.gethostname(),
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/load")
def load():
    # Heavy calculation to use CPU, so that autoscaling can be tested
    total = 0.0
    for number in range(1_000_000):
        total += math.sqrt(number)
    return {"result": round(total), "served_by": socket.gethostname()}


@app.get("/secure")
def secure(x_api_key: str = Header(default="")):
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return {"message": "Access granted"}