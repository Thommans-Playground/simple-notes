---
updated: 2026-12-31
status: draft
---

# System context

## Purpose

A notes application for learning Keycloak. Keycloak authenticates people; the application decides what they may do.

## Scope and boundary

```mermaid
flowchart LR
  U["User"]
  A["Admin"]
  M["Account administrator"]
  subgraph S["Simple Notes (what we build)"]
    N["Notes"]
    O["Note counts"]
  end
  K["Keycloak"]
  U -- "manages own notes" --> N
  A -- "views counts" --> O
  M -- "creates accounts" --> K
  S -- "needs login and roles" --> K
```

- **In scope and out of scope:** as the [scope](../project/scope.md) agrees.
- **External systems:** Keycloak. PostgreSQL and Redis are parts of the system.

## Actors and devices

| Who or what | Kind | Crosses the boundary | Use cases |
|---|---|---|---|
| User | person | logs in, writes and reads own notes | |
| Admin | person | reads note counts per user | |
| Account administrator | person | creates accounts in Keycloak | |
| Keycloak | external system | login results, identity and roles in | |

## Operating environment

| ID | Statement | Stage | Source | Status |
|---|---|---|---|---|
| CTX-001 | The application runs on one local machine with Docker Compose. | all | project owner | checked |

## Constraints

| ID | Statement | Stage | Source | Status |
|---|---|---|---|---|
| CTX-002 | The frontend is Next.js with TypeScript and Tailwind CSS; the backend is Python with FastAPI. | all | [scope](../project/scope.md) | checked |
| CTX-003 | Data is in PostgreSQL; sessions and session tokens are in Redis. | all | [scope](../project/scope.md) | checked |
| CTX-004 | Keycloak handles authentication; the application handles authorisation. | all | [scope](../project/scope.md) | checked |
| CTX-005 | The architecture is hexagonal. | all | [scope](../project/scope.md) | checked |

## Assumptions and dependencies

| ID | Statement | Stage | Source | Status |
|---|---|---|---|---|

## Asked

| Date | Asked | Recommended | Answer |
|---|---|---|---|
| 2026-12-31 | Who creates accounts? | administrator, in the Keycloak console | accepted → FR-001 |
| 2026-12-31 | Change the temporary password at first login? | yes | accepted → FR-002 |
| 2026-12-31 | Who sees which notes, and are there roles? | own notes only, plus an admin role | accepted → FR-007, FR-014 |
| 2026-12-31 | Who runs login and holds the session? | FastAPI; tokens stay in Redis | accepted → NFR-002 |
| 2026-12-31 | Where does it run? | locally with Docker Compose | accepted → CTX-001 |
| 2026-12-31 | What may an admin do? | list notes' titles and owners | changed: see users and number of notes → FR-012, FR-013 |
| 2026-12-31 | Are people who never logged in listed? | only those who logged in | changed: only people who have notes → FR-012 |

## Open questions

- OPEN-001: values and behaviour marked assumed
