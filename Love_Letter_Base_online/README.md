# Love Letter Online

A two-to-four-player browser and Pygame version of Love Letter using an authoritative Python server. Players join private rooms with a shared alphanumeric room code, list public tables, or use Quick Match. Both online clients use the same Balatro-inspired table styling as the offline game.

The first player creates the room and becomes its host. Only the host can start a game or request a rematch.

## Architecture

The main playable online game consists of:

- `server.py`: authoritative game server and room manager
- `web_server.py`: website server and browser-to-game WebSocket bridge
- `web/`: responsive static browser client (installable PWA), Balatro-style UI, card hints, and complete game rules
- `Dockerfile`, `render.yaml`, and `requirements-web.txt`: browser/cloud deployment
- `main.py`: Pygame network client
- `game.py`, `card.py`, `card_pile.py`, and `player.py`: server-side game rules
- `gui.py`: online login/lobby screens plus shared presentation loaded from `../Love_Letter_Base_offline/gui.py`
- `play-public.sh`: helper that starts the website through a temporary Cloudflare quick tunnel

Keep `Love_Letter_Base_online/` and `Love_Letter_Base_offline/` next to each other in the repository. The online client will not load its shared GUI if the offline folder is missing or moved.

## Requirements

- Python 3.12 or another version supported by Pygame 2.6.1
- TCP connectivity from every player to the server on port `21011`
- The full repository checkout, including the sibling offline folder

The browser website does not use the sibling offline folder; that folder is only required by the Pygame client.

## Play In A Browser

Install and start the website from this directory:

```bash
cd Love_Letter_Base_online
python -m pip install -r requirements.txt
python web_server.py
```

Open `http://localhost:8000`. Other devices on the same network can open `http://YOUR-LAN-IP:8000`. The website starts the authoritative game server itself, so do not also run `server.py` on port `21011`.

1. Enter a name and click **Play now — Quick Match** to join or open a public table immediately. A suggested name is filled in automatically.
2. To play privately, the host enters a room code and selects **Create table** (optionally listing it publicly), then shares the **Copy invite link** (`/?room=CODE`).
3. Friends open the link; if they have played before their saved name joins automatically, otherwise they enter a name and select **Join table**. Open public tables are listed on the landing page.
4. The host starts once two to four players are connected.
5. **How to play** contains setup, round rules, special cases, and every card effect.

The browser client can be installed as a standalone app (PWA) from Chrome/Edge's address bar or the **Install app** button, and from Safari via **Add to Home Screen**. It reconnects to your seat after a refresh (30-second grace period), supports invite links, hover card hints, clickable target panels, and requires every connected player to ready up before starting a rematch. A turn auto-plays after 90 seconds.

### Deploy Online For Friends (Render, free)

`render.yaml` at the repository root defines a Docker web service with root directory `Love_Letter_Base_online`. To put the game online once and share one HTTPS link:

1. Push this repository to GitHub.
2. In the Render dashboard, choose **New → Blueprint** and select the repository. Render reads `render.yaml`, builds `Love_Letter_Base_online/Dockerfile`, and deploys the service.
3. Open the generated `https://....onrender.com` URL. Friends can open it in any browser or install it as an app — no Python, server address, or account needed.
4. The host selects **Create table**, copies the invite link, and sends it to friends. Everyone on the same link reaches the same server automatically.

Notes:

- The free Render plan spins down after inactivity, so the first visit may take up to a minute to wake; upgrade to a paid instance for an always-on table. Match state lives in memory in a single process, so run only one instance and expect rooms to reset on redeploy/restart.
- `web_server.py` reads the platform's `PORT` environment variable automatically (falling back to `8000`). No environment variables or secrets are required.
- Any Docker host works too: `docker build -t love-letter-online . && docker run -p 8000:8000 love-letter-online`.

To run on a VPS instead, run `web_server.py` behind an HTTPS reverse proxy such as Caddy or nginx. The health endpoint is `/health`. If `server.py` is already running locally, start only the web bridge with:

```bash
python web_server.py --external-game-server
```

Players using the packaged Windows EXE do not need Python or a repository checkout.

## Windows EXE For Players

The online client can be distributed as a single `LoveLetterOnline.exe` file. It does not open a terminal window.

### Download From GitHub Actions

1. Open the repository's **Actions** tab.
2. Select **Build online game**.
3. Choose **Run workflow**.
4. Download the `LoveLetterOnline-Windows` artifact after the workflow finishes.
5. Extract the artifact and run `LoveLetterOnline.exe`.

GitHub stores the artifact for 30 days.

### Connect Without A Terminal

1. Double-click `LoveLetterOnline.exe`.
2. Enter the public server IP or DNS name in **SERVER ADDRESS**, for example `game.example.com:21011`.
3. Enter a player name and room code (not needed for quick match).
4. Click **CREATE ROOM**, **JOIN ROOM**, or **QUICK MATCH**.

The EXE is the game client only. A reachable `server.py` process must still be running on a VPS, Tailscale network, or port-forwarded host.

### Build The EXE Locally

Run this on Windows with Python 3.12:

```powershell
cd Love_Letter_Base_online
py -m pip install -r requirements.txt pyinstaller
py -m PyInstaller --noconfirm --clean LoveLetterOnline.spec
```

The executable is created at `dist/LoveLetterOnline.exe`.

## Install

Run from this directory on the server and on every player's computer:

```bash
cd Love_Letter_Base_online
python -m pip install -r requirements.txt
```

On systems where Python is named `python3`, use `python3` instead of `python`.

## Quick Start On One Computer

Start the server in one terminal:

```bash
python server.py
```

Start two clients in separate terminals:

```bash
python main.py
```

The client defaults to `127.0.0.1:21011`, so no address configuration is needed when the server and clients run on the same computer. In the Pygame login screen, one player creates a room and the other joins with the same room code, or click **QUICK MATCH** to join a public table without a room code. The host clicks **START GAME** once at least two players are connected.

## Play On A Local Network

Start the server on the host computer:

```bash
python server.py
```

Find the host computer's LAN address. On macOS this is commonly:

```bash
ipconfig getifaddr en0
```

Players can type `192.168.1.85:21011` into the **SERVER ADDRESS** field. When running from source, they can alternatively set the address from the terminal:

```bash
LOVE_LETTER_HOST=192.168.1.85 python main.py
```

PowerShell uses this syntax:

```powershell
$env:LOVE_LETTER_HOST = "192.168.1.85"
python main.py
```

Replace `192.168.1.85` with the actual host address. All devices must be able to reach TCP port `21011`, and the host firewall must allow incoming Python connections.

## Play Across The Internet

### Temporary public link from your computer

If you do not have a VPS, you can expose your local website with a free Cloudflare Quick Tunnel:

```bash
cd Love_Letter_Base_online
./play-public.sh
```

The script installs `cloudflared` with Homebrew if needed, starts `web_server.py` bound to `127.0.0.1`, and prints a public `https://....trycloudflare.com` link. Share that link with your friends and keep the terminal open while playing. Press `Ctrl+C` to stop the server and close the link.

Requirements and caveats:

- Your computer must stay on and connected to the internet.
- The public URL changes every time you start the script.
- The quick tunnel needs no Cloudflare account, but it is a temporary public endpoint; use the **Copy invite link** button in a private room and only share it with your friends.

### Server or Tailscale options

The server must have an address reachable by every player. There are three common permanent/private options below.

### Public VPS

Run `server.py` on a VPS and allow inbound TCP port `21011` in both the provider's firewall and the operating-system firewall. Players enter the VPS address or DNS name in **SERVER ADDRESS**, or source users can run:

```bash
LOVE_LETTER_HOST=game.example.com python main.py
```

### Tailscale

Install Tailscale on the server and each player's computer, add everyone to the same private network, and find the server's Tailscale address:

```bash
tailscale ip -4
```

Players enter the returned `100.x.x.x:21011` address in **SERVER ADDRESS**, or source users can run:

```bash
LOVE_LETTER_HOST=100.x.x.x python main.py
```

### Router Port Forwarding

Forward TCP port `21011` from the router to the server computer, allow that port through the firewall, and connect clients to the router's public IP. This may not work when the internet provider uses CGNAT. Exposing the current raw TCP server publicly also provides no transport encryption or user authentication, so a VPS firewall or private Tailscale network is preferable.

## Keep The Server Running With tmux

On a Linux VPS:

```bash
tmux new -s love-letter
python3 server.py
```

Detach with `Ctrl+B`, then `D`. Reattach later with:

```bash
tmux attach -t love-letter
```

Restart `server.py` after updating its source because an already-running process does not load new code automatically.

## Create And Join A Room

1. The first player enters a name and room code, then clicks **CREATE ROOM**. For a public table, use **QUICK MATCH** instead (no room code needed).
2. Other players enter their names and the exact same room code, then click **JOIN ROOM**, or use **QUICK MATCH** to join an existing public table.
3. Wait until at least two seats are connected. The Pygame lobby shows seat cards labeled **HOST**, **YOU**, and **CONNECTED** (or **RECONNECTING**); the browser lobby lists connected players and marks the host.
4. The host (marked **HOST**) clicks **START GAME**.

Room codes may contain only letters and numbers and are limited to 12 characters. A room supports two to four players. Player names must be unique within a room (case-insensitive). A game cannot be joined after it has started unless you are reconnecting to your existing seat with the same session token.

If the host explicitly leaves the lobby, host duties transfer to the next player. If any player leaves during a game, the table returns to the lobby. An unexpected disconnect keeps the seat reserved for 30 seconds for browser reconnect.

## Configuration

The server address can be entered directly on the login screen. When running from source, the client also reads these optional environment variables to set the initial value:

| Variable | Default | Purpose |
| --- | --- | --- |
| `LOVE_LETTER_HOST` | `127.0.0.1` | Server IP address or DNS name |
| `LOVE_LETTER_PORT` | `21011` | Server TCP port |

The standalone `server.py` starts on port `21011`; changing that port requires a small code/configuration change because it has no port flag. In browser mode, `web_server.py` uses `$PORT` (or `8000`); `--port 8080` overrides the website port and `--tcp-port 21012` changes the internal game server port (Pygame clients connecting to that internal server must use the matching port). All clients must agree on the server port.

## Troubleshooting

### The client cannot connect

- Confirm `server.py` is running and prints `Server is listening on 0.0.0.0:21011...`.
- Confirm the client uses the server's address, not its own address.
- Open TCP port `21011` in the server firewall and VPS security group.
- Do not use `127.0.0.1` unless the server is on the same computer as the client.

### The start button is missing

- At least two players must be connected in the room.
- Only the host (the player marked **HOST**, or the room creator) can start.
- All seats must be connected; wait for any **RECONNECTING** player to return.
- Restart an old server process after pulling or changing code.

### Players see different rooms

Use the same server address, port, and room code on every client. Room codes are case-insensitive because the client and server convert them to uppercase.

## Tests

Run the online rules and server integration tests from this directory:

```bash
python -m unittest test_online.py
```

The suite covers deck setup, card effects, duplicate names, idle-connection handling, reconnect tokens, host transfer, seat-index cleanup, rematch voting, turn timeout, public rooms, action errors, and Prince knockout action details.

## Main Files

| Path | Purpose |
| --- | --- |
| `main.py` | Online Pygame client |
| `server.py` | TCP room and game server |
| `web_server.py` | aiohttp website, WebSocket bridge, `/api/rooms`, `/health`, PWA manifest/service worker |
| `web/` | Static Balatro-style browser client (manifest, service worker, icons) |
| `Dockerfile`, `requirements-web.txt` | Lightweight browser/server container without Pygame |
| `../render.yaml` | Render Blueprint for one-click cloud deploy |
| `gui.py` | Online login/lobby screens and shared offline GUI adapter |
| `play-public.sh` | Temporary Cloudflare quick-tunnel launcher for the website |
| `LoveLetterOnline.spec` | PyInstaller configuration for the Windows client EXE |
| `game.py` | Authoritative game rules |
| `test_online.py` | Online rules and server tests |
| `images/` | Card and UI images |
