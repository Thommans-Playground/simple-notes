---
updated: 2026-12-31
status: draft
---

# System-wide requirements

Qualities every feature must meet. Technology choices are constraints in [context](context.md).

| ID | Quality | Fit criterion | How to check | Priority | Why, and who asked | Status |
|---|---|---|---|---|---|---|
| NFR-004 | Security | The backend checks the session and ownership on every request. | Call each endpoint without a session and as another user | Must | CTX-004 | Draft |
| NFR-005 | Security | A request that changes data is refused when it is forged from another site (assumed). | Send a cross-site request | Must | assumed | Draft |
| NFR-007 | Security | No secret is committed to Git; secrets come from environment variables (assumed). | Scan the repository | Must | assumed | Draft |
| NFR-008 | Maintainability | Domain and application code import nothing from FastAPI, the database, Redis or Keycloak; they reach them through ports. | Check imports | Must | CTX-005 | Draft |
| NFR-010 | Operability | `docker compose up` starts the whole application, with a configured Keycloak realm (realm assumed). | Run it on a clean checkout | Must | CTX-001 | Draft |
| NFR-011 | Testability | Domain and application tests pass with no database, Redis or Keycloak running (assumed). | Run them with the services stopped | Must | assumed | Draft |
| NFR-012 | Reliability | Notes survive an application restart; losing Redis only forces users to log in again (assumed). | Restart, and clear Redis | Must | assumed | Draft |
| NFR-013 | Learnability | The repository explains the realm, client, roles, users and login flow step by step (assumed). | Follow it on a clean checkout | Must | project goal | Draft |
