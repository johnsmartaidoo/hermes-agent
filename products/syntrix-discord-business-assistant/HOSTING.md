# Hosting guide

GitHub stores the source code and runs CI. GitHub Pages serves static files only; it cannot run the Python Discord bot, FastAPI billing API, background workers, or persistent database. GitHub Pages is not an appropriate host for this commercial SaaS/business website; check GitHub's current Pages terms and usage limits before enabling it.

## Current test
From this directory, run `python bot.py` and keep the terminal open. The bot stops when the process or computer stops.

## Production components
- Discord bot: persistent Python worker.
- Billing API: public HTTPS service for Stripe webhooks.
- Database: persistent storage with tested backups.

Deploy the Docker Compose services to a provider supporting containers, persistent workers, environment variables, persistent volumes, and HTTPS ingress. Configure the Stripe webhook at `https://YOUR_API_HOST/stripe/webhook` and store the generated signing secret as `STRIPE_WEBHOOK_SECRET` in the host's private environment settings.

Never commit `.env` or place API keys in website files. GitHub Actions is not an always-on bot host. Before taking payments, test webhook signature verification, subscription updates, restart recovery, backups, monitoring, and incident handling.

The website files in `website/` are source only. Add verified business contact details and approved legal links before public launch.