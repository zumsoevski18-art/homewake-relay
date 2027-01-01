"""HomeWake Relay: owner-only Telegram commands to a local Wake-on-LAN relay."""
import argparse
import getpass
import ipaddress
import json
import os
import re
import socket
import time
import urllib.request
from pathlib import Path

CONFIG_DIR = Path.home() / ".homewake"
CONFIG = CONFIG_DIR / "config.json"
OFFSET = CONFIG_DIR / "offset"

def private_write(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    tmp = path.with_suffix(".tmp")
    with os.fdopen(os.open(tmp, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), "w") as f:
        f.write(value)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)

def magic_packet(mac):
    mac = mac.replace(":", "").replace("-", "")
    if not re.fullmatch(r"[0-9a-fA-F]{12}", mac):
        raise ValueError("Invalid MAC address")
    return b"\xff" * 6 + bytes.fromhex(mac) * 16

def network_target(cidr):
    net = ipaddress.IPv4Network(cidr, strict=True)
    if not net.network_address.is_private or not net.broadcast_address.is_private or net.prefixlen > 30:
        raise ValueError("Use a private IPv4 LAN network, e.g. 192.168.10.0/24")
    return str(net.broadcast_address)

def authorized(message, owner, now=None):
    now = time.time() if now is None else now
    date = message.get("date")
    return (message.get("chat", {}).get("type") == "private"
            and message.get("chat", {}).get("id") == owner
            and message.get("from", {}).get("id") == owner
            and isinstance(date, int) and 0 <= now - date <= 120)

def telegram(token, method, data=None, timeout=40):
    req = urllib.request.Request(
        "https://api.telegram.org/bot" + token + "/" + method,
        json.dumps(data or {}).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        payload = json.load(response)
    if not payload.get("ok"):
        raise RuntimeError("Telegram API rejected request")
    return payload["result"]

def notify(token, owner, text):
    return telegram(token, "sendMessage", {
        "chat_id": owner, "text": text,
        "reply_markup": {"keyboard": [[{"text": "/wake"}], [{"text": "/help"}]], "resize_keyboard": True}
    })

def send_wake(mac, broadcast):
    packet = magic_packet(mac)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for _ in range(3):
            sock.sendto(packet, (broadcast, 9))
            time.sleep(0.2)

def configure():
    if CONFIG.exists():
        raise SystemExit("Config exists. Back it up and remove it manually if you intend to reset.")
    token = getpass.getpass("BotFather token (hidden): ").strip()
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise ValueError("Invalid token format")
    owner = int(input("Your own Telegram numeric user ID: ").strip())
    if owner <= 0:
        raise ValueError("Expected a positive Telegram user ID")
    mac = input("Target PC Ethernet MAC: ").strip()
    magic_packet(mac)
    cidr = input("Home IPv4 LAN network (CIDR): ").strip()
    network_target(cidr)
    telegram(token, "getMe")
    private_write(CONFIG, json.dumps({"token": token, "owner": owner, "mac": mac, "lan": cidr}))
    print("Saved private configuration. Start the relay and send /help from your private bot chat.")

def serve():
    import fcntl
    if not CONFIG.exists():
        raise SystemExit("Run python homewake.py configure first.")
    with (CONFIG_DIR / "instance.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Relay already running.")
        os.chmod(CONFIG, 0o600)
        cfg = json.loads(CONFIG.read_text())
        token, owner = cfg["token"], cfg["owner"]
        broadcast = network_target(cfg["lan"])
        magic_packet(cfg["mac"])
        offset = int(OFFSET.read_text()) if OFFSET.exists() else 0
        last_wake = -1000.0
        print("HomeWake relay ready.", flush=True)
        while True:
            try:
                updates = telegram(token, "getUpdates", {"offset": offset, "timeout": 25, "allowed_updates": ["message"]})
                for update in updates:
                    offset = max(offset, update["update_id"] + 1)
                    private_write(OFFSET, str(offset))
                    msg = update.get("message", {})
                    if not authorized(msg, owner):
                        continue
                    command = msg.get("text", "").strip()
                    if command in ("/start", "/help"):
                        notify(token, owner, "HomeWake Relay. /wake sends a LAN magic packet. Power-on is not guaranteed until you verify the PC.")
                    elif command == "/wake" and time.monotonic() - last_wake >= 10:
                        last_wake = time.monotonic()
                        send_wake(cfg["mac"], broadcast)
                        notify(token, owner, "Wake packet sent. Allow time for the computer to start.")
            except (OSError, ValueError, RuntimeError, KeyError) as exc:
                # Do not log exception messages: HTTP errors can contain the bot token.
                print("Relay retry (" + type(exc).__name__ + ")", flush=True)
                time.sleep(5)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["configure", "serve"])
    args = parser.parse_args()
    if args.command == "configure":
        configure()
    else:
        serve()
