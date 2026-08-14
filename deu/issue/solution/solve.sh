#!/bin/bash
set -e

APP_DIR="/app"
if [ ! -d "$APP_DIR" ]; then
    APP_DIR="$(pwd)/app"
fi

# Fix Bug 2: Backend document_processor.py cache key logic
cat << 'EOF' > "$APP_DIR/backend/document_processor.py"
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
        # FIX BUG 2: Include section_id in cache key
        cache_key = f"{doc_id}:{section_id}"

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
EOF

# Fix Bug 1: Frontend DocumentContext.jsx section state sync
cat << 'EOF' > "$APP_DIR/frontend/src/context/DocumentContext.jsx"
import React, { createContext, useContext, useState, useEffect, useRef } from 'react';

const DocumentContext = createContext();

export function DocumentProvider({ children }) {
  const [documents, setDocuments] = useState([]);
  const [activeDoc, setActiveDoc] = useState(null);
  const [selectedSectionId, setSelectedSectionId] = useState(null);
  const [activeContext, setActiveContext] = useState(null);
  
  const selectedSectionRef = useRef(selectedSectionId);

  useEffect(() => {
    fetch('http://localhost:8888/api/documents')
      .then((res) => res.json())
      .then((data) => {
        setDocuments(data);
        if (data.length > 0) {
          selectDocument(data[0].id, data);
        }
      })
      .catch((err) => console.error('Failed to load docs:', err));
  }, []);

  const selectDocument = (docId, docList = documents) => {
    const doc = docList.find((d) => d.id === docId);
    if (!doc) return;
    setActiveDoc(doc);

    if (doc.sections && doc.sections.length > 0) {
      const defaultSec = doc.sections[0].id;
      selectedSectionRef.current = defaultSec;
      setSelectedSectionId(defaultSec);
      fetchContext(doc.id, defaultSec);
    }
  };

  const fetchContext = (docId, sectionId) => {
    fetch(`http://localhost:8888/api/documents/${docId}/context/${sectionId}`)
      .then((res) => res.json())
      .then((data) => setActiveContext(data))
      .catch((err) => console.error('Failed to fetch context:', err));
  };

  const selectSection = (sectionId) => {
    selectedSectionRef.current = sectionId;
    setSelectedSectionId(sectionId);
    if (activeDoc) {
      fetchContext(activeDoc.id, sectionId);
    }
  };

  const sendChatMessage = async (query, targetSectionId = null) => {
    if (!activeDoc) return null;

    // FIX BUG 1: Always use ref or targetSectionId for non-stale state
    const secToUse = targetSectionId || selectedSectionRef.current || selectedSectionId;

    const res = await fetch('http://localhost:8888/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        doc_id: activeDoc.id,
        section_id: secToUse,
        query: query,
      }),
    });

    const data = await res.json();
    return data;
  };

  return (
    <DocumentContext.Provider
      value={{
        documents,
        activeDoc,
        selectedSectionId,
        activeContext,
        selectDocument,
        selectSection,
        sendChatMessage,
      }}
    >
      {children}
    </DocumentContext.Provider>
  );
}

export function useDocumentContext() {
  return useContext(DocumentContext);
}
EOF

# Fix Bug 3: Frontend ChatContext.jsx document history isolation
cat << 'EOF' > "$APP_DIR/frontend/src/context/ChatContext.jsx"
import React, { createContext, useContext, useState } from 'react';
import { useDocumentContext } from './DocumentContext';

const ChatContext = createContext();

export function ChatProvider({ children }) {
  const { activeDoc } = useDocumentContext();
  // FIX BUG 3: Map chat history by document ID
  const [chatHistories, setChatHistories] = useState({});

  const activeDocId = activeDoc?.id;
  const messages = activeDocId ? (chatHistories[activeDocId] || []) : [];

  const addMessage = (msg) => {
    if (!activeDocId) return;
    setChatHistories((prev) => ({
      ...prev,
      [activeDocId]: [...(prev[activeDocId] || []), msg],
    }));
  };

  const clearMessages = () => {
    if (!activeDocId) return;
    setChatHistories((prev) => ({
      ...prev,
      [activeDocId]: [],
    }));
  };

  return (
    <ChatContext.Provider
      value={{
        messages,
        addMessage,
        clearMessages,
      }}
    >
      {children}
    </ChatContext.Provider>
  );
}

export function useChatContext() {
  return useContext(ChatContext);
}
EOF

echo "All bugs successfully fixed!"
