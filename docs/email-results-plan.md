# Plan: email the guide's results to the guest

Status: proposal, not built yet.

The guest presses a button and receives the guide's answer by email, sent from the camp's
address **info@camplouisa.gr**. The app sends it through the camp's own mail server (SMTP), the
same way an email program does. That needs no extra service or new software library, and the
emails are more likely to reach the inbox than spam.

## What the guest sees

1. Each answer gets an **"✉ Email me this"** button. An "Email my whole plan" option can be
   added too.
2. The guest types their email address (the kiosk already has an on-screen keyboard), ticks a
   consent box, and presses **Send**.
3. They receive a tidy email in their own language, from
   **Camping Louisa Guide &lt;info@camplouisa.gr&gt;**. It contains:
   - the answer text
   - the Google Maps direction links
   - the photo and source links
   - the camp's contact details at the bottom

   Replies to the email go to info@camplouisa.gr.

## What will be built

| Part | Where | What it does |
|---|---|---|
| Settings | `config/settings.yaml`, new `email:` section | Mail server, port, sender name, on/off switch |
| Password | local file outside git, set with a new `scripts/set_email_password.py` (like `set_admin_password.py`) | The mailbox password, never in the config, the repository or the logs |
| Sending | `platania_guide/mailer.py` | Uses Python's built-in email tools. Sends a plain-text and an HTML version, with a time limit and retries. If the internet is down, it shows "couldn't send, please try again" and never freezes the screen |
| Safe content | new `POST /api/email` endpoint | Takes the answer's id and the guest's address. The server builds the email from its own stored copy of the answer, as the "▶ Listen" button does, so nobody can use the kiosk to send arbitrary text |
| Abuse limits | the endpoint | A few emails per session and an hourly cap for the whole app, so the kiosk can't be used to spam people. Optional copy (BCC) to info@ |
| Privacy (GDPR) | the endpoint and the page | The address is used only to send that one email. It is not stored, and it is hidden in the logs (e.g. `k***@gmail.com`). A short consent line in all 10 languages |
| Admin panel | the existing admin dialog | "Email sending: on/off", a "Send test email" button, and send results in the log view |
| Interface | `web/app.js`, `web/index.html`, `web/ui-i18n.js` | The button, the address form and the messages, in all 10 languages |
| Tests | `tests/test_email.py` | Use a fake mail server, so the test suite never sends real email |

Example settings (the values are filled in once the mail server details are known):

```yaml
email:
  enabled: false
  smtp_host: ""          # from Nextgen, see below
  smtp_port: 465         # 465 (SSL) or 587 (STARTTLS)
  username: info@camplouisa.gr
  from_name: Camping Louisa Guide
  from_address: info@camplouisa.gr
  reply_to: info@camplouisa.gr
  bcc: ""                # e.g. info@camplouisa.gr to keep a copy
  per_session_limit: 3
  per_hour_limit: 30
  timeout_seconds: 15
```

## What is needed from the camp

1. **The mail server details.** The domain's mail is handled by **box2.nextgen.gr**, so it
   looks like Nextgen hosting. Their setup page or control panel lists:
   - the outgoing (SMTP) server
   - the port (usually 465 or 587)
   - the username (usually the full address)
2. **The mailbox password.** Better: a separate mailbox just for the guide, such as
   `guide@camplouisa.gr`, showing **info@camplouisa.gr** as the reply address.
   - This keeps the main inbox's password off the kiosk computer.
   - The guide's mailbox can be turned off at any time.
   - Enter the password yourself with the setup script. Don't paste it into chats, emails or
     the repository.
3. **A sending-records check with Nextgen.** Confirm that camplouisa.gr has **SPF** and **DKIM**
   set up. These DNS records prove to Gmail and others that the server may send for the domain.
   Hosting providers usually set them up already. The public records can be checked from here.
4. **Your choices:**
   - single answers, the whole conversation, or both
   - whether info@ should get a copy (BCC) of every email
   - whether to add an email footer: reception phone, website, a booking link
   - whether you're happy with the consent wording ("We use your email only to send this
     message."), or a link to the camp's privacy policy to include

## Steps

1. The camp provides items 1, 3 and 4 above and enters the password with the setup script.
2. Build the mailer, endpoint, interface and admin controls, with tests, in about one working
   session. This can start before the server details arrive, with the settings left empty and
   email sending switched off.
3. Send a test email from the admin panel to a Gmail and an Outlook address. Check it arrives
   in the inbox, not spam, and that the links work.
4. Switch `email.enabled` on.
