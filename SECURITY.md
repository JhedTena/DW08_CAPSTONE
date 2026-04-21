# Security Checklist

This document summarizes security measures in place and what you must do before production.

## Implemented in Code

- **Secrets**: No hardcoded passwords or API keys. Use `.env` for `SECRET_KEY`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `OPENROUTER_API_KEY`, etc. Production config validates required env vars.
- **Session cookies**: `HttpOnly`, `SameSite=Lax`; in production `Secure=True` (HTTPS only).
- **Security headers**: `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `X-XSS-Protection`, `Referrer-Policy`, and `Strict-Transport-Security` (when not in debug).
- **Authorization**: Notification “mark as read” API checks that the notification belongs to the current user (user_id/citizen_id).
- **Path traversal**: Backup download and photo/valid-ID delete helpers sanitize filenames and ensure resolved paths stay inside the intended directories.
- **CSRF**: Flask-WTF CSRF on forms; production session settings reduce risk.
- **Passwords**: Werkzeug hashing; reset/verification tokens via `secrets`.
- **Database**: Parameterized SQL where raw SQL is used; ORM elsewhere.

## Before Production

1. **Set in environment (e.g. `.env`), never commit**:
   - `SECRET_KEY` – long random string (e.g. `python -c "import secrets; print(secrets.token_hex(32))"`).
   - `DATABASE_URL` – production DB URL.
   - `BASE_URL` – public HTTPS URL (e.g. `https://yourdomain.gov.ph`).
   - `MAIL_USERNAME`, `MAIL_PASSWORD` (and optionally `MAIL_DEFAULT_SENDER`) for email.
   - `OPENROUTER_API_KEY` or `OPENAI_API_KEY` if using GPT.

2. **Use production config**: Run with `FLASK_CONFIG=ProductionConfig` (or equivalent) so `ProductionConfig` is loaded and validation runs.

3. **Keep `.env` out of version control**: `.gitignore` includes `.env`. Ensure it is never committed.

4. **HTTPS**: Serve the app behind HTTPS (e.g. Nginx/Apache with TLS). Do not run production over plain HTTP.

5. **Debug off**: In production, ensure `DEBUG=False` (default when using `ProductionConfig`).

6. **File uploads**: Upload dirs use `secure_filename`; consider adding max file size limits and strict allowlists for extensions if not already present.

7. **Audit**: Periodically review admin routes that use `request.form.get` / `request.args.get` without WTForms and add validation where needed.

## Reporting Issues

If you find a security issue, report it privately to the project maintainers; do not open a public issue for vulnerabilities.
