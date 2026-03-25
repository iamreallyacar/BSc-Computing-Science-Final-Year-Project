# Backend Code Audit Summary - March 24, 2026

## 1. Architectural & Framework Alignment
- **FastAPI Dependency Injection**: Use `Depends(get_session)` in endpoint signatures instead of manual session management to ensure consistency and better testability.
- **Synchronous Bottlenecks**: Use `async def` for endpoints and transition to asynchronous LLM clients (like `httpx` or async SDKs) to prevent blocking the FastAPI thread pool during long-running operations.
- **N+1 Query Problem**: Optimize data fetching in `server.py` using `selectinload` or `joinedload` to retrieve related entities (like evaluations for answers) in a single database query.

## 2. Data Modeling & Validation
- **Multiple Model Pattern**: Implement the recommended SQLModel pattern of using separate `Base`, `Create`, and `Public` models for each entity to decouple database schema from API response structures.
- **ID Consistency**: Standardize ID generation across the project (currently using varying lengths of truncated UUIDs) to avoid potential collisions and improve predictability.

## 3. Security & Robustness
- **CORS Configuration**: Restrict `allow_origins` to specific, trusted frontend origins (e.g., `http://localhost:5173`) rather than using `["*"]`.
- **Structured LLM Output**: Replace brittle regex-based parsing in the `Evaluator` class with structured output techniques using Pydantic's `model_validate_json` or libraries like `instructor`.

## 4. Code Maintenance & Logic
- **Session Management**: Simplify logic in `evaluators.py` and `generators.py` by removing redundant `session.merge()` and `session.add()` calls for objects already within the current session's scope.
- **Granular Error Handling**: Refine exception handling in API endpoints to catch specific errors (e.g., `HTTPException`, `SQLAlchemyError`) instead of using broad `except Exception` blocks.
