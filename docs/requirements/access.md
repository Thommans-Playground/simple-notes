---
updated: 2026-12-31
status: draft
---

# Who may do what

Read with [context](context.md) and [system](system.md). Use cases are not written yet.

## Roles

| Role | Who holds it | How they get it | How the system knows | From |
|---|---|---|---|---|
| Guest | anyone not logged in | - | no session | REQ-003 |
| User | a person with an account | the account administrator creates it | the session | REQ-001 |
| Admin | a user with the `admin` role | granted in Keycloak (assumed) | the `admin` role from Keycloak | REQ-008 |

## What each role may do

| Action | Guest | User | Admin | Requirement |
|---|---|---|---|---|
| Create a note | - | own | own (assumed) | FR-006 |
| List and open notes | - | own | own | FR-007, FR-008 |
| Change a note | - | own | own | FR-009 |
| Delete a note | - | own | own | FR-010 |
| See note counts per user | - | - | all, counts only | FR-012, FR-013 |

## What "own" means

| Record | A User owns it when |
|---|---|
| Note | they created it |

## Refusals

- Not logged in: a page sends the visitor to Keycloak login; a call answers 401 (assumed).
- Another user's note: 404, the same as a note that does not exist (assumed).
- Admin view without the role: 403 (assumed).
- The backend checks every call. A hidden button is never the check.

## Open questions

- OPEN-001: values and behaviour marked assumed
