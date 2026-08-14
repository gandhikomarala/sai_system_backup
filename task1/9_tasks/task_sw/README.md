# Full-Stack AI Recipe Generator Bug

## Difficulty Rationale
This task requires the agent to diagnose issues across both a React frontend and a FastAPI backend. The agent must edit the source code in both places and then run the application to verify the fix and populate the database.

## Verification Approach
A separate verifier inspects the SQLite database (`/app/recipes.db`) to ensure a recipe was successfully saved, and statically checks `/app/frontend/src/App.jsx` to ensure the button `disabled` attribute fix was applied.
