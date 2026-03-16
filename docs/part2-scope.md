# CMPUT 404 Part 2 Scope Tracker (Centralized Implementation)

Use this file as the source of truth for Part 2.  
Rule: if a story is marked done, it must have UI/API (when relevant), tests, and docs.

## Team

- Ishaan Chandel
- Mohammed Al Robiay
- Ayub Ali
- Subhan Noor
- Divij Chawla

## Part 2 Guardrails

- Target: complete all user stories not marked for later parts.
- Address TA feedback from Part 1 while closing remaining stories.
- Keep commits small (under 2 hours of work).
- Keep branch lifetime short; merge quickly into `dev`.
- For each story: working UI/API path, tests, docs, Firefox check.
- Keep API compatible with the project spec shapes and endpoint behavior.
- Keep repository clean (no built/downloaded artifacts such as `venv`, `node_modules`, or bundled output).

## Not In Part 2 Scope

- Stories explicitly marked `⧟ Part 3-5 only` (for example: "As an author, I want to follow remote authors, so that I can see their entries.").
- Federation-heavy node-to-node integration work can be deferred until later parts.

## Selected Part 2 User Stories (Actual Story Text From Spec)

Legend: `[ ]` not started, `[-]` in progress, `[x]` done


| ID    | User Story (exact from spec)                                                                                                                                                              | Status | Done By        | Branch |
| ----- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ | -------------- | ------ |
| US-04 | As an author, I want to my (new, public) GitHub activity to be automatically turned into public entries, so everyone can see my GitHub activity too.                                      | [x]    | Subhan Noor    |US-04/05|
| US-05 | As an author, I want my profile page to show my public entries (most recent first), so they can decide if they want to follow me.                                                         | [x]    | Subhan Noor    |US-04/05|
| US-15 | As an author, entries I create that are in CommonMark can link to images, so that I can illustrate my entries.                                                                            | [x]    | Subhan Noor    |US-15   |
| US-34 | As an author, I don't want anyone except the node admin to see my deleted entries.                                                                                                        | [x]    | Ishaan Chandel |  dev  |
| US-36 | As a reader, I can get a link to a public or unlisted entry, so I can send it to my friends over email, discord, slack, etc.                                                              | [-]    | Subhan Noor    |        |
| US-46 | As an author, my node will know about my followers, who I am following, and my friends, so that I don't have to keep track of it myself.                                                  | [-]    | Divij Chawla   |        |
| US-50 | As an author, when someone sends me a public entry I want to see the likes, so I can tell if it's good or not.                                                                            | [-]    | Subhan Noor    |        |
| US-51 | As an author, comments on my friends-only entries are visible only to my friends and the comment's author.                                                                                | [-]    | Subhan Noor    |        |
| US-52 | As a node admin, images can be hosted on my node, so that my users can use them in their CommonMark entries.                                                                              | [-]    | Ishaan Chandel |        |
| US-53 | As a node admin, I want to be able to add, modify, and delete authors, to fix problems or remove unwanted users.                                                                          | [x]    | Ishaan Chandel |   feature/us53-us54-author-moderation     |
| US-54 | As a node admin, I want to be able to allow users to sign-up but require my approval to complete sign-up and use my node, so that I can prevent unwanted users and spambots.              | [-]    | Ishaan Chandel |        |
| US-56 | As a node admin, I want a RESTful interface for most operations, so that I can connect to other nodes and allow my users to use alternate clients other than the web frontend.            | [x]    | Ayub Ali       |  dev   |
| US-62 | As a node admin, I want everything to be stored in a well-indexed relational database, so that my website is snappy, and I can write SQL to fix things if I need to, make backups, etc... | [x]    | Ayub Ali       |  dev   |
| US-63 | As a node admin, I don't want arrays to be stored in database fields, so that my node won't get slower over time.                                                                         | [x]    | Ayub Ali       |  dev   |
| US-64 | As a node admin, I don't want to have separate frontend and backend web servers, so I don't have to manage two web servers/services.                                                      | [x]    | Ayub Ali       |  dev   |
| US-65 | As a node admin, I want deleted entries stay in the database and only be removed from the UI and API, so I can see what was deleted.                                                      | [x]    | Ishaan Chandel |  dev  |
| US-66 | As a node admin, I want my node's UI to only communicate with my nodes web server, so I can prevent XSS.                                                                                  | [x]    | Ayub Ali       |  dev   |


## Definition of Done (Per Story)

- Behavior works in Firefox.
- API behavior is test-covered for all relevant methods.
- At least one example request and response is documented for each endpoint touched.
- No new lint/style issues introduced.
- Story demo can be shown to TA from UI and API without workaround.

## Required Living Docs for Part 2

- `README.md`
  - local setup
  - run commands
  - test commands
  - team collaboration notes
- `docs/api.md`
  - endpoint purpose (why/when/how)
  - request/response fields, types, example values
  - pagination notes where relevant
- `docs/testing.md`
  - test strategy
  - what stories/endpoints are covered
  - how to run tests

## Weekly Checkpoint (Copy/Paste in Team Chat)

- Stories done this week: `US-.., US-..`
- Stories in progress: `US-..`
- Blockers: `...`
- Stories missing tests: `US-..`
- Stories missing docs: `US-..`
- Candidate Part 2 submission commit hash: `...`

