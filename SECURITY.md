# Security Policy

## Supported versions

Use the latest commit on `main`. There are no maintained older versions yet.

## Reporting a vulnerability

Please do not open a public issue. Use [private vulnerability reporting](https://github.com/AlexRosbach/PalaverBridge/security/advisories/new) on GitHub. Include the commit ID, how you deployed PalaverBridge and a minimal reproduction with dummy data. Leave out keys, private addresses, recordings and real transcripts.

## Trust boundaries

- Bind to loopback by default. For LAN access use firewall rules, HTTPS or SSH. Never expose the unauthenticated Wyoming port, speech.cpp or the voice worker to the Internet.
- The first visitor of a new installation chooses the console password. Do it right after the start. The setup closes after 60 minutes.
- The console password allows everything: calls to every configured agent, and changing where prompts and audio are sent. Stored secrets are never shown. Changing a destination requires entering or clearing its secret again.
- The password is stored as a salted scrypt hash. Ten wrong attempts from one address block it for 15 minutes. Behind a reverse proxy all visitors share one address. Sessions last 7 days and end with a password change or restart.
- Give every program its own API token with only the permissions it needs, and delete it when you no longer use it. Only hashes of the tokens are stored. They cannot open the console. A password reset does not revoke them.
- Use the keys in `.env` only for scripts, never `UI_API_KEY` or `ADMIN_API_KEY`. A voice prompt carries no proof of the speaker's identity. Require approval for sensitive actions at the agent or home automation layer.
- Home Assistant and the agents use their own upstream credentials. Use the narrowest applicable permissions. No model-generated Haru response is automatically forwarded to them.
- Back up `.env` and the `bridge_state` volume as secrets. File permissions do not prevent access by host or Docker administrators. External providers can retain data according to their own policies.
- Rotate an exposed client key in `.env` and recreate the container. Replace exposed backend keys at the provider first, then in Settings. Review logs at the receiving service before repeating an interrupted action.
