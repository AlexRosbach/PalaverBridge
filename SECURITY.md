# Security Policy

## Supported versions

During private development, use the latest reviewed commit on `main`. Check the [validation workflow](https://github.com/AlexRosbach/VoxBridge/actions/workflows/pr-validation.yml) and [changelog](CHANGELOG.md) before deployment.

## Reporting a vulnerability

Contact the repository owner privately. Include the commit ID, affected deployment mode and a minimal reproduction with dummy data. Exclude credentials, environment files, private addresses, recordings and real transcripts.

## Trust boundaries

- Bind to loopback by default. For LAN access use firewall rules, HTTPS or SSH. Never expose the unauthenticated Wyoming port, speech.cpp or the voice worker to the Internet.
- Keep the administrative key separate. An administrator can configure destinations for your prompts and audio. The UI never returns stored secrets. Changing a destination with a saved secret requires explicitly replacing or clearing that secret.
- The UI user can invoke every configured agent. Give other clients only single-purpose keys. A voice prompt carries no proof of the speaker's identity. Require approval for sensitive actions at the agent or home automation layer.
- Home Assistant and the agents use their own upstream credentials. Use the narrowest applicable permissions. No model-generated Haru response is automatically forwarded to them.
- Back up `.env` and the `bridge_state` volume as secrets. File permissions do not prevent access by host or Docker administrators. External providers can retain data according to their own policies.
- Rotate an exposed client key in `.env` and recreate the container. Replace exposed backend keys at the provider first, then in Settings. Review logs at the receiving service before repeating an interrupted action.
