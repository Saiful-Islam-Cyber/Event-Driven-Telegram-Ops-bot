# Telegram Ops Bot

A Telegram bot built with Python (`python-telegram-bot`) to monitor server health and run background data pipelines safely using Role-Based Access Control (RBAC) and an async concurrency lock.

## Features
- **RBAC Security (`bot/auth.py`)**: Only Telegram user IDs listed in `WHITELISTED_ADMINS` can use commands or inline buttons. Unauthorized attempts get a `403 Forbidden` reply and are logged to `logs/security_audit.log`.
- **System Telemetry (`/sysinfo`)**: Shows OS, architecture, Python version, RAM/Disk usage, and current pipeline state (`IDLE` or `RUNNING`).
- **Non-Blocking Pipeline (`/run_pipeline`)**: Runs in the background using `asyncio.create_task()` so `/sysinfo` still responds immediately while a job is running.
- **Concurrency Lock**: Uses `asyncio.Lock()` to prevent overlapping runs (`409 Conflict: Pipeline already running`).
- **Live Progress & CSV Delivery**: Edits the status message across stages and sends the final `.csv` report with record count, duration, quarantine count, and SHA-256 checksum.

## Setup Instructions

1. **Clone the repository**
   ```bash
   git clone https://github.com/Saiful-Islam-Cyber/Event-Driven-Telegram-Ops-bot
   cd telegram-ops-bot
   ```

2. **Create a virtual environment and install dependencies**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Configure environment variables**
   Copy `.env.example` to `.env` and fill in your values:
   ```bash
   cp .env.example .env
   ```
   - `BOT_TOKEN`: Get this from [@BotFather](https://t.me) on Telegram.
   - `WHITELISTED_ADMINS`: Comma-separated Telegram user IDs (get yours from [@userinfobot](https://t.me)).

4. **Run the bot**
   ```bash
   python -m bot.bot_controller
   ```

## Bot Commands

| Command | Description |
| :--- | :--- |
| `/start` | Verifies admin access and opens the inline menu |
| `/sysinfo` | Displays live host CPU/RAM/Disk stats and pipeline status |
| `/run_pipeline` | Starts the background pipeline and sends the verified CSV report |

## Live Demo Video



<video src="https://github.com" controls="controls" style="max-width: 730px;">
</video>



