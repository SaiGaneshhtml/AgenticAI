from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from rq.job import Job

from ..client.rq_client import queue
from .worker import process_query

app = FastAPI()


class ChatRequest(BaseModel):
    query: str


@app.get("/")
async def root():
    return {"message": "server is running!"}


@app.post("/chat")
async def chat(request: ChatRequest):
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    job = queue.enqueue(process_query, request.query)
    return {
        "queue": queue.name,
        "job_id": job.id,
        "status": job.get_status(),
    }


@app.get("/chat/{job_id}")
async def get_chat_status(job_id: str):
    try:
        job = Job.fetch(job_id, connection=queue.connection)
    except Exception:
        raise HTTPException(status_code=404, detail="Job not found")

    response = {
        "queue": queue.name,
        "job_id": job.id,
        "status": job.get_status(),
    }

    if job.is_finished:
        response["result"] = job.result
    elif job.is_failed:
        response["error"] = str(job.exc_info)

    return response