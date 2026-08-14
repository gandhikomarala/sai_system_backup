import json
from pathlib import Path

DOCS_FILE = Path(__file__).parent / "data" / "documents.json"


class DocumentProcessor:
    def __init__(self):
        self.cache = {}
        self._load_documents()

    def _load_documents(self):
        with open(DOCS_FILE, "r", encoding="utf-8") as f:
            self.documents = {doc["id"]: doc for doc in json.load(f)}

    def get_documents(self):
        return list(self.documents.values())

    def get_document(self, doc_id: str):
        return self.documents.get(doc_id)

    def get_section_context(self, doc_id: str, section_id: str):
        # BUG 2: Caching key uses only doc_id, ignoring section_id!
        cache_key = f"{doc_id}"

        if cache_key in self.cache:
            return self.cache[cache_key]

        doc = self.documents.get(doc_id)
        if not doc:
            return None

        context_data = None
        for sec in doc.get("sections", []):
            if sec["id"] == section_id:
                context_data = {
                    "doc_id": doc_id,
                    "section_id": section_id,
                    "title": sec["title"],
                    "content": sec["content"],
                }
                break

        if context_data:
            self.cache[cache_key] = context_data

        return context_data
