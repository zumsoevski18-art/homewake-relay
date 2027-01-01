# HomeWake Relay

A small, dependency-free Python relay that lets an owner wake their own Windows PC via a private Telegram bot, using an otherwise unused Android phone connected to the home Wi-Fi.

## Why this exists

The original private prototype was built to start a Windows PC remotely without forwarding ports through the router. A real home test verified that the Android relay sent a Wake-on-LAN magic packet and that the PC subsequently booted. This repository is a newly cleaned-up, portable edition; it has no claimed external users or usage statistics.

Architecture: owner's Telegram app -> Telegram Bot API -> Android/Termux relay -> local UDP Wake-on-LAN packet -> PC. The relay uses outbound HTTPS only; it exposes no inbound network service.

## Requirements

- Android device with a supported version of [Termux](https://termux.dev/) and Python, connected to the same LAN as the target computer.
- Windows PC connected by Ethernet, with Wake-on-LAN enabled in the network adapter and BIOS/UEFI as supported by its hardware.
- PC must remain connected to mains power. Do not expect every PC to wake from full shutdown. Test sleep and shutdown separately.
- A dedicated Telegram bot created through [BotFather](https://t.me/BotFather), and your own numeric Telegram user ID.

## Setup

1. On Windows, enable Wake-on-LAN for your Ethernet adapter according to the motherboard and adapter vendor's instructions. Confirm the adapter MAC and local subnet with ipconfig /all. Only configure your own device.
2. On Android install Termux from its official supported distribution and run pkg update and pkg install python.
3. Copy homewake.py to the Termux home directory. Run python homewake.py configure. Enter your own bot token privately at the hidden prompt, your numeric Telegram user ID, your target MAC and LAN in CIDR form. The config is stored outside the repository in a private directory.
4. Run termux-wake-lock, then python homewake.py serve. In a private chat with your bot, send /help then /wake. A packet-sent response is not proof of boot.
5. For unattended operation, install [Termux:Boot](https://github.com/termux/termux-boot) from a source matching Termux, launch it once, and create an executable startup script in ~/.termux/boot containing:
   
       #!/data/data/com.termux/files/usr/bin/sh
       termux-wake-lock
       exec python "$HOME/homewake.py"

   Keep the phone on the charger and Wi-Fi, exempt Termux from aggressive battery optimization, and verify restart recovery. Disable USB debugging after setup. Do not leave an old device charging unattended if its battery is swollen, damaged, or overheating.

## Security and privacy

- Only a configured owner ID in a private Telegram chat is accepted; stale and future-dated commands are rejected.
- The program emits a fixed Wake-on-LAN packet only, with a ten-second cooldown. No remote shell, arbitrary commands, shutdown, port forwarding or inbound HTTP server.
- Store the bot token privately; revoke it in BotFather if exposed. Never publish configuration, tokens, real MAC/IP addresses or logs.
- The relay must be able to reach Telegram and the home LAN. Use only services you are authorized to access.

## Tests

Run python -m unittest -v in the repository. Tests cover exact packet bytes, validation, owner filtering and mocked UDP delivery. Physical wake behavior depends on your hardware; the public edition is not yet independently tested end-to-end on every device.

## Roadmap

- Document additional verified adapter/Android combinations.
- Add an optional authenticated status and shutdown protocol with explicit confirmation, replay protection, and no forced closing of applications, after review and testing.
- Improve router and device troubleshooting guides.

Bug reports with redacted logs and reproducible details are welcome. Never paste passwords or tokens into issues.
