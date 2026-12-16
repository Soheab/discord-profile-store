# Discord Profile Store

Save versions of your Discord profile and keep a few looks ready to switch between. Profile Store supports global profiles and per-server layouts, including avatars, banners, bios, colours, badges, and collectibles.

[Try the demo](https://discordprofiles.soheab.com/demo). The demo runs in your browser and needs no Discord login or token.

## What you can do

- Save named snapshots and edit them without changing your live Discord profile.
- Preview changes and keep drafts in your browser.
- Export selected profile fields as a `.profilestore.json` file that someone else can preview or import.
- With live sync enabled, save your current Discord profile or apply a snapshot. Some fields require Nitro.

## Discord sign-in and live sync

Discord OAuth2 handles sign-in. To see your live Discord profile, save it as a new snapshot, or apply a snapshot to Discord, you need to connect your Discord user token. Signing in is enough to open saved snapshots or import a share file.

Discord does not offer an official OAuth2 API for most profile edits. Live sync is disabled by default on new installations. Discord forbids [automated use of regular accounts](https://support.discord.com/hc/en-us/articles/115002192352-Automated-User-Accounts-Self-Bots), which can lead to account termination.

## Run locally

You need Python 3.15, [uv](https://docs.astral.sh/uv/), Node.js 22.12 or newer, npm, and PostgreSQL. To use Discord sign-in, create an app in the [Discord Developer Portal](https://discord.com/developers/applications).

### Install and build

```sh
uv sync --locked
npm --prefix frontend ci
npm --prefix frontend run build
cp app.toml.example app.toml
```

### Set up PostgreSQL

On Linux, run these from the repository root using the PostgreSQL administrator account. For another installation, run the same script with your PostgreSQL admin connection.

```sh
sudo -u postgres psql -X -d postgres -f scripts/pg_setup.sql
sudo -u postgres psql -X -d postgres
```

At the `psql` prompt, set a password for `profile_store` and a different password for `profile_store_test`.

```text
\password profile_store
\password profile_store_test
\q
```

### Configure and start

1. Put the `profile_store` password in `[database]` in your local `app.toml`.
2. Enter your Discord application’s client ID and secret under `[discord_oauth]`. In the Developer Portal, register `http://127.0.0.1:8000/auth/callback` as a redirect URI.
3. Leave the token encryption key as the placeholder to generate a local key on first run. Keep `app.toml` and the generated key private.

```sh
uv run litestar --app app.asgi:app database upgrade
uv run litestar --app app.asgi:app run --host 127.0.0.1
```

Open `http://127.0.0.1:8000`.

## Self-hosting

- Serve the app over HTTPS and set `[app].dev_mode = false`. Update the Discord redirect URI and `[security].allowed_origins` to match your public URL.
- Run the database migrations before starting a new version. Back up PostgreSQL and the private encryption key so you can restore encrypted tokens if your instance uses live sync.
- Update the [operator and contact details](src/app/domain/legal/constants.py) and review the privacy notice for your deployment. First-party product analytics are enabled by default and can be turned off in `[analytics]`. Visit summaries are sent only when you configure a webhook.

The [example configuration](app.toml.example) describes the available settings. The Account page lets signed-in users revoke sessions, export account metadata, remove their stored token, or delete their account.

## Development

The backend uses Litestar, SQLAlchemy, and Alembic. The frontend is a React and TypeScript app built with Vite.

```sh
npm --prefix frontend run typecheck
npm --prefix frontend run lint
TEST_DB_PASSWORD="your-test-role-password" uv run pytest
```

The tests use PostgreSQL and mock Discord requests. They create a fresh schema for each integration test. The default test database and role are both `profile_store_test`. Set `TEST_DB_HOST`, `TEST_DB_PORT`, `TEST_DB_NAME`, or `TEST_DB_USER` to use another test instance.

For frontend hot reload, keep the backend running on port `8000` and start Vite with `npm --prefix frontend run dev`. After changing the API schema, regenerate the frontend types with `uv run python scripts/gen_api_types.py`.

If you report an issue, include the page, the steps to reproduce it, and what you expected to happen. Keep tokens, configuration files, and private profile data out of issue reports.

## License and credits

Profile Store is licensed under [Apache-2.0](LICENSE). It uses [Discord Mana](https://discord-mana.dev) for components and icons, and bundles Inter, Noto Sans, and Source Code Pro. Dependencies and assets have their own licenses. [Third-party notices](frontend/public/licenses) are included with the frontend build.

This is an independent project. Discord does not sponsor or endorse it.
