import os
import staypresent

# This opens a fake web port so Render thinks it's a website
staypresent.web.json({"status": "running"})

# This runs your actual bot.py in the background
staypresent.run(
    "bot.py",
    port=int(os.getenv("PORT", 8080))
)