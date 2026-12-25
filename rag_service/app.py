from rag_service.api import create_app
from rag_service.pipeline import build_pipeline


def get_app():
    return create_app(build_pipeline("gemini"))
