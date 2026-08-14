The AI recipe generator web application located in `/app` has two critical bugs affecting backend database concurrency and frontend state management:

1. In `/app/backend/main.py`, the FastAPI backend encounters database thread-safety errors when handling concurrent requests to the recipe generation endpoint.
2. In `/app/frontend/src/App.jsx`, the React frontend allows rapid repeated button clicks without request cancellation or button disabling, leading to race conditions and stale state updates.

Identify and resolve the root causes in `/app/backend/main.py` and `/app/frontend/src/App.jsx`. Ensure that database sessions are properly scoped per request in `/app/backend/main.py`, and that `/app/frontend/src/App.jsx` cancels active pending requests using an `AbortController` while disabling the generate button during request execution.
