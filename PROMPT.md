# Comm System

Maintain this Django team request desk. comm_system/ owns settings and URL wiring. communications/ contains teams, memberships, requests and their activity. Django templates and the workspace stylesheet provide the responsive inbox, request forms, detail timeline, and team directory.

Users must belong to an active team to see its requests. Keep every read and write team-scoped. Requesters, assignees, and coordinators can edit; members can post updates. Keep assignment team-scoped as well. Lock a request during updates, reject stale revisions, and write activity in the same transaction as changes.

SQLite is the local default and PostgreSQL can be configured using environment variables. Runtime data, credentials, and demo passwords belong outside Git. Seed synthetic demo content only in debug mode. Update the migrations and README with workflow changes, and verify Django tests and responsive browser flows before release.

Keep Mohab Gabber's author credit and Email, LinkedIn, and GitHub links in the public-facing interface footer.
