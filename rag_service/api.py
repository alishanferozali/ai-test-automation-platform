"""The web API (FastAPI). Start it with:
    uvicorn rag_service.app:get_app --factory --port 8000
then open http://127.0.0.1:8000/docs to try it in the browser.
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator
import logging

logger = logging.getLogger("uvicorn.error")
class AskRequest(BaseModel):
    question: str = Field(max_length=500)
    k: int = Field(default=5, ge=1, le=10)

    @field_validator("question")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("question must have at least 3 characters")
        return value


class Source(BaseModel):
    doc: str
    chunk_id: str
    score: float
    snippet: str


class AskResponse(BaseModel):
    answer: str
    refused: bool
    sources: list


def create_app(pipeline) -> FastAPI:
    app = FastAPI(title="Swag Labs support assistant (RAG)")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/ask", response_model=AskResponse)
    def ask(request: AskRequest):
        try:
            result = pipeline.answer(request.question, request.k)
        except Exception:  # never leak internal details to the caller
            logger.exception("The /ask pipeline failed")
            raise HTTPException(status_code=502, detail="The answer service failed. Try again later.")
        sources = [
            Source(doc=h.chunk.doc, chunk_id=h.chunk.id, score=round(h.score, 4), snippet=h.chunk.text[:120])
            for h in result.hits
        ]
        return AskResponse(answer=result.text, refused=result.refused, sources=sources)

    return app
