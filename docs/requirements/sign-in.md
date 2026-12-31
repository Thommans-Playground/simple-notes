# Accounts and sign-in

Lets people get an account, log in and log out.

## Functional requirements

| ID | The system shall … | Priority | Status | From |
|---|---|---|---|---|
| FR-001 | let an account administrator create a user in Keycloak with a temporary password. | Must | Draft | REQ-001 |
| FR-002 | require a user with a temporary password to set a new one before reaching the application. | Must | Draft | REQ-002 |
| FR-003 | send a visitor who is not logged in and opens a protected page to the Keycloak login page. | Must | Draft | REQ-003 |
| FR-004 | after a successful login, create a session in Redis and set a session cookie. | Must | Draft | REQ-003 |
| FR-005 | on logout, delete the session in Redis, clear the cookie and end the Keycloak session. | Must | Draft | REQ-003 |

## Non-functional requirements

| ID | Quality | Fit criterion | How to check | Priority | Status | From |
|---|---|---|---|---|---|---|
| NFR-001 | Security | Login uses the OpenID Connect authorization code flow with PKCE; the application never receives or stores a password. | Inspect the login requests and the database | Must | Draft | REQ-003 |
| NFR-002 | Security | No Keycloak token reaches the browser; tokens are kept in Redis. | Inspect browser traffic and storage | Must | Draft | REQ-003 |
| NFR-003 | Security | The session cookie is HttpOnly and SameSite=Lax, and Secure wherever HTTPS is used. | Inspect the Set-Cookie header | Must | Draft | REQ-003 |
| NFR-006 | Security | A session ends after 30 minutes without use, and after 8 hours at most (assumed). | Test with shortened limits | Must | Draft | REQ-003 |

## Requests

### REQ-001: Create accounts with temporary passwords

Asked by the project owner, 2026-12-31. From the kickoff conversation.

> Create accounts with temporary passwords.

**Story:** As an account administrator, I want to create an account with a temporary password, so that a person can start using the application.

### REQ-002: Replace the temporary password at first login

Asked by the project owner, 2026-12-31. From the kickoff conversation.

> Replace the temporary password at first login.

**Story:** As a new user, I want to replace my temporary password at first login, so that only I know my password.

### REQ-003: Log in and log out

Asked by the project owner, 2026-12-31. From the kickoff conversation.

> Log in and log out.

**Story:** As a user, I want to log in and log out, so that my notes stay private.
