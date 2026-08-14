# Debug a Context-Aware Chat Interface (React & Python)

You are tasked with diagnosing and fixing state management and context retrieval bugs in a full-stack context-aware chat application located in `/app`.

## Application Overview

The application consists of:
- **Backend (`/app/backend`)**: A Python FastAPI server providing endpoints for loading documents, extracting section context, and generating chat responses.
- **Frontend (`/app/frontend`)**: A React application (built with Vite) containing a Document Viewer, Sidebar navigation, and an AI Chat Panel.

## Reported Issues

Users have reported three critical bugs in the application:

1. **Section Context Stale State in React UI**:
   When users select a new section/chapter in the Document Viewer and immediately send a message, the chat panel frequently sends the *previous* section's context to the backend instead of the newly selected section.

2. **Backend Context Cache Key Defect**:
   The backend's context processor (`/app/backend/document_processor.py`) caches extracted document context. However, when requesting context for different sections within the same document, the backend returns the first cached section's context for all subsequent sections of that document.

3. **Multi-Document Chat State & History Leakage**:
   When switching between different documents in the sidebar (`/app/frontend/src/context/ChatContext.jsx`), the chat history and active context indicator fail to isolate per-document state. Chat messages from Document A leak into Document B, displaying stale context tags.

## Requirements

1. Fix the frontend section state synchronization in `/app/frontend/src/context/DocumentContext.jsx` so that chat queries sent immediately after section switching always incorporate the newly selected section's context.
2. Fix the backend context caching logic in `/app/backend/document_processor.py` to ensure section IDs are included in cache keys so each section retrieves its unique context.
3. Fix the chat history management in `/app/frontend/src/context/ChatContext.jsx` so chat messages and context metadata are keyed and isolated per document.
4. Ensure both the FastAPI backend and React frontend run cleanly and pass all automated verification tests.
