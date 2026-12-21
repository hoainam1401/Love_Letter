# Love Letter

A Python/Pygame and browser implementation of Love Letter with two ways to play:

- **Offline:** play against one to three AI opponents in a Balatro-inspired local table.
- **Online:** play with two to four people in private/public rooms or quick match from a browser or Pygame client.

Windows players can use the packaged `.exe` files without installing Python or opening a terminal.

## Offline Gameplay Preview

The offline game has a Balatro-inspired dark table with chunky card frames, animated card effects, hover card tips, a full card compendium, and extended-deck AI.

![Offline gameplay](Screenshots/offline-gameplay.png)

[Watch the short gameplay clip (MP4)](Screenshots/offline-gameplay.mp4) · [Animated preview (GIF)](Screenshots/offline-gameplay.gif)

| Login | Choose your table | Guess a card value |
| --- | --- | --- |
| ![Offline login](Screenshots/offline-login.png) | ![Table select](Screenshots/offline-table-select.png) | ![Guess value](Screenshots/offline-guess.png) |

| Card compendium | Round complete |
| --- | --- |
| ![Card compendium](Screenshots/offline-compendium.png) | ![Round complete](Screenshots/offline-round-end.png) |

## Play Offline On Windows

1. Open the repository's **Actions** tab on GitHub.
2. Select **Build offline game**.
3. Open a successful workflow run or choose **Run workflow** to create a new build.
4. Download the `LoveLetterOffline-Windows` artifact.
5. Extract the downloaded ZIP file.
6. Double-click `LoveLetterOffline.exe`.
7. Enter a player name and a local room code, choose two to four total players, and click **START GAME**.

The other seats are controlled by AI. No internet connection or game server is required.

See the [offline game guide](Love_Letter_Base_offline/README.md) for source installation, tests, and local EXE build instructions.

## Play Online On Windows

### What Players Need

Players only need `LoveLetterOnline.exe` and the address of a running Love Letter server.

1. Open the repository's **Actions** tab on GitHub.
2. Select **Build online game**.
3. Open a successful workflow run or choose **Run workflow** to create a new build.
4. Download the `LoveLetterOnline-Windows` artifact.
5. Extract the downloaded ZIP file.
6. Double-click `LoveLetterOnline.exe`.
7. Enter the server address, such as `game.example.com:21011`.
8. Enter a player name and room code (not needed for quick match).

The first player clicks **CREATE ROOM**. Other players use the same server address and room code, then click **JOIN ROOM**. Alternatively, click **QUICK MATCH** to join or create a public table without a room code. When at least two players are connected, the player marked **HOST** clicks **START GAME**.

#### Deploy The Online Game Once (Recommended For Friends Abroad)

The browser game is an installable web app that can run on a free/low-cost cloud host, so friends only need one link and can install it like an app.

1. Push the repository to GitHub.
2. In Render, choose **New → Blueprint** and select the repository. It reads the root `render.yaml` and builds `Love_Letter_Base_online/Dockerfile`.
3. Share the generated `https://....onrender.com` link. Players open it, optionally click **Install app** (or **Add to Home Screen**), and click **Play now — Quick Match** or **Create table**.
4. For a private game, the host copies the invite link and friends open it to join automatically.

The free Render plan sleeps when idle, so the first visit may take up to a minute; match state is in memory and resets on restart. See the [online game guide](Love_Letter_Base_online/README.md#recommended-deploy-online-and-share-one-link) for Docker and VPS options.

## Start The Online Server Locally

One person must run the server on a computer reachable by every player. A public VPS or a private Tailscale network is recommended for players on different internet connections.

```bash
cd Love_Letter_Base_online
python -m pip install -r requirements.txt
python server.py
```

The server listens on TCP port `21011`. Keep it running while people play and allow that port through the server firewall.

See the [online game guide](Love_Letter_Base_online/README.md) for LAN, VPS, Tailscale, port forwarding, `tmux`, troubleshooting, and local EXE build instructions.

## Run From Source

Install Python and clone the repository:

```bash
git clone https://github.com/hoainam1401/Love_Letter.git
cd Love_Letter
```

### Offline Game

```bash
cd Love_Letter_Base_offline
python -m pip install -r requirements.txt
python main.py
```

### Online Game

Start the server:

```bash
cd Love_Letter_Base_online
python -m pip install -r requirements.txt
python server.py
```

Start each client from another terminal:

```bash
cd Love_Letter_Base_online
python main.py
```

Enter the server address in the game window. The default `127.0.0.1:21011` works only when the client and server are on the same computer. To play in a browser instead, run `python web_server.py` and open `http://localhost:8000`.

## Project Structure

| Path | Purpose |
| --- | --- |
| [`Love_Letter_Base_offline/`](Love_Letter_Base_offline/README.md) | Offline Pygame game with Balatro-style UI, extended-deck AI, and Windows packaging |
| [`Love_Letter_Base_online/`](Love_Letter_Base_online/README.md) | TCP server, static browser client, Pygame client, and Windows client packaging |
| `Screenshots/` | Offline gameplay images, GIF preview, and MP4 clip used by the READMEs |

## Development Checks

Run the offline tests from `Love_Letter_Base_offline/`:

```bash
python -m unittest test_game.py
```

Run the online tests from `Love_Letter_Base_online/`:

```bash
python -m unittest test_online.py
```

CI only builds Windows EXEs; there is no lint, typecheck, or automated browser-JS test job.

## License

This project is for educational purposes.
