# Discussion media stored in PostgreSQL

New Discussion attachments (PNG, JPG/JPEG, PDF and ZIP) are stored as PostgreSQL `BYTEA` data.
The existing `DiscussionPost.attachment` FileField is retained only for backward compatibility
with older posts; new uploads do not write to the backend filesystem.

## Limits and access

- Maximum upload size: 10 MiB (10 * 1024 * 1024 bytes), enforced by Django and the existing React UI.
- One attachment per top-level Discussion post, matching the existing UI.
- Attachments are served through an authenticated API endpoint.
- Course enrolment and private-group membership checks are applied before returning file bytes.
- PNG, JPEG and PDF files are served inline; ZIP files are downloaded.

## Apply the database migration

Run these commands from `backend/` using the same environment variables / `.env` configuration
that points Django at the intended PostgreSQL database:

```bash
python manage.py showmigrations courses
python manage.py migrate courses 0012_discussionpost_postgres_attachments
```

Confirm `0012_discussionpost_postgres_attachments` is marked `[X]`:

```bash
python manage.py showmigrations courses
```

Then deploy the updated Django backend and React frontend code. If you cannot deploy the backend
yourself, the person who controls the hosting deployment must deploy this code; a database
migration alone does not change the running application.

## Verification

```bash
python manage.py test courses.tests.DiscussionMultiUserAccessTests
```

Upload a PNG, PDF and ZIP file (each no larger than 10 MiB), refresh Discussion, and open each
attachment. Confirm an enrolled student can access the class post and only members can access
private-group attachments.

## Operational note

Binary attachments increase PostgreSQL database size and are included in normal database backups.
Keep the 10 MiB limit, monitor database growth, and ensure backups are enabled. This change stores
new discussion media in PostgreSQL; it does not automatically import old files from the previous
filesystem storage into the new binary columns.
