# Deployment rollback runbook

## When to roll back

Roll back immediately if, within 15 minutes of a release:

- the error rate on the API rises above 2%,
- p95 latency doubles compared to the previous hour,
- a health check fails on more than one instance.

Do not try to hotfix forward during an incident unless the rollback itself is impossible (for example, an irreversible database migration).

## How to roll back

1. Announce the rollback in the incident channel.
2. In the CI/CD pipeline, re-run the deployment of the last green release tag.
3. Confirm all instances report the previous version on `/health/version`.
4. Watch error rate and latency for 10 minutes.

## Database migrations

Migrations must be backward compatible for one release: add columns before code uses them, remove columns one release after code stops using them. This makes application rollback safe without touching the database.

If a migration was not backward compatible, restore from the pre-release snapshot only with approval from the on-call lead, because data written since the release will be lost.

## After the rollback

Open a post-incident ticket within 24 hours with timeline, impact, root cause, and follow-up actions.
