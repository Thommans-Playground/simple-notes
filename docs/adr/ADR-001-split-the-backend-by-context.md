---
id: ADR-001
uid: 01a2cad7-fb1b-7ac0-8e98-12cb336f898b
type: decision
title: Split the backend by context, then into domain, ports, application and adapters
status: accepted
tags: [architecture]
date: 2026-12-31
stage: design
decided_by: project owner
related: [UC-001, UC-002]
supersedes: []
superseded_by:
---

# ADR-001: Split the backend by context, then into domain, ports, application and adapters

## Problem

- Login and notes must be able to grow without their files mixing.
- A learner should see from the folders which part holds rules, which part names a need, and which part talks to
  a product.

## Our current implementation

Read on 2026-12-31: `backend/app/identity/` has `domain/` and `ports/`; `application/` is empty.
Before this decision the folders were `app/domain/` and `app/application/`, with the ports in one file.

## Gaps

| # | Gap |
|---|---|
| G1 | Layers at the top level put the files of every area side by side |
| G2 | One `ports.py` held two unrelated needs: checking logins and keeping sessions |

## Options, scored

Scores run in this order: fit to need, cost, reversibility, evidence, risk. Each is 1 to 5, and 5 is good. They are
the assistant's judgement. A 10% change in one weight does not change the winner.

| # | Option | Scores | Total | Why these scores |
|---|---|---|---|---|
| 1 | **Each context has `domain/`, `ports/`, `application/`, `adapters/`** | 5 4 4 4 5 | **442** | Shows every boundary; more folders to make |
| 2 | VBench's default: each context has `domain/`, `app/`, `ports.py`, `adapters/`, `api.py`, `public.py` | 4 4 4 4 5 | 419 | Same boundaries; ports are less visible to a learner |
| 3 | Layers at the top level (what we had) | 3 4 4 4 5 | 396 | Areas mix as the app grows |

## Proposed

```
backend/app/
  identity/   domain/  ports/  application/  adapters/
  notes/      domain/  ports/  application/  adapters/    (not built)
  main.py     wires adapters to ports
```

Imports point inwards: adapters, then application, then ports, then domain.

```mermaid
flowchart LR
  A["adapters"] --> B["application"] --> C["ports"] --> D["domain"]
  A --> C
```

This differs from VBench's default Python layout in three names: `application/` not `app/`, a `ports/` folder not
`ports.py`, and web routes under `adapters/api/` not `api.py`.

## What changes if this is accepted

- [Chapter 3](../codealongs/03-hexagonal.md) and [chapter 4](../codealongs/04-login.md) use these paths.
- `notes` follows the same layout from chapter 5.

## Trade-off

| Benefit | Cost |
|---|---|
| Each area can change on its own | More folders and `__init__.py` files for a small app |
| The folders show what may depend on what | Nothing checks it yet: a test or import-linter would |

## Rejected

- **VBench's default:** the same idea with less visible layers, and the project owner asked for four folders.
- **Layers at the top level:** login and notes would share folders.

## Skip when

The app has one area and will stay small: a flat layout is easier to read.

## Revisit when

- A third context appears, or `notes` needs more from `identity` than who is asking.

## Open

- May `notes` import `identity`'s `User` directly? VBench's default allows only a `public.py` facade between
  contexts. Decide in chapter 5.

## Related

- [UC-001](../usecases/UC-001-sign-in/UC-001.feature): the first use case built in this layout.
- [UC-002](../usecases/UC-002-admin/UC-002.feature): needs both identity and notes.
