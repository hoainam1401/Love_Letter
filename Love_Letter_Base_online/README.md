# Love Letter Online

A two-to-four-player browser and Pygame version of Love Letter backed by an authoritative Python server. Players join private rooms with a shared alphanumeric room code, list public tables, or use Quick Match. Both clients use the same Balatro-inspired table styling as the offline game.

The first player creates a room and becomes its host. Only the host can start a game. After a round, every connected player must ready up for a rematch.

## Architecture

- `server.py`: authoritative TCP game server and room manager
- `web_server.py`: aiohttp website server, browser-to-game WebSocket bridge, `/api/rooms`, `/health`, PWA manifest/service worker
- `web/`: responsive static browser client, Balatro-style UI, card hints, complete rules, installable PWA assets
- `Dockerfile`, `requirements-web.txt`: lightweight browser/server container without Pygame
- `../render.yaml`: Render Blueprint for one-click cloud deployment
- `main.py`: Pygame network client
- `game.py`, `card.py`, `card_pile.py`, `player.py`: server-side game rules
- `gui.py`: online login/lobby screens plus shared presentation loaded from `../Love_Letter_Base_offline/gui.py`
- `play-public.sh`: starts the website through a temporary Cloudflare quick tunnel

Keep `Love_Letter_Base_online/` and `Love_Letter_Base_offline/` next to each other in the repository. The online Pygame client loads its shared GUI from the offline folder. The browser client in `web/` does not need the offline folder.

## Requirements

- **Browser players:** only a modern browser; nothing to install. On HTTPS they can install the game as a standalone app (PWA).
- **Local browser/server from source:** Python 3.12+ recommended, plus `aiohttp` (`requirements-web.txt`).
- **Pygame client / local TCP server:** `requirements.txt` (adds `pygame`) and the full repository checkout including the sibling offline folder.
- **Cloud deployment:** only a GitHub account and a host such as Render; no local Python required.

## Recommended: Deploy Online And Share One Link

The browser game is an installable web app. Deploy it once so friends abroad only need one HTTPS link.

### Deploy to Render (free plan available)

`render.yaml` at the repository root defines a Docker web service with root directory `Love_Letter_Base_online`.

1. Push this repository to GitHub.
2. In the Render dashboard, choose **New → Blueprint** and select the repository. Render reads `render.yaml`, builds `Love_Letter_Base_online/Dockerfile`, and deploys the service.
3. Open the generated `https://....onrender.com` URL.
4. Players open the URL, optionally click **Install app** (Chrome/Edge) or **Add to Home Screen** (Safari), and play. No Python, server address, or account is needed.

How a game starts:

1. **Quick Match:** enter a name (a suggested name is filled in automatically) and click **Play now — Quick Match** to join or open a public table.
2. **Private table:** the host enters a room code and clicks **Create table**, then shares **Copy invite link** (`/?room=CODE`).
3. Friends open the invite link. Returning players with a saved name join automatically; new players enter a name and click **Join table**.
4. The host clicks **Begin the round** once two to four players are connected.

Notes:

- The free Render plan spins down after inactivity, so the first visit may take up to a minute to wake. Upgrade to a paid instance for an always-on table.
- Match state lives in memory in one process. Run only one instance, and expect rooms to reset on redeploy or restart.
- `web_server.py` reads the platform's `PORT` environment variable automatically (falling back to `8000`). No environment variables or secrets are required.
- Any Docker host works: `docker build -t love-letter-online . && docker run -p 8000:8000 love-letter-online`.
- A VPS can run `web_server.py` behind an HTTPS reverse proxy such as Caddy or nginx. The health check is `/health`.
- The Docker/Render browser deployment is for browser clients. The Pygame EXE needs a directly reachable TCP `server.py` port and cannot connect through the Render HTTPS endpoint.

## Play In A Browser Locally

From this directory:

```bash
cd Love_Letter_Base_online
python -m pip install -r requirements-web.txt
python web_server.py
```

Open `http://localhost:8000`. Other devices on the same LAN can open `http://YOUR-LAN-IP:8000`. The website starts the authoritative game server internally, so do not also run `server.py` on port `21011`. To attach to an already-running `server.py` instead, use:

```bash
python web_server.py --external-game-server
```

For local development with the full environment (including Pygame), `python -m pip install -r requirements.txt` also works; `requirements.txt` includes `requirements-web.txt`.

### Temporary public link from your computer

If you want to host from your own computer instead of cloud hosting:

```bash
cd Love_Letter_Base_online
./play-public.sh
```

The script installs `cloudflared` with Homebrew if needed, starts `web_server.py` bound to `127.0.0.1`, and prints a public `https://....trycloudflare.com` link. Keep the terminal open while playing. Press `Ctrl+C` to stop the server and close the link.

Caveats:

- Your computer must stay on and connected to the internet.
- The public URL changes every time you run the script.
- The quick tunnel is a temporary public endpoint; use the **Copy invite link** button in a private room and only share it with your friends.

## Browser Client Features

- Reconnects to your seat after a refresh or temporary disconnect (30-second grace period)
- Supports invite links (`/?room=CODE`) and public room listing
- Saves your player name in `localStorage`
- Hover card hints, clickable target panels, and full rules dialog
- Installable PWA with offline app shell caching (live play still requires a connection)
- Every connected player must ready up before starting a rematch
- A turn auto-plays after 90 seconds

## Pygame Client

### Quick start on one computer

Start the server in one terminal and clients in separate terminals:

```bash
cd Love_Letter_Base_online
python -m pip install -r requirements.txt
python server.py
```

```bash
python main.py
```

The client defaults to `127.0.0.1:21011`, so no address configuration is needed on one computer. In the login screen, one player creates a room and the other joins with the same room code, or click **QUICK MATCH** to join a public table. The host clicks **START GAME** once at least two players are connected.

### Play on a local network

Start `python server.py` on the host computer, find its LAN address, and enter it in **SERVER ADDRESS** on each client, for example `192.168.1.85:21011`. From source, you can also run:

```bash
LOVE_LETTER_HOST=192.168.1.85 python main.py
```

PowerShell:

```powershell
$env:LOVE_LETTER_HOST = "192.168.1.85"
python main.py
```

All devices must reach TCP port `21011`, and the host firewall must allow incoming Python connections.

### Play across the internet with Pygame

The Pygame client needs a reachable TCP address on port `21011`:

- **Public VPS:** run `server.py`, allow inbound TCP port `21011` in provider and OS firewalls, and enter the VPS IP or DNS name in **SERVER ADDRESS**.
- **Tailscale:** install Tailscale on the server and every player's computer, run `tailscale ip -4`, and use `100.x.x.x:21011` as **SERVER ADDRESS**.
- **Router port forwarding:** forward TCP port `21011` to the server computer. This may not work under CGNAT. The raw TCP server has no transport encryption or user authentication, so prefer the browser HTTPS deployment, a firewalled VPS, or Tailscale.

To keep `server.py` running on a Linux VPS:

```bash
tmux new -s love-letter
python3 server.py
```

Detach with `Ctrl+B`, then `D`; reattach with `tmux attach -t love-letter`. Restart `server.py` after updating source because a running process does not load new code automatically.

## Windows Pygame EXE

`LoveLetterOnline.exe` is the packaged Pygame client only; it does not open a terminal.

### Download from GitHub Actions

1. Open the repository's **Actions** tab.
2. Select **Build online game**.
3. Choose **Run workflow**.
4. Download the `LoveLetterOnline-Windows` artifact after the workflow finishes.
5. Extract and run `LoveLetterOnline.exe`.

GitHub stores artifacts for 30 days.

### Connect

1. Double-click `LoveLetterOnline.exe`.
2. Enter the public TCP server address in **SERVER ADDRESS**, for example `game.example.com:21011`.
3. Enter a player name and room code (not needed for quick match).
4. Click **CREATE ROOM**, **JOIN ROOM**, or **QUICK MATCH**.

A reachable `server.py` process must still be running on a VPS, Tailscale network, or port-forwarded host.

### Build the EXE locally

Run on Windows with Python 3.12:

```powershell
cd Love_Letter_Base_online
py -m pip install -r requirements.txt pyinstaller
py -m PyInstaller --noconfirm --clean LoveLetterOnline.spec
```

The executable is created at `dist/LoveLetterOnline.exe`.

## Room Rules And Behavior

- Room codes use only letters and numbers and are limited to 12 characters. Codes are case-insensitive.
- A room supports two to four players. Player names must be unique within a room (case-insensitive).
- A game cannot be joined after it starts unless reconnecting to an existing seat with the same session token.
- If the host explicitly leaves the lobby, host duties transfer to the next player.
- If any player leaves during a game, the table returns to the lobby.
- An unexpected disconnect keeps the seat reserved for 30 seconds for browser reconnect.
- The server prints `Server is listening on 0.0.0.0:21011...` on startup.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `LOVE_LETTER_HOST` | `127.0.0.1` | Initial Pygame client server address |
| `LOVE_LETTER_PORT` | `21011` | Initial Pygame client TCP port |
| `PORT` | `8000` | Website port used by `web_server.py` when `--port` is omitted |

`web_server.py` options:

```bash
python web_server.py --host 0.0.0.0 --port 8000 --tcp-port 21011
```

- `--port` changes the website port (defaults to `$PORT` or `8000`).
- `--tcp-port` changes the internal game server port (default `21011`).
- `--external-game-server` disables the embedded game server and proxies WebSockets to an existing local `server.py`.
- The standalone `server.py` has no port flag; it listens on TCP port `21011`, so changing it requires editing configuration.

## Troubleshooting

### Browser cannot connect or shows "game server is unavailable"

- Confirm `web_server.py` is running and `/health` returns `{"status": "ok"}`.
- Do not run `server.py` separately while `web_server.py` owns port `21011`; use `--external-game-server` if you intend to run `server.py` yourself.
- On Render, the first request after inactivity may wait for the free instance to wake.

### Pygame client cannot connect

- Confirm `server.py` is running and prints `Server is listening on 0.0.0.0:21011...`.
- Confirm the client uses the server's address, not its own; do not use `127.0.0.1` unless both are on the same computer.
- Open TCP port `21011` in the server firewall and VPS security group.
- The packaged EXE only connects to raw TCP `server.py`, not the HTTPS browser website.

### Start button is missing

- At least two players must be connected.
- Only the host can start.
- All seats must be connected; wait for any reconnecting player to return.
- Restart an old server process after pulling or changing code.

### Players are in different rooms

Use the same URL/server, port, and room code on every client. For browser invite links, share the full `https://.../?room=CODE` link from **Copy invite link**.

## Tests

Run the online rules and server integration tests from this directory:

```bash
python -m unittest test_online.py
```

Run one test:

```bash
python -m unittest test_online.OnlineServerTest.testDuplicateNicknamesAreRejectedCaseInsensitively
```

The suite covers deck setup, card effects, duplicate names, idle-connection handling, reconnect tokens, host transfer, seat-index cleanup, rematch voting, turn timeout, public rooms, action errors, and Prince knockout action details.

## Main Files

| Path | Purpose |
| --- | --- |
| `main.py` | Online Pygame client |
| `server.py` | TCP room and game server |
| `web_server.py` | aiohttp website, WebSocket bridge, `/api/rooms`, `/health`, PWA routes |
| `web/` | Static Balatro-style browser client, `manifest.webmanifest`, `sw.js`, icons |
| `Dockerfile`, `.dockerignore`, `requirements-web.txt` | Browser/server container setup |
| `../render.yaml` | Render Blueprint for cloud deploy |
| `play-public.sh` | Temporary Cloudflare quick-tunnel launcher |
| `gui.py` | Online login/lobby screens and shared offline GUI adapter |
| `LoveLetterOnline.spec` | PyInstaller configuration for the Windows client EXE |
| `game.py`, `card.py`, `card_pile.py`, `player.py` | Authoritative game rules |
| `test_online.py` | Online rules and server tests |
| `images/` | Card and UI images |
