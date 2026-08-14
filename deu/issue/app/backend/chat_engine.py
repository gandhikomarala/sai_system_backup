def generate_chat_response(query: str, context: dict | None) -> str:
    if not context:
        return f"Answer for '{query}': No active context provided."

    title = context.get("title", "Unknown Section")
    content = context.get("content", "")
    return f"Based on '{title}': {content} (Query answered: '{query}')"
