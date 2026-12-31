# Requirements

One row for each current requirement. [system.md](system.md) applies everywhere.

## [Accounts and sign-in](sign-in.md)

| ID | In short | Priority | Status |
|---|---|---|---|
| FR-001 | let an account administrator create a user in Keycloak with a … | Must | Draft |
| FR-002 | require a user with a temporary password to set a new one before … | Must | Draft |
| FR-003 | send a visitor who is not logged in and opens a protected page to the … | Must | Draft |
| FR-004 | after a successful login, create a session in Redis and set a session … | Must | Draft |
| FR-005 | on logout, delete the session in Redis, clear the cookie and end the … | Must | Draft |
| NFR-001 | Security: Login uses the OpenID Connect authorization code flow with … | Must | Draft |
| NFR-002 | Security: No Keycloak token reaches the browser; tokens are kept in … | Must | Draft |
| NFR-003 | Security: The session cookie is HttpOnly and SameSite=Lax, and Secure … | Must | Draft |
| NFR-006 | Security: A session ends after 30 minutes without use, and after 8 … | Must | Draft |

## [Notes](notes.md)

| ID | In short | Priority | Status |
|---|---|---|---|
| FR-006 | let a user create a note with a title and content; the title is … | Must | Draft |
| FR-007 | list only the user's own notes, most recently updated first (order … | Must | Draft |
| FR-008 | let a user open one of their own notes. | Must | Draft |
| FR-009 | let a user change the title and content of their own note. | Must | Draft |
| FR-010 | delete a user's own note after they confirm (confirmation assumed). | Must | Draft |
| FR-011 | answer a request to read, change or delete another user's note with … | Must | Draft |

## [Usage overview](usage-overview.md)

| ID | In short | Priority | Status |
|---|---|---|---|
| FR-012 | show an admin each user who has at least one note, with that user's … | Must | Draft |
| FR-013 | show no note title or content in the admin view. | Must | Draft |
| FR-014 | refuse the admin view to a user without the `admin` role. | Must | Draft |

## [System-wide](system.md)

| ID | In short | Priority | Status |
|---|---|---|---|
| NFR-004 | Security: The backend checks the session and ownership on every … | Must | Draft |
| NFR-005 | Security: A request that changes data is refused when it is forged … | Must | Draft |
| NFR-007 | Security: No secret is committed to Git; secrets come from … | Must | Draft |
| NFR-008 | Maintainability: Domain and application code import nothing from … | Must | Draft |
| NFR-010 | Operability: `docker compose up` starts the whole application, with a … | Must | Draft |
| NFR-011 | Testability: Domain and application tests pass with no database, … | Must | Draft |
| NFR-012 | Reliability: Notes survive an application restart; losing Redis only … | Must | Draft |
| NFR-013 | Learnability: The repository explains the realm, client, roles, users … | Must | Draft |
