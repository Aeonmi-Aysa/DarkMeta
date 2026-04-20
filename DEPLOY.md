# Deploying Dark Meta

## Current Live Status

Dark Meta is currently online through a **supervised sandbox fallback deployment**. This was used to satisfy the immediate requirement to bring the bot online and verify Telegram identity without waiting for third-party hosting credentials. The live health endpoint at the time of packaging is:

`https://8080-ib7rj2m9oyys4uajzh1qh-72c6b290.us2.manus.computer/health`

That endpoint is a temporary sandbox URL rather than a permanent production hostname. It proves the service is alive, but it should be treated as an interim deployment rather than the final long-term host.

| Live check | Value |
| --- | --- |
| Telegram handle | `@DarkMetaAI_bot` |
| Health endpoint | `https://8080-ib7rj2m9oyys4uajzh1qh-72c6b290.us2.manus.computer/health` |
| Health response | `{"ok":true,"service":"darkmeta-bot","bot_username":"DarkMetaAI_bot","bot_id":8662764680}` |
| Runtime mode | Telegram long polling with FastAPI health server |

## Before Any Permanent Deployment

Before moving the bot to Railway, Render, Fly, or any VPS, rotate the Telegram token. The token used during setup was shared in plaintext and must be considered compromised.

| Required preflight step | Why it matters |
| --- | --- |
| Revoke the old token with `@BotFather` | Prevents takeover of the bot by anyone who saw the original token |
| Update deployment secrets with the replacement token | Keeps the new credential out of source control |
| Preserve `OPENAI_API_KEY` only in host secrets | Avoids accidental exposure in the repository |
| Exclude `.env`, `*.db`, and `logs/` from source-control publishing | Prevents leakage of local secrets and user data |

## Generic Deployment Flow

Regardless of platform, the Dark Meta bot follows the same runtime contract. It needs a Python environment, the environment variables from `.env.example`, persistent storage if you want to preserve SQLite state, and a process command that runs `bash scripts/run_bot.sh`.

```bash
bash scripts/run_bot.sh
```

That command regenerates the prompt assets and then starts the Telegram polling service together with the health endpoint on port `8080`.

## Railway

Railway is a good fit if you want quick secret management and easy service restarts.

1. Push the repo to GitHub, but **do not** include `.env`, `commissions.db`, `memory.db`, or `logs/`.
2. Create a new Railway project from the repo.
3. Set the start command to `bash scripts/run_bot.sh`.
4. Add environment variables from `.env.example`, using a **rotated** `TELEGRAM_BOT_TOKEN`.
5. Expose port `8080` if Railway asks for a listening port.
6. Deploy and open `/health` on the generated domain.

| Railway setting | Recommended value |
| --- | --- |
| Start command | `bash scripts/run_bot.sh` |
| Health path | `/health` |
| Port | `8080` |
| Volume | Optional, but useful if you want SQLite persistence across redeploys |

## Render

Render works well either as a Web Service with a health endpoint or as a Background Worker if you do not care about an externally reachable health URL. Because this project already exposes `/health`, a Web Service is usually the cleaner choice.

1. Create a new service from the repo.
2. Use Python or Docker mode.
3. Set the build command to `pip install -r requirements.txt` if using native Python.
4. Set the start command to `bash scripts/run_bot.sh`.
5. Add all required environment variables.
6. Verify the service by opening `/health`.

## Fly.io

Fly.io is appropriate if you prefer a Docker-first workflow and want more explicit control of the runtime.

1. Install the Fly CLI and run `fly launch` from the repo root.
2. Accept the included Dockerfile as the deployment path.
3. Set secrets:

```bash
fly secrets set TELEGRAM_BOT_TOKEN=your_rotated_token
fly secrets set OPENAI_API_KEY=your_openai_key
fly secrets set OPENAI_MODEL=gpt-4.1-mini
```

4. Ensure the app exposes internal port `8080`.
5. Deploy with `fly deploy`.
6. Verify `https://<your-app>.fly.dev/health`.

## VPS or Docker Host

If you want full control, the project also runs cleanly on a small VPS or any Docker-capable host.

### Native process

```bash
cp .env.example .env
# edit .env with rotated secrets
bash scripts/supervise.sh
```

### Docker Compose

```bash
cp .env.example .env
# edit .env with rotated secrets
sudo docker compose up --build -d
```

| VPS option | Best use case |
| --- | --- |
| Native `scripts/supervise.sh` | Fastest low-friction fallback on a plain Linux machine |
| Docker Compose | Better isolation and repeatability |
| Systemd wrapper | Best long-term Linux service management if you want host-native supervision |

## Verification After Deployment

After any redeploy, verify three things in order.

1. `getMe` returns the correct bot identity.
2. `/health` returns `ok: true`.
3. A `/start` interaction or the provided simulation still produces the expected greeting and command keyboard.

The repository already includes `scripts/verify_telegram.py`, which writes the verification artifacts into `docs/verification/`.

## Recommended Production Next Step

The cleanest next move is to migrate the current fallback deployment to **Railway** or **Render**, store a **rotated** token in host secrets, and then re-run the verification script so the repo records match the permanent deployment environment.
