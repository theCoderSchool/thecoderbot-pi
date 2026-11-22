# How setup works (server + Pi)

The Pi never holds a Pike13 token. The Coder School's AppServer (`/thecoderbot` on server.thecoderschool.com) does.

```
Pi boots -> register.php -> gets device_id + pairing code -> shows QR on LCD
Manager scans QR -> setup.php (Pike13 login via p13login.php) -> pastes Google API key -> "Pair"
Pi polls poll.php -> paired: receives Google key once (kept in ~/.thecoderbot/state.json, 0600), acks
Student shows QR -> Pi sends barcode to student.php -> server asks Pike13 -> returns first name + next class
Pi talks to Gemini directly with the franchise's own key
```

- The member QR decodes to a UUID, which is the person's **barcode** in Pike13.
- The server stores each location's Pike13 token encrypted (AES-256-GCM, bound to the device). Logins expire after 30 days; the bot then shows the pairing QR again. A Pike13 401 does the same.
- A manager can disconnect a bot or change its Google key at `/thecoderbot/setup.php`.
- The server never keeps the Google key after the bot collects it. The bot checks the key with Google itself (at startup, when the key changes, then about once a day) and reports only the result (`ok`, `rejected` or `unreachable`) with its next poll; the setup page shows that and the time of the check.
- The Pi only ever receives a first name and next class name/time.
- Use a Google project with **billing enabled** (free-tier content may be used by Google to improve its products) and set a budget cap.

Server code lives in the AppServer repo under `thecoderbot/` (see its `README.md`).

## Local testing
```bash
# server suite (starts a private MySQL + fake Pike13 + fake Google)
<AppServer>/thecoderbot/tests/run.sh
# Pi client against that same stack
RUN_CMD='cd <thecoderbot-pi> && .venv/bin/pytest tests/test_e2e_server.py' <AppServer>/thecoderbot/tests/run.sh
# Pi unit tests
pytest
```
