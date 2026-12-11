"""Lance l'API en évitant le bug Windows du ProactorEventLoop.

Sur Windows, le ProactorEventLoop d'asyncio peut mourir avec
``OSError WinError 64`` (« nom réseau non disponible ») quand la pile réseau
change (Wi-Fi, VPN, veille). On crée donc explicitement un SelectorEventLoop
et on démarre `uvicorn.Server.serve()` dessus (ce chemin n'appelle pas
`setup_event_loop`, qui réactiverait le Proactor).

Usage : python scripts/serve.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import uvicorn  # noqa: E402

if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    config = uvicorn.Config(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        log_level="warning",
    )
    server = uvicorn.Server(config)

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(server.serve())
    finally:
        loop.close()
