# CMPUT 404 Part 3 Scope Tracker (Distribution)

Use this file as the source of truth for Part 3.
Rule: if a story is marked done, it must have node-to-node behavior (when relevant), tests, and docs.

## Team

- Ishaan Chandel
- Mohammed Al Robiay
- Ayub Ali
- Subhan Noor
- Divij Chawla

## Part 3 Guardrails

- Part 3 includes:
  - all prior stories still working in distributed mode where relevant
  - all stories marked `⧟ Part 3-5 only`
- Every teammate deploys same codebase to their own Heroku app + Postgres.
- Multi-author stories must work both local-local and local-remote.
- Keep API behavior compatible with the project spec.
- Keep commits small (under 2 hours), branch lifetime short, merge quickly to `dev`.

## Not In Part 3 Scope

- "Connect with at least 2 other groups" is primarily Part 4-5.
- Final polish/presentation requirements are primarily Part 5.

## Selected Part 3 User Stories (Actual Story Text From Spec)

Legend: `[ ]` not started, `[-]` in progress, `[x]` done


| ID    | User Story (exact from spec)                                                                                                                                              | Status | Done By        | Branch               |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ | -------------- | -------------------- |
| US-09 | As an author, I want my node to send my entries to my remote followers and friends, so that remote authors following me can see them.                                     | [x]    | Subhan Noor    | US-09-11-17-37-40-57 |
| US-11 | As an author, I want my node to re-send entries I've edited to everywhere they were already sent, so that people don't keep seeing the old version.                       | [x]    | Subhan Noor    | US-09-11-17-37-40-57 |
| US-17 | As an author, I want my node to re-send entries I've deleted to everyone they were already sent, so I know remote users don't keep seeing my deleted entries forever.     | [x]    | Subhan Noor    | US-09-11-17-37-40-57 |
| US-37 | As a node admin, I want to push images to users on other nodes, so that they are visible by users of other nodes.                                                         | [x]    | Subhan Noor    | US-09-11-17-37-40-57 |
| US-40 | As an author, I want to follow remote authors, so that I can see their entries.                                                                                           | [x]    | Subhan Noor    | US-09-11-17-37-40-57 |
| US-55 | As a node admin, I want to be able to connect to remote nodes by entering only the URL of the remote node, a username, and a password, so that I don't have to edit code. | [x]    | Divij Chawla   |                      |
| US-57 | As a node admin, I want to be able to add nodes to share with.                                                                                                            | [x]    | Subhan Noor    | US-09-11-17-37-40-57 |
| US-58 | As a node admin, I want to be able to remove nodes and stop sharing with them.                                                                                            | [x]    | Ayub Ali       |                      |
| US-59 | As a node admin, I can prevent nodes from connecting to my node if they don't have a valid username and password.                                                         | [x]    | Ayub Ali       |                      |
| US-60 | As a node admin, node to node connections can be authenticated with HTTP Basic Auth, so that I don't have to deal with tokens.                                            | [x]    | Ishaan Chandel |                      |
| US-61 | As a node admin, I can disable the node to node interfaces for connections that I no longer want, in case another node goes bad.                                          | [x]    | Ayub Ali       |                      |
| US-67 | As a node admin, I want the API objects (authors, entries, etc.) to be identified by their full URL, to prevent collisions with other node's numbering schemes.           | [x]    | Ishaan Chandel |                      |


## Part 3 Delivery Focus

- Finish the 12 `⧟ Part 3-5 only` stories above.
- Verify previously completed stories still work across nodes:
  - stream visibility
  - remote follows/friends
  - remote comments/likes/inbox
  - edit/delete propagation

## Definition of Done (Per Story)

- Works in Firefox.
- API behavior is test-covered for relevant local and remote paths.
- At least one documented request/response example for each touched endpoint.
- No new lint/style issues introduced.
- Story is demo-able to TA from UI and API without workaround.

## Required Living Docs for Part 3

- `README.md`
  - per-teammate deploy notes (Heroku app URLs + auth details)
  - local + deployed run/test commands
- `docs/api.md`
  - node-to-node endpoint behavior and payload examples
  - auth requirements and compatibility notes
- `docs/testing.md`
  - distributed test strategy
  - local-local and local-remote test cases

## Weekly Checkpoint (Copy/Paste in Team Chat)

- Stories done this week: `US-.., US-..`
- Stories in progress: `US-..`
- Blockers: `...`
- Stories missing tests: `US-..`
- Stories missing docs: `US-..`
- Candidate Part 3 submission commit hash: `...`

