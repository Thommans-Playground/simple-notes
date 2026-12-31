---
uid:
type: scope
status: draft
updated: 2026-12-31
---

# Scope

**The product:** a simple notes application, built to implement Keycloak and understand it.

**For:** the person building it, who wants to learn Keycloak; and the people given accounts to write notes.

## How mature it must be

| Asks for | Because |
|---|---|
| Small notes features, and a clear explanation of the Keycloak setup | the main point is learning (project owner) |

## First release

**Goal:** people with accounts can log in through Keycloak and manage their own notes.

**Done when:** the Must requirements hold on one local machine.

## In scope

- Accounts with temporary passwords, login and logout through Keycloak
- Create, read, update and delete of a person's own notes
- An admin view of note counts per user

## Out of scope

All assumed, not yet confirmed:

- Self-registration, sharing notes, attachments, search
- An account screen inside the application: accounts are made in the Keycloak admin console (this one is confirmed)
- Deployment beyond one local machine (running locally is confirmed)

## Known constraints

- Next.js, TypeScript and Tailwind CSS; FastAPI; PostgreSQL; Redis; Keycloak; hexagonal architecture (project owner)

## Not decided yet

- OPEN-001: values and behaviour marked assumed

## Asked

| Date | Asked | Recommended | Answer |
|---|---|---|---|
