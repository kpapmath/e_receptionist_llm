# 14 · Email results (future feature)

Build this only when the operator asks for it. The full design is in [the email results plan](../email-results-plan.md).

```text
Add "Email me this" so a guest can receive an answer (or the whole conversation) by email, sent
from the campsite address info@camplouisa.gr (or a dedicated guide@ mailbox).

- Settings section email: enabled false, smtp host/port (465 SSL or 587 STARTTLS), username,
  from address and name, optional BCC to the campsite, footer (reception phone, website), limits.
- The mailbox password is never in the repository, the config file or chat: the operator stores it
  with scripts/set_email_password.py (like set_admin_password.py) in a local file outside git.
- POST /api/email {response ids or conversation, guest address, language, consent}: validate the
  address, render a plain-text + HTML email from the cached replies (text, places, map links,
  sources) in the guest's language, send with smtplib in a background task.
- Abuse limits: a few emails per session and an hourly cap for the whole app.
- Privacy (GDPR): the address is used only for that email, not stored; masked in logs
  (k***@gmail.com); a short consent line in ten languages.
- Admin: on/off switch, "Send test email", results in the log view.
- Check SPF/DKIM for the sending domain with the hosting provider.
- Tests use a fake SMTP server; the suite never sends real email.
```
