# Syntrix AI Business Assistant

A multi-server Discord business-support bot developed in the Hermes Agent repository as a separately deployable product. The MVP includes:

- Server-specific business identity and configuration.
- AI customer-support answers with per-server FAQ grounding.
- Per-server and per-user conversation history isolation.
- Welcome messages.
- Private support tickets with an optional staff-role permission grant and ticket closing.
- Moderator timeouts.
- Monthly AI usage limits by plan.
- Stripe Checkout subscriptions and signed webhook handling.
- Docker deployment.

## Architecture

`bot.py` is the Discord Gateway bot. `billing.py` is a small FastAPI service for Stripe webhooks. Both use the same SQLite database volume in the starter deployment. Each guild's configuration, FAQs, history, tickets, plan and usage are keyed by its Discord guild ID.

The AI layer uses the OpenAI Python SDK's Chat Completions endpoint with `store=False`. `OPENAI_BASE_URL` can point to an OpenAI-compatible provider. This starter does not silently expose Hermes' general-purpose agent tools to customers; it uses a narrow customer-support prompt and FAQ context. Hermes remains the operator/development platform in the parent repository.

## Local setup

Python 3.11+ is required.

```bash
cd products/syntrix-discord-business-assistant
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
# .venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
```

Fill in `DISCORD_BOT_TOKEN` and `OPENAI_API_KEY`. Then run:

```bash
python bot.py
```

The bot syncs global slash commands on startup. Discord global command propagation can take time. For rapid development, use a guild-scoped command sync in a development-only configuration.

## Discord Developer Portal

1. Create an application at https://discord.com/developers/applications.
2. Add a bot user and copy its token into `.env`. Never commit or share the token.
3. Enable **Server Members Intent** for welcome messages. Message Content Intent is not required because the MVP uses slash commands rather than reading arbitrary chat messages.
4. Under Installation, enable Guild Install and select `bot` plus `applications.commands`.
5. Grant only the permissions needed: View Channels, Send Messages, Embed Links, Read Message History, Manage Channels (for tickets), Moderate Members (for timeouts), and Send Messages in Threads only if you enable threads later.
6. Invite it using Discord's generated installation link.

The bot's invite must be authorized by a server member with permission to manage the server. Do not grant Administrator.

## First-use commands

- `/setup` — set business name, welcome channel, support-ticket category and optional support-team role. Leave optional selections blank to preserve existing settings.
- `/faq_add` — add or update an approved FAQ answer.
- `/faq` — view the server's FAQ entries.
- `/ask` — ask the AI assistant a customer-support question.
- `/ticket` — create a private support channel.
- `/close` — close a ticket (opener or moderator).
- `/mod_timeout` — timeout a member (Manage Server required).
- `/status` — inspect plan and monthly AI usage.
- `/subscribe` — create a Stripe Checkout subscription (Manage Server required).

## Plans

| Plan | AI questions per month |
|---|---:|
| Free | 30 |
| Starter | 300 |
| Pro | 1,500 |
| Business | 5,000 |

These are initial product limits, not a promise of unlimited service. Adjust them in `PLANS` after measuring model costs and abuse patterns. Pricing should be configured in Stripe Price objects; no price or revenue guarantee is embedded in the code.

## Stripe setup

1. Create recurring monthly prices in Stripe for Starter, Pro and Business.
2. Add the corresponding Price IDs to `STRIPE_PRICE_STARTER`, `STRIPE_PRICE_PRO`, and `STRIPE_PRICE_BUSINESS`.
3. Set `STRIPE_SECRET_KEY`.
4. Deploy the billing service on a public HTTPS endpoint.
5. Create a Stripe webhook endpoint pointing to `https://YOUR_DOMAIN/stripe/webhook`.
6. Subscribe to `checkout.session.completed`, `customer.subscription.created`, `customer.subscription.updated`, and `customer.subscription.deleted`.
7. Put the endpoint signing secret in `STRIPE_WEBHOOK_SECRET`.

The webhook verifies Stripe's signature before applying plan changes, initializes the shared database schema independently of bot startup, and grants paid access only when Checkout reports a paid or no-payment-required session or the subscription is active/trialing. Configure Stripe's test mode first. Review tax, refunds, cancellation, privacy and customer support obligations before accepting live payments.

## Docker deployment

```bash
cp .env.example .env
# Edit .env with your credentials and Stripe values.
docker compose up -d --build
docker compose logs -f bot
```

The billing API listens on port 8080. Put it behind HTTPS using your hosting provider's reverse proxy. Do not expose the bot token, Stripe secret, webhook secret or OpenAI key in source control or client-side code.

## Tests

```bash
pip install -r requirements.txt pytest
pytest -q
```

## Important production work before public sale

This is a working MVP scaffold, not yet a fully audited SaaS launch. Before onboarding paying customers, add automated backups, formal database migrations, operational alerting, request-level abuse controls, a privacy/deletion workflow, payment reconciliation and a proper admin/customer dashboard. The current SQLite usage reservation is atomic within a single database file, but does not replace broader abuse controls or production load testing. For higher traffic, replace SQLite with PostgreSQL and add a queue for model requests. Test Discord role/channel permission behavior on a private server before public distribution.

## Hermes Agent compatibility

The parent repository already includes a Discord platform plugin and documents the recommended zero-core-change platform plugin architecture. This product is deliberately isolated under `products/` so it does not replace or modify the existing Hermes Discord adapter. Hermes can continue to operate the repository and deployment workflows independently.
