# """Show which models your key can use for embeddings.   python -m rag_service.list_models"""
# from agent.gemini_client import make_client

# for model in make_client().models.list():
#     actions = getattr(model, "supported_actions", None) or []
#     if "embedContent" in actions or "embed" in (model.name or "").lower():
#         print(model.name)
"""Show which models your key can use for embeddings.   python -m rag_service.list_models"""
from agent.gemini_client import make_client

# Keep the client in a variable. If it is only created inline, Python throws it away
# straight away and the connection is closed before the request is sent.
client = make_client()

found = False
for model in client.models.list():
    actions = getattr(model, "supported_actions", None) or []
    if "embedContent" in actions or "embed" in (model.name or "").lower():
        print(model.name)
        found = True
if not found:
    print("No embedding models listed. Check that your key is valid and try again.")