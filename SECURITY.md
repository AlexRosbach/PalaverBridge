# Security Policy

## Supported versions

Use the latest commit on `main`. There are no maintained older versions yet.

## Reporting a vulnerability

Please do not open a public issue. Use [private vulnerability reporting](https://github.com/AlexRosbach/PalaverBridge/security/advisories/new) on GitHub. Include the commit ID, how you deployed PalaverBridge and a minimal reproduction with dummy data. Leave out keys, private addresses, recordings and real transcripts.

## Trust boundaries

- Bind to loopback by default. For LAN access use firewall rules, HTTPS or SSH. Never expose the unauthenticated Wyoming port, speech.cpp or the voice worker to the Internet.
- Keep the administrative key separate. An administrator can configure destinations for your prompts and audio. The UI never returns stored secrets. Changing a destination with a saved secret requires explicitly replacing or clearing that secret.
- The UI user can invoke every configured agent. Give other clients only single-purpose keys. A voice prompt carries no proof of the speaker's identity. Require approval for sensitive actions at the agent or home automation layer.
- Home Assistant and the agents use their own upstream credentials. Use the narrowest applicable permissions. No model-generated Haru response is automatically forwarded to them.
- Back up `.env` and the `bridge_state` volume as secrets. File permissions do not prevent access by host or Docker administrators. External providers can retain data according to their own policies.
- Rotate an exposed client key in `.env` and recreate the container. Replace exposed backend keys at the provider first, then in Settings. Review logs at the receiving service before repeating an interrupted action.
