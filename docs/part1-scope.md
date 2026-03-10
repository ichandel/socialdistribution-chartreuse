# CMPUT 404 Part 1 Scope Tracker (Django, Team of 5)

Use this file as the source of truth for Part 1.  
Rule: if a story is marked done, it must have UI/API (when relevant), tests, and docs.

## Team

- Ishaan Chandel
- Mohammed Al Robiay
- Ayub Ali
- Subhan Noor
- Divij Chawla

## Part 1 Guardrails

- Target: complete at least 1/2 of user stories, excluding stories explicitly marked for later parts.
- Keep commits small (under 2 hours of work).
- Keep branch lifetime short; merge quickly into `dev`.
- Keep API compatible with the project spec shapes and endpoint behavior.
- For each story: working UI/API path, tests, docs, Firefox check.

## Not In Part 1 Scope

- Stories explicitly marked `⧟ Part 3-5 only` (for example: "As an author, I want to follow remote authors, so that I can see their entries.").
- Federation-heavy node-to-node integration work can be deferred until later parts.

## Selected Part 1 User Stories (Actual Story Text From Spec)

Legend: `[ ]` not started, `[-]` in progress, `[x]` done


| ID    | User Story (exact from spec)                                                                                                                                                                                | Status         | Done By            | Branch                          |
| ----- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------- | ------------------ | ------------------------------- |
| US-01 | As an author, I want a consistent identity per node, so that URLs to me/my entries are predictable and don't stop working.                                                                                  | [x]            | Mohammed Al Robiay | feature/authors-us01            |
| US-02 | As an author, I want to be able to use my web-browser to manage/author my entries, so I don't have to use a clunky API.                                                                                     | [x]            | Mohammed Al Robiay | feature/authors-us01            |
| US-03 | As an author, I want a "stream" which shows all the entries I should know about, so I don't have to switch between different pages.                                                                         | [x]            | Mohammed Al Robiay | feature/stream-us03-mainbase    |
| US-04 | As an author, I want my stream page to show me all the public entries my node knows about, so I can find new people to follow.                                                                              | [x]            | Mohammed Al Robiay | feature/stream-us03-mainbase    |
| US-05 | As an author, I want to be able to make my entries "public", so that everyone can see them.                                                                                                                 | [x]            | Mohammed Al Robiay | feature/stream-us03-mainbase    |
| US-06 | As an author, I want to be able to make my entries "unlisted," so that my followers see them, and anyone with the link can also see them.                                                                   | [x]            | Mohammed Al Robiay | feature/stream-us03-mainbase    |
| US-07 | As an author, I want to be able to make my entries "friends-only," so that I don't have to worry about people I don't know seeing them.                                                                     | [x]            | Mohammed Al Robiay | feature/stream-us03-mainbase    |
| US-08 | As an author, I want everyone to be able to see my public and unlisted entries, if they have a link to it.                                                                                                  | [X]            | Mohammed Al Robiay | dev                             |
| US-09 | As an author, I want to follow local authors, so that I can see their entries.                                                                                                                              | [x]            | Subhan Noor        | feature/follow-system-us09-us35 |
| US-10 | As an author, I want to know if I have "follow requests," so I can approve them.                                                                                                                            | [x]            | Subhan Noor        | feature/follow-system-us09-us35 |
| US-11 | As an author, I want to be able to approve or deny other authors following me, so that I don't get followed by people I don't like.                                                                         | [x]            | Subhan Noor        | feature/follow-system-us09-us35 |
| US-12 | As an author, I want to unfollow authors I am following, so that I don't have to see their entries anymore.                                                                                                 | [x]            | Subhan Noor        | feature/follow-system-us09-us35 |
| US-13 | As an author, I want to comment on entries that I can access, so I can make a witty reply.                                                                                                                  | [x]            | Ayub Ali           | feature/comments-likes          |
| US-14 | As an author, I want to like entries that I can access, so I can show my appreciation.                                                                                                                      | [x]            | Ayub Ali           | feature/comments-likes          |
| US-15 | As an author, I want to like comments that I can access, so I can show my appreciation.                                                                                                                     | [x]            | Ayub Ali           | feature/comments-likes          |
| US-16 | As a node admin, I want to host multiple authors on my node, so I can have a friendly online community.                                                                                                     | [x]            | Subhan Noor        |                                 |
| US-17 | As an author, I want a public page with my profile information, so that I can link people to it.                                                                                                            | [x]            | Mohammed Al Robiay | dev                             |
| US-18 | As an author, I want to be able to edit my profile: name, description, picture, and GitHub.                                                                                                                 | [x]            | Mohammed Al Robiay | dev                             |
| US-19 | As an author, I want to be able to use my web browser to manage my profile, so I don't have to use a clunky API.                                                                                            | [x]            | Mohammed Al Robiay | dev                             |
| US-20 | As an author, I want to make entries, so I can share my thoughts and pictures with other local authors.                                                                                                     | [x]            | Mohammed Al Robiay | dev                             |
| US-21 | As an author, I want to edit my entries locally, so that I'm not stuck with a typo on a popular entry.                                                                                                      | [x]            | Mohammed Al Robiay | dev                             |
| US-22 | As an author, I want to delete my own entries locally, so I can remove entries that are out of date or made by mistake.                                                                                     | [x]            | Mohammed Al Robiay | dev                             |
| US-23 | As an author, I want my "stream" page to be sorted with the most recent entries first.                                                                                                                      | [x]            | Mohammed Al Robiay | dev                             |
| US-24 | As an author, I want my stream page to show me the most recent version of an entry if it has been edited.                                                                                                   | [x]            | Mohammed Al Robiay | dev                             |
| US-25 | As an author, I want my stream page to not show me entries that have been deleted.                                                                                                                          | [x]            | Mohammed Al Robiay | dev                             |
| US-26 | As an author, I should be able to browse the public entries of everyone, so that I can see what's going on beyond authors I follow.                                                                         | [x]            | Mohammed Al Robiay | dev                             |
| US-27 | As an author, other authors cannot modify my entries, so that I don't get impersonated.                                                                                                                     | [x]            | Mohammed Al Robiay | dev                             |
| US-28 | As an author, entries I create should always be visible to me until they are deleted, so I can find them to edit them or review them or get the link or whatever I want to do with them.                    | [x]            | Mohammed Al Robiay | dev                             |
| US-29 | As an author, I don't anyone who isn't a friend to be able to see my friends-only entries and images, so I can feel safe about writing.                                                                     | [x]            | Ishaan Chandel     | dev                             |
| US-30 | As an author, I want anyone following me to see my unlisted and public entries in their stream.                                                                                                             | [x]            | Ishaan Chandel     | dev                             |
| US-31 | As an author, I want my friends to see my friends-only, unlisted, and public entries in their stream.                                                                                                       | [Divij Chawla] |                    |                                 |
| US-32 | As an author, I want everyone to see my public entries in their stream.                                                                                                                                     | [x]            | Mohammed Al Robiay | dev                             |
| US-33 | As an author, my node will know about my followers, who I am following, and my friends, so that I don't have to keep track of it myself.                                                                    | [Divij Chawla] |                    |                                 |
| US-34 | As an author, if I am following another author, and they are following me (only after both follow requests are approved), I want us to be considered friends, so that they can see my friends-only entries. | [x]            | Subhan Noor        | feature/follow-system-us09-us35 |
| US-35 | As an author, I want to unfriend other authors by unfollowing them, so that they can no longer see my friends-only entries.                                                                                 | [x]            | Subhan Noor        | feature/follow-system-us09-us35 |


## Definition of Done (Per Story)

- Behavior works in Firefox.
- API behavior is test-covered for all relevant methods.
- At least one example request and response is documented for each endpoint touched.
- No new lint/style issues introduced.
- Story demo can be shown to TA from UI and API without workaround.

## Required Living Docs for Part 1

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
- Candidate Part 1 submission commit hash: `...`

