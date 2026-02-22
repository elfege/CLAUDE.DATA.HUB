import os

DATABASE_URL       = os.environ.get("DATABASE_URL", "postgresql+asyncpg://hub:hub_dev_password@localhost:5434/claude_hub")
MQTT_BROKER        = os.environ.get("MQTT_BROKER", "localhost")
MQTT_PORT          = int(os.environ.get("MQTT_PORT", "1883"))
HUB_API_TOKEN      = os.environ.get("HUB_API_TOKEN", "")
ANTHROPIC_API_KEY  = os.environ.get("ANTHROPIC_API_KEY", "")
