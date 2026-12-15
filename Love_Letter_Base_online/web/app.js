const cards = [
  {name:"Guard", value:1, count:5, text:"Choose another player and name a card value from 2 to 8. If their card has that value, they are out."},
  {name:"Priest", value:2, count:2, text:"Secretly look at another player's hand."},
  {name:"Baron", value:3, count:2, text:"Compare hands with another player. Whoever has the lower value is out; equal values have no effect."},
  {name:"Handmaid", value:4, count:2, text:"You cannot be targeted until the start of your next turn."},
  {name:"Prince", value:5, count:2, text:"Choose any player, including yourself. They discard their hand and draw a new card. Discarding the Princess knocks them out."},
  {name:"King", value:6, count:1, text:"Trade hands with another player."},
  {name:"Countess", value:7, count:1, text:"No effect. You must play her if your other card is the King or Prince."},
  {name:"Princess", value:8, count:1, text:"If you play or discard her, you are immediately out of the round."}
];

const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];
const views = $$(".view");
const STORAGE_TOKEN = "loveLetterSessionToken";
const STORAGE_ROOM = "loveLetterActiveRoom";
const STORAGE_NAME = "loveLetterNickname";
const MAX_ROOM_CODE_LENGTH = 12;

let socket = null;
let snapshot = null;
let pendingCard = null;
let pendingTarget = null;
let lastActionSeq = 0;
let lastRoundNumber = null;
let actionMode = "join";
let manualClose = false;
let reconnectAttempts = 0;
let reconnectTimer = null;
let turnDeadline = 0;
let log = [];

function getStored(key) {
  try { return sessionStorage.getItem(key); } catch { return null; }
}
function setStored(key, value) {
  try {
    if (value === null) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, value);
  } catch { /* private browsing restrictions */ }
}
let sessionToken = getStored(STORAGE_TOKEN);
if (!sessionToken) {
  sessionToken = (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`);
  setStored(STORAGE_TOKEN, sessionToken);
}

function showView(id) { views.forEach(view => view.classList.toggle("hidden", view.id !== id)); }
function send(type, values = {}) {
  if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({type, ...values}));
}
function toast(message) {
  const el = $("#toast");
  el.textContent = message;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 2200);
}
function escapeHtml(value) {
  const div = document.createElement("div");
  div.textContent = String(value);
  return div.innerHTML;
}
function statusText(status) { return status === "No Protection" ? "Active" : status; }
function isMyTurn() { return snapshot?.phase === "PLAYING" && snapshot.currIndex === snapshot.posInList; }

$("#rule-cards").innerHTML = cards.map(card => `<article class="rule-card"><div class="rule-value">${card.value}</div><div><h3>${card.name}</h3><small>${card.count} IN DECK</small><p>${card.text}</p></div></article>`).join("");
const rules = $("#rules-dialog");
$$('[data-open-rules]').forEach(button => button.addEventListener("click", () => rules.showModal()));
$("#close-rules").addEventListener("click", () => rules.close());
rules.addEventListener("click", event => { if (event.target === rules) rules.close(); });

function resetAction() {
  pendingCard = null;
  pendingTarget = null;
  $("#target-picker").classList.add("hidden");
  $("#guess-picker").classList.add("hidden");
}

function resetClientState() {
  snapshot = null;
  log = [];
  lastActionSeq = 0;
  lastRoundNumber = null;
  turnDeadline = 0;
  resetAction();
  $("#room-badge").classList.add("hidden");
  $("#turn-timer").textContent = "";
}

function clearRoomStorage() {
  setStored(STORAGE_ROOM, null);
}

function updateTurnTimerDisplay() {
  const el = $("#turn-timer");
  if (!snapshot || snapshot.phase !== "PLAYING" || !turnDeadline) {
    el.textContent = "";
    return;
  }
  const seconds = Math.max(0, Math.ceil((turnDeadline - Date.now()) / 1000));
  el.textContent = seconds > 0 ? `Auto-play in ${seconds}s` : "Auto-playing…";
}
setInterval(updateTurnTimerDisplay, 500);

function closeSocketForLeave() {
  manualClose = true;
  clearTimeout(reconnectTimer);
  if (socket) {
    send("leave");
    const old = socket;
    socket = null;
    try { old.close(1000, "leave"); } catch { /* already closed */ }
  }
}

function leaveTable() {
  closeSocketForLeave();
  clearRoomStorage();
  resetClientState();
  showView("welcome");
  refreshRooms();
}

$$(".leave").forEach(button => button.addEventListener("click", leaveTable));

function connect(mode, roomCode, nickname, options = {}) {
  clearTimeout(reconnectTimer);
  manualClose = false;
  if (!options.reconnecting) reconnectAttempts = 0;
  const old = socket;
  const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
  socket = ws;
  if (old) {
    try { old.close(); } catch { /* already closed */ }
  }
  resetClientState();
  showView("welcome");
  $("#form-error").textContent = "Connecting…";

  ws.addEventListener("open", () => {
    if (socket !== ws) return;
    ws.send(JSON.stringify({
      type: "join",
      nickname,
      roomCode,
      mode,
      sessionToken,
      public: $("#public-table").checked
    }));
  });
  ws.addEventListener("message", event => {
    if (socket !== ws) return;
    try { handleMessage(JSON.parse(event.data)); }
    catch { $("#form-error").textContent = "Received an invalid server message."; }
  });
  ws.addEventListener("error", () => {
    if (socket !== ws) return;
    $("#form-error").textContent = "Could not connect to the game server.";
  });
  ws.addEventListener("close", () => {
    if (socket !== ws) return;
    socket = null;
    if (manualClose) return;
    const activeRoom = getStored(STORAGE_ROOM);
    const name = getStored(STORAGE_NAME);
    resetClientState();
    if (activeRoom && name && reconnectAttempts < 3) {
      reconnectAttempts += 1;
      $("#form-error").textContent = "Connection lost. Reconnecting…";
      showView("welcome");
      reconnectTimer = setTimeout(
        () => connect("join", activeRoom, name, {reconnecting: true}),
        1000 * reconnectAttempts
      );
      return;
    }
    clearRoomStorage();
    showView("welcome");
    $("#form-error").textContent = "Connection closed. You can join again.";
    refreshRooms();
  });
}

$$('#join-form button[type="submit"]').forEach(button => button.addEventListener("click", () => actionMode = button.dataset.mode));
$("#join-form").addEventListener("submit", event => {
  event.preventDefault();
  const nickname = $("#nickname").value.trim();
  const roomCode = $("#room-code").value.trim().toUpperCase();
  const mode = actionMode || "join";
  if (!nickname) {
    $("#form-error").textContent = "Enter a player name.";
    $("#nickname").focus();
    return;
  }
  if (mode !== "quick" && !/^[A-Z0-9]{1,12}$/.test(roomCode)) {
    $("#form-error").textContent = "Enter an alphanumeric room code.";
    $("#room-code").focus();
    return;
  }
  setStored(STORAGE_NAME, nickname);
  clearRoomStorage();
  connect(mode, roomCode, nickname);
});

$("#room-code").addEventListener("input", event => {
  event.target.value = event.target.value.toUpperCase().replace(/[^A-Z0-9]/g, "");
});

async function refreshRooms() {
  const container = $("#public-rooms");
  try {
    const response = await fetch("/api/rooms", {cache: "no-store"});
    if (!response.ok) throw new Error("unavailable");
    const data = await response.json();
    const rooms = data.rooms || [];
    if (!rooms.length) {
      container.innerHTML = '<p class="empty-note">None open right now.</p>';
      return;
    }
    container.innerHTML = rooms.map(room => `
      <div class="public-row">
        <div><b>${escapeHtml(room.code)}</b><small>${escapeHtml(room.host)} · ${room.players}/${room.maxPlayers} players</small></div>
        <button type="button" class="secondary join-public" data-room="${escapeHtml(room.code)}" ${room.full ? "disabled" : ""}>${room.full ? "Full" : "Join"}</button>
      </div>`).join("");
    $$(".join-public").forEach(button => button.addEventListener("click", () => {
      const nickname = $("#nickname").value.trim();
      if (!nickname) {
        $("#form-error").textContent = "Enter a player name first.";
        $("#nickname").focus();
        return;
      }
      setStored(STORAGE_NAME, nickname);
      clearRoomStorage();
      connect("join", button.dataset.room, nickname);
    }));
  } catch {
    container.innerHTML = '<p class="empty-note">Unable to load public tables.</p>';
  }
}
$("#refresh-rooms").addEventListener("click", refreshRooms);
setInterval(() => {
  if (!$("#welcome").classList.contains("hidden")) refreshRooms();
}, 5000);

$("#copy-code").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(snapshot.roomCode);
    toast("Room code copied");
  } catch {
    toast(`Room code: ${snapshot.roomCode}`);
  }
});
$("#copy-link").addEventListener("click", async () => {
  const link = `${location.origin}/?room=${encodeURIComponent(snapshot.roomCode)}`;
  try {
    await navigator.clipboard.writeText(link);
    toast("Invite link copied");
  } catch {
    toast(link);
  }
});
$("#start-game").addEventListener("click", () => send("start"));

function handleMessage(message) {
  if (message.type === "action_error") {
    toast(message.message || "That action is not allowed.");
    resetAction();
    if (snapshot?.phase === "PLAYING") {
      $("#action-prompt").textContent = isMyTurn() ? "Choose a card to play" : "Watch closely. Every card tells a story.";
    }
    return;
  }
  if (message.type === "error" || message.type === "room_closed") {
    manualClose = true;
    clearTimeout(reconnectTimer);
    clearRoomStorage();
    resetClientState();
    const text = message.message || "Connection error";
    const old = socket;
    socket = null;
    try { old?.close(); } catch { /* already closed */ }
    showView("welcome");
    $("#form-error").textContent = text;
    refreshRooms();
    return;
  }
  if (message.type !== "snapshot") return;

  const previousRound = lastRoundNumber;
  snapshot = message;
  reconnectAttempts = 0;
  const roomCode = message.roomCode;
  setStored(STORAGE_ROOM, roomCode);
  if (message.nameList?.[message.posInList]) setStored(STORAGE_NAME, message.nameList[message.posInList]);

  $("#room-badge").textContent = `ROOM ${roomCode}`;
  $("#room-badge").classList.remove("hidden");

  if (lastRoundNumber !== null && previousRound !== message.roundNumber) {
    log = [];
    lastActionSeq = 0;
    resetAction();
  }
  lastRoundNumber = message.roundNumber;

  if (message.actionSeq > lastActionSeq && message.lastAction) {
    addActionToLog(message.lastAction);
    resetAction();
  }
  lastActionSeq = Math.max(lastActionSeq, message.actionSeq || 0);

  if (message.phase === "PLAYING" && message.turnSecondsLeft != null) {
    turnDeadline = Date.now() + Number(message.turnSecondsLeft) * 1000;
  } else {
    turnDeadline = 0;
  }
  updateTurnTimerDisplay();

  if (message.phase === "LOBBY") renderLobby();
  else if (message.phase === "GAME_ENDED") renderEnd();
  else renderGame();
}

function renderLobby() {
  showView("lobby");
  $("#lobby-code").textContent = snapshot.roomCode;
  $("#lobby-kicker").textContent = snapshot.isPublic ? "PUBLIC TABLE" : "PRIVATE TABLE";
  $("#lobby-subtitle").textContent = snapshot.isPublic
    ? "This table is listed publicly. Others can join until four players are seated."
    : "Share the code or invite link with up to three friends.";
  const connected = snapshot.connected || snapshot.nameList.map(() => true);
  $("#lobby-players").innerHTML = snapshot.nameList.map((name, index) => {
    const isConnected = connected[index] !== false;
    const role = index === 0 ? "HOST" : "READY";
    const status = isConnected ? role : `${role} · RECONNECTING`;
    return `<div class="lobby-player ${isConnected ? "" : "disconnected"}"><b>${escapeHtml(name)}</b><small>${status}</small></div>`;
  }).join("");
  $("#lobby-message").textContent = snapshot.message || "";
  $("#start-game").classList.toggle("hidden", !snapshot.canStart);
  const waiting = $("#waiting-text");
  waiting.classList.toggle("hidden", snapshot.canStart);
  if (!snapshot.canStart) {
    const allConnected = connected.every(Boolean);
    if (snapshot.nameList.length < 2) waiting.textContent = "Waiting for at least one more player…";
    else if (!allConnected) waiting.textContent = "Waiting for reconnecting players…";
    else waiting.textContent = "Waiting for the host to begin…";
  }
}

function addActionToLog(action) {
  log.push({text: action.message || `${action.cardName} was played.`, secret: false});
  if (action.revealCard) log.push({text: `Private: their card is ${action.revealCard}.`, secret: true});
  if (action.drawnCard) log.push({text: `Private: new card drawn — ${action.drawnCard}.`, secret: true});
  if (action.showComparison && action.heldCard && action.targetCard) log.push({text: `Private comparison: ${action.heldCard} vs ${action.targetCard}.`, secret: true});
  if (action.showSwapFaces && action.heldCard && action.targetCard) log.push({text: `Private trade: ${action.heldCard} ↔ ${action.targetCard}.`, secret: true});
}

function renderGame() {
  showView("game");
  $("#table-kind").textContent = snapshot.isPublic ? "PUBLIC TABLE" : "PRIVATE TABLE";
  $("#game-code").textContent = snapshot.roomCode;
  $("#deck-count").textContent = snapshot.remainingCount;
  const connected = snapshot.connected || snapshot.nameList.map(() => true);
  const currentName = snapshot.nameList[snapshot.currIndex];
  $("#turn-title").textContent = isMyTurn() ? "Your move, courtier" : `${currentName}'s turn`;
  $("#action-prompt").textContent = isMyTurn() ? "Choose a card to play" : "Watch closely. Every card tells a story.";
  $("#players").innerHTML = snapshot.nameList.map((name, index) => {
    const status = snapshot.playerStatus[index];
    const discards = snapshot.discardPiles[index].map(card => card[0]).join(", ") || "None";
    const offline = connected[index] === false ? '<span class="offline">OFFLINE</span>' : "";
    return `<article class="player ${index === snapshot.currIndex ? "current" : ""} ${index === snapshot.posInList ? "me" : ""} ${connected[index] === false ? "is-offline" : ""}"><div class="player-row"><b>${escapeHtml(name)}</b><span>♥ ${snapshot.winningTokenCountList[index]}</span></div><span class="status ${status.toLowerCase().replace(" ", "-")}">${statusText(status)}</span>${offline}<div class="discards">Played: ${escapeHtml(discards)}</div></article>`;
  }).join("");
  $("#hand").innerHTML = snapshot.handName.map((name, index) => `<button class="card" data-card="${index}" ${!isMyTurn() ? "disabled" : ""}><img src="/images/${encodeURIComponent(name)}.png" alt="${name} card"><span>${cards.find(card => card.name === name)?.value || ""} · ${name}</span></button>`).join("");
  $$("[data-card]").forEach(button => button.addEventListener("click", () => chooseCard(Number(button.dataset.card))));
  $("#game-log").innerHTML = log.slice().reverse().map(item => `<div class="log-entry ${item.secret ? "secret" : ""}">${escapeHtml(item.text)}</div>`).join("") || '<p class="log-entry">The round has begun.</p>';
}

function legalTargets(cardName) {
  return snapshot.nameList.map((_, index) => index).filter(index => snapshot.playerStatus[index] === "No Protection" && (index !== snapshot.posInList || cardName === "Prince"));
}
function chooseCard(index) {
  const name = snapshot.handName[index];
  if (snapshot.handName.includes("Countess") && (snapshot.handName.includes("Prince") || snapshot.handName.includes("King")) && name !== "Countess") {
    toast("You must play the Countess");
    return;
  }
  pendingCard = index;
  if (["Guard", "Priest", "Baron", "Prince", "King"].includes(name) && legalTargets(name).length) {
    const buttons = legalTargets(name).map(target => `<button class="target-button" data-target="${target}">${escapeHtml(snapshot.nameList[target])}</button>`).join("");
    $("#target-picker div").innerHTML = buttons;
    $("#target-picker").classList.remove("hidden");
    $$("[data-target]").forEach(button => button.addEventListener("click", () => chooseTarget(Number(button.dataset.target))));
  } else {
    playCard(-1, -1);
  }
}
function chooseTarget(index) {
  pendingTarget = index;
  $("#target-picker").classList.add("hidden");
  if (snapshot.handName[pendingCard] === "Guard") $("#guess-picker").classList.remove("hidden");
  else playCard(index, -1);
}
function playCard(targetIndex, guess) {
  if (pendingCard === null) return;
  send("action", {cardIndex: pendingCard, targetIndex, guess});
  $("#action-prompt").textContent = "Your message is on its way…";
}
$(".guess-buttons").innerHTML = cards.filter(card => card.value >= 2).map(card => `<button data-guess="${card.value}" title="${card.name}">${card.value}</button>`).join("");
$$("[data-guess]").forEach(button => button.addEventListener("click", () => playCard(pendingTarget, Number(button.dataset.guess))));
$$(".cancel-action").forEach(button => button.addEventListener("click", resetAction));

function renderEnd() {
  showView("end");
  const winners = snapshot.winners || [];
  $("#winner-title").textContent = winners.length === 1 ? `${winners[0]} wins the round` : winners.length > 1 ? `${winners.join(" & ")} share the victory` : "Round complete";
  $("#winner-detail").textContent = "The Princess has received the letter.";
  const connected = snapshot.connected || snapshot.nameList.map(() => true);
  $("#final-scores").innerHTML = snapshot.nameList.map((name, index) => `<div class="score-row"><span>${escapeHtml(name)}${connected[index] === false ? " (offline)" : ""}${snapshot.finalHands[index]?.[0] ? ` · ${snapshot.finalHands[index][0]}` : ""}</span><span>♥ ${snapshot.winningTokenCountList[index]}</span></div>`).join("");
  const votes = new Set(snapshot.rematchVotes || []);
  const ready = Boolean(snapshot.rematchReady) || votes.has(snapshot.posInList);
  const button = $("#rematch");
  button.disabled = ready;
  button.textContent = ready ? "Ready — waiting for others" : "Ready for another round";
  const connectedIndices = snapshot.nameList.map((_, index) => index).filter(index => connected[index] !== false);
  const waitingNames = connectedIndices.filter(index => !votes.has(index)).map(index => snapshot.nameList[index]);
  const readyNames = [...votes].filter(index => index < snapshot.nameList.length).map(index => snapshot.nameList[index]);
  $("#rematch-wait").textContent = waitingNames.length ? `Waiting for: ${waitingNames.join(", ")}` : "Everyone is ready!";
  $("#rematch-status").textContent = readyNames.length ? `Ready: ${readyNames.join(", ")}` : "";
}
$("#rematch").addEventListener("click", () => {
  if (!snapshot || !snapshot.rematchReady) send("rematch");
});

const inviteRoom = new URLSearchParams(location.search).get("room");
const savedName = getStored(STORAGE_NAME);
if (savedName) $("#nickname").value = savedName;
if (inviteRoom) {
  $("#room-code").value = inviteRoom.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, MAX_ROOM_CODE_LENGTH);
  actionMode = "join";
}
refreshRooms();

const activeRoom = getStored(STORAGE_ROOM);
if (activeRoom && !inviteRoom && savedName) {
  $("#nickname").value = savedName;
  $("#room-code").value = activeRoom;
  connect("join", activeRoom, savedName);
}
