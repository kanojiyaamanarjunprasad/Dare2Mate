
"use strict";

/* =========================================================
   DARE2MATE - ADMIN DASHBOARD
   ========================================================= */

const API_BASE_URL = ["localhost", "127.0.0.1"].includes(window.location.hostname)
    ? "http://127.0.0.1:8000/api"
    : "https://dare2mate.onrender.com/api";

const TOKEN_KEY = "dare2mate_token";
const IST_TIME_ZONE = "Asia/Kolkata";

const token = localStorage.getItem(TOKEN_KEY);

let allPlayers = [];
let currentGames = [];
let currentGamesPage = 1;
let nextGamesUrl = null;
let previousGamesUrl = null;
let currentGamesUrl = null;

/* =========================================================
   DOM HELPERS
   ========================================================= */

function getElement(id) {
    return document.getElementById(id);
}

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => {
        const entities = {
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#039;"
        };

        return entities[character];
    });
}

function formatIST(value) {
    if (!value) return "Not available";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
        return "Not available";
    }

    return new Intl.DateTimeFormat("en-IN", {
        timeZone: IST_TIME_ZONE,
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        hour12: true
    }).format(date);
}

function showError(message) {
    const element = getElement("adminError");

    if (element) {
        element.textContent = message;
        element.hidden = false;
    }
}

function clearError() {
    const element = getElement("adminError");

    if (element) {
        element.textContent = "";
        element.hidden = true;
    }
}

function showStatus(elementId, message, isError = false) {
    const element = getElement(elementId);

    if (element) {
        element.textContent = message;
        element.style.color = isError ? "#ff8585" : "#39b879";
    }
}

function setLoading(isLoading) {
    const element = getElement("adminLoading");

    if (element) {
        element.hidden = !isLoading;
    }
}

/* =========================================================
   API HELPER
   ========================================================= */

async function apiRequest(url, options = {}) {
    if (!token) {
        throw new Error("You are not logged in. Please log in again.");
    }

    const headers = {
        "Authorization": `Token ${token}`,
        "Accept": "application/json",
        ...options.headers
    };

    const requestOptions = { ...options };

    if (
        requestOptions.body &&
        typeof requestOptions.body !== "string"
    ) {
        headers["Content-Type"] = "application/json";
        requestOptions.body = JSON.stringify(requestOptions.body);
    }

    const response = await fetch(url, {
        ...requestOptions,
        headers
    });

    let data = {};

    try {
        data = await response.json();
    } catch {
        data = {};
    }

    if (response.status === 401) {
        localStorage.removeItem(TOKEN_KEY);
        sessionStorage.removeItem("dare2mate_username");
        window.location.href = "index.html";
        throw new Error("Your session has expired. Please log in again.");
    }

    if (response.status === 403) {
        throw new Error(
            "Access denied. Administrator permissions are required."
        );
    }

    if (!response.ok) {
        throw new Error(
            data.detail ||
            data.message ||
            data.error ||
            "The request could not be completed."
        );
    }

    return data;
}

/* =========================================================
   AUTHENTICATION
   ========================================================= */

async function verifyAdminAccess() {
    if (!token) {
        window.location.href = "index.html";
        return false;
    }

    const profile = await apiRequest(
        `${API_BASE_URL}/accounts/profile/`
    );

    const usernameElement = getElement("adminUsername");

    if (usernameElement) {
        usernameElement.textContent =
            profile.display_name || profile.username || "Administrator";
    }

    await apiRequest(
        `${API_BASE_URL}/accounts/admin/players/`
    );

    return true;
}

async function logoutAdmin() {
    try {
        await apiRequest(
            `${API_BASE_URL}/accounts/logout/`,
            { method: "POST" }
        );
    } catch (error) {
        console.error("Logout error:", error);
    } finally {
        localStorage.removeItem(TOKEN_KEY);
        sessionStorage.removeItem("dare2mate_username");
        window.location.href = "index.html";
    }
}

/* =========================================================
   PLAYER MANAGEMENT
   ========================================================= */

async function loadPlayers() {
    const data = await apiRequest(
        `${API_BASE_URL}/accounts/admin/players/`
    );

    allPlayers = Array.isArray(data.players)
        ? data.players
        : [];

    getElement("adminTotalPlayers").textContent =
        data.total_players ?? allPlayers.length;

    renderPlayers(allPlayers);
    populatePlayerSelects();

    return allPlayers;
}

function renderPlayers(players) {
    const tbody = getElement("adminPlayersTableBody");

    if (!tbody) return;

    tbody.replaceChildren();

    if (!players.length) {
        tbody.innerHTML = `
            <tr><td colspan="9">No players found.</td></tr>
        `;
        return;
    }

    players.forEach(player => {
        const row = document.createElement("tr");

        const challengeStatus = player.owner_challenge_completed
            ? "Completed"
            : player.owner_challenge_unlocked
                ? "Unlocked"
                : "Locked";

        row.innerHTML = `
            <td>${escapeHTML(player.id)}</td>
            <td>${escapeHTML(player.display_name || "—")}</td>
            <td>${escapeHTML(player.username)}</td>
            <td>${escapeHTML(formatIST(player.date_joined))}</td>
            <td>${player.is_active ? "Active" : "Inactive"}</td>
            <td>${escapeHTML(player.current_win_streak)}</td>
            <td>${escapeHTML(player.best_win_streak)}</td>
            <td>${escapeHTML(challengeStatus)}</td>
            <td>
                <button type="button" class="admin-secondary-button">
                    View Games
                </button>
            </td>
        `;

        row.querySelector("button").addEventListener("click", () => {
            getElement("gamePlayerFilter").value = player.username;
            switchAdminTab("games");
            loadGames(true);
        });

        tbody.appendChild(row);
    });
}

function searchPlayers() {
    const query = getElement("playerSearchInput")
        .value.trim().toLowerCase();

    const filteredPlayers = allPlayers.filter(player =>
        String(player.username || "").toLowerCase().includes(query) ||
        String(player.display_name || "").toLowerCase().includes(query)
    );

    renderPlayers(filteredPlayers);
}

function populatePlayerSelects() {
    const messageSelect = getElement("messageRecipient");
    const challengeSelect = getElement("challengeRecipient");

    messageSelect.innerHTML =
        '<option value="">Choose a player</option>';

    challengeSelect.innerHTML =
        '<option value="">Choose an eligible player</option>';

    allPlayers.forEach(player => {
        const option = document.createElement("option");

        option.value = String(player.id);
        option.textContent =
            `${player.username}${player.display_name ? ` (${player.display_name})` : ""}`;

        messageSelect.appendChild(option.cloneNode(true));

        if (
            player.owner_challenge_unlocked &&
            !player.owner_challenge_completed
        ) {
            challengeSelect.appendChild(option.cloneNode(true));
        }
    });
}

/* =========================================================
   GAME MANAGEMENT
   ========================================================= */

function getGameFilterUrl() {
    const player = getElement("gamePlayerFilter").value.trim();
    const result = getElement("gameResultFilter").value;
    const opponent = getElement("gameOpponentFilter").value;

    const params = new URLSearchParams();

    if (player) params.set("player", player);
    if (result) params.set("result", result);
    if (opponent) params.set("opponent_type", opponent);

    const query = params.toString();

    return `${API_BASE_URL}/games/admin/${query ? `?${query}` : ""}`;
}

async function loadGames(reset = false, url = null) {
    const tbody = getElement("adminGamesTableBody");

    if (!tbody) return;

    clearError();

    if (reset) {
        currentGamesPage = 1;
        url = getGameFilterUrl();
    }

    const requestUrl = url || currentGamesUrl || getGameFilterUrl();

    tbody.innerHTML = `
        <tr><td colspan="9">Loading games...</td></tr>
    `;

    try {
        const data = await apiRequest(requestUrl);

        currentGames = Array.isArray(data.results)
            ? data.results
            : Array.isArray(data)
                ? data
                : [];

        currentGamesUrl = requestUrl;
        nextGamesUrl = data.next || null;
        previousGamesUrl = data.previous || null;

        renderGames(currentGames);

        const pageInfo = getElement("adminGamePageInfo");

        if (pageInfo) {
            pageInfo.textContent = `Page ${currentGamesPage}`;
        }

        getElement("adminPreviousGames").disabled =
            !previousGamesUrl;

        getElement("adminNextGames").disabled =
            !nextGamesUrl;

        if (typeof data.count === "number") {
            const pageSize = currentGames.length || 1;
            const totalPages = Math.ceil(data.count / pageSize);

            if (pageInfo) {
                pageInfo.textContent =
                    `Page ${currentGamesPage} of ${totalPages}`;
            }
        }

    } catch (error) {
        tbody.innerHTML = `
            <tr>
                <td colspan="9">${escapeHTML(error.message)}</td>
            </tr>
        `;

        showError(error.message);
    }
}

function renderGames(games) {
    const tbody = getElement("adminGamesTableBody");

    tbody.replaceChildren();

    if (!games.length) {
        tbody.innerHTML = `
            <tr><td colspan="9">No games found.</td></tr>
        `;
        return;
    }

    games.forEach(game => {
        const row = document.createElement("tr");

        row.innerHTML = `
            <td>${escapeHTML(game.id)}</td>
            <td>
                ${escapeHTML(game.player_username || "Unknown")}
                ${game.player_display_name
                    ? `<br><small>${escapeHTML(game.player_display_name)}</small>`
                    : ""}
            </td>
            <td>${escapeHTML(game.opponent_type)}</td>
            <td>${escapeHTML(game.time_control_minutes)} min</td>
            <td>${escapeHTML(game.player_color)}</td>
            <td>${escapeHTML(game.status)}</td>
            <td>${escapeHTML(game.result)}</td>
            <td>${escapeHTML(formatIST(game.created_at))}</td>
            <td>
                <button type="button" class="admin-secondary-button">
                    Details
                </button>
            </td>
        `;

        row.querySelector("button").addEventListener("click", () => {
            loadGameDetails(game.id);
        });

        tbody.appendChild(row);
    });
}

async function loadAllGamesForStatistics() {
    let url = `${API_BASE_URL}/games/admin/`;
    let totalCompleted = 0;
    let totalActive = 0;
    let totalGames = 0;

    try {
        while (url) {
            const data = await apiRequest(url);

            const games = Array.isArray(data.results)
                ? data.results
                : Array.isArray(data)
                    ? data
                    : [];

            totalGames = typeof data.count === "number"
                ? data.count
                : totalGames + games.length;

            games.forEach(game => {
                if (game.status === "COMPLETED") {
                    totalCompleted++;
                }

                if (game.status === "ACTIVE") {
                    totalActive++;
                }
            });

            url = data.next || null;
        }

        getElement("adminTotalGames").textContent = totalGames;
        getElement("adminCompletedGames").textContent = totalCompleted;
        getElement("adminActiveGames").textContent = totalActive;

    } catch (error) {
        console.error("Game statistics error:", error);
    }
}

function applyGameFilters() {
    loadGames(true);
}

function clearGameFilters() {
    getElement("gamePlayerFilter").value = "";
    getElement("gameResultFilter").value = "";
    getElement("gameOpponentFilter").value = "";

    loadGames(true);
}

function loadNextGamePage() {
    if (!nextGamesUrl) return;

    currentGamesPage++;
    loadGames(false, nextGamesUrl);
}

function loadPreviousGamePage() {
    if (!previousGamesUrl) return;

    currentGamesPage--;
    loadGames(false, previousGamesUrl);
}

/* =========================================================
   GAME DETAILS AND PGN
   ========================================================= */

async function loadGameDetails(gameId) {
    const modal = getElement("adminGameDetailsModal");
    const content = getElement("adminGameDetailsContent");
    const pgnElement = getElement("adminGamePGN");

    content.textContent = "Loading game details...";
    pgnElement.value = "";
    modal.hidden = false;

    try {
        const game = await apiRequest(
            `${API_BASE_URL}/games/admin/${gameId}/`
        );

        getElement("adminGameDetailsTitle").textContent =
            `Game #${game.id}`;

        const moves = Array.isArray(game.moves) ? game.moves : [];

        const moveRows = moves.map(move => `
            <tr>
                <td>${escapeHTML(move.ply_number)}</td>
                <td>${escapeHTML(move.move_number)}</td>
                <td>${escapeHTML(move.mover)}</td>
                <td>${escapeHTML(move.san)}</td>
                <td>${escapeHTML(move.uci)}</td>
                <td>${escapeHTML(formatIST(move.played_at))}</td>
            </tr>
        `).join("");

        content.innerHTML = `
            <div class="admin-game-detail-grid">
                <p><strong>Player:</strong> ${escapeHTML(game.player_username)}</p>
                <p><strong>Opponent:</strong> ${escapeHTML(game.opponent_type)}</p>
                <p><strong>Colour:</strong> ${escapeHTML(game.player_color)}</p>
                <p><strong>Time Control:</strong> ${escapeHTML(game.time_control_minutes)} minutes</p>
                <p><strong>Status:</strong> ${escapeHTML(game.status)}</p>
                <p><strong>Result:</strong> ${escapeHTML(game.result)}</p>
                <p><strong>End Reason:</strong> ${escapeHTML(game.end_reason || "—")}</p>
                <p><strong>Created:</strong> ${escapeHTML(formatIST(game.created_at))}</p>
                <p><strong>Started:</strong> ${escapeHTML(formatIST(game.started_at))}</p>
                <p><strong>Completed:</strong> ${escapeHTML(formatIST(game.completed_at))}</p>
                <p><strong>Moves:</strong> ${moves.length}</p>
            </div>

            <h3>Move History</h3>

            <div class="admin-table-container">
                <table class="admin-table">
                    <thead>
                        <tr>
                            <th>Ply</th>
                            <th>Move Number</th>
                            <th>Mover</th>
                            <th>SAN</th>
                            <th>UCI</th>
                            <th>Played At (IST)</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${moveRows || `
                            <tr><td colspan="6">No moves recorded.</td></tr>
                        `}
                    </tbody>
                </table>
            </div>
        `;

        pgnElement.value = game.pgn || "";

    } catch (error) {
        content.textContent = error.message;
        showError(error.message);
    }
}

function closeGameModal() {
    getElement("adminGameDetailsModal").hidden = true;
}

async function copyGamePGN() {
    const pgn = getElement("adminGamePGN").value;

    if (!pgn) {
        showError("No PGN is available to copy.");
        return;
    }

    try {
        await navigator.clipboard.writeText(pgn);
        alert("Game PGN copied successfully.");
    } catch {
        getElement("adminGamePGN").select();
        document.execCommand("copy");
        alert("Game PGN copied.");
    }
}

/* =========================================================
   ADMIN MESSAGING
   ========================================================= */

async function sendPlayerMessage(event) {
    event.preventDefault();

    const recipientId = getElement("messageRecipient").value;
    const subject = getElement("adminMessageSubject").value.trim();
    const message = getElement("adminMessageText").value.trim();
    const linkUrl = getElement("adminMessageLink").value.trim();

    if (!recipientId || !subject || !message) {
        showStatus(
            "adminMessageStatus",
            "Please complete the recipient, subject and message.",
            true
        );
        return;
    }

    const button = event.submitter ||
        getElement("adminMessageForm").querySelector(
            'button[type="submit"]'
        );

    button.disabled = true;

    try {
        const response = await apiRequest(
            `${API_BASE_URL}/notifications/admin/send-message/`,
            {
                method: "POST",
                body: {
                    recipient_id: Number(recipientId),
                    subject,
                    message,
                    link_url: linkUrl
                }
            }
        );

        showStatus(
            "adminMessageStatus",
            response.message || "Notification sent successfully."
        );

        getElement("adminMessageForm").reset();
        await loadNotificationHistory();

    } catch (error) {
        showStatus("adminMessageStatus", error.message, true);
    } finally {
        button.disabled = false;
    }
}

async function loadNotificationHistory() {
    try {
        const data = await apiRequest(
            `${API_BASE_URL}/notifications/admin/history/`
        );

        console.info(
            "Admin notification history loaded:",
            data.total_notifications ?? 0
        );

    } catch (error) {
        console.error("Notification history error:", error);
    }
}

/* =========================================================
   OWNER CHALLENGE INVITATIONS
   ========================================================= */

async function createOwnerInvitation() {
    const playerId = getElement("challengeRecipient").value;

    if (!playerId) {
        showStatus(
            "ownerInvitationStatus",
            "Please select an eligible player.",
            true
        );
        return;
    }

    const button = getElement("createOwnerInvitation");
    button.disabled = true;

    try {
        const response = await apiRequest(
            `${API_BASE_URL}/notifications/admin/create-invitation/`,
            {
                method: "POST",
                body: {
                    invited_player_id: Number(playerId)
                }
            }
        );

        const invitationUrl = response.invitation_url;

        showStatus(
            "ownerInvitationStatus",
            invitationUrl
                ? `Invitation created successfully: ${invitationUrl}`
                : response.message || "Invitation created successfully."
        );

        if (invitationUrl) {
            try {
                await navigator.clipboard.writeText(invitationUrl);
            } catch (error) {
                console.warn("Could not copy invitation URL:", error);
            }
        }

        await loadInvitations();

    } catch (error) {
        showStatus("ownerInvitationStatus", error.message, true);
    } finally {
        button.disabled = false;
    }
}

async function loadInvitations() {
    const tbody = getElement("adminInvitationsTableBody");

    try {
        const data = await apiRequest(
            `${API_BASE_URL}/notifications/admin/invitations/`
        );

        const invitations = Array.isArray(data.invitations)
            ? data.invitations
            : [];

        tbody.replaceChildren();

        if (!invitations.length) {
            tbody.innerHTML = `
                <tr><td colspan="5">No invitations found.</td></tr>
            `;
            return;
        }

        invitations.forEach(invitation => {
            const row = document.createElement("tr");

            row.innerHTML = `
                <td>${escapeHTML(invitation.invited_player_username)}</td>
                <td>#${escapeHTML(invitation.id)}</td>
                <td>${escapeHTML(invitation.status)}</td>
                <td>${escapeHTML(formatIST(invitation.created_at))}</td>
                <td>${escapeHTML(formatIST(invitation.expires_at))}</td>
            `;

            tbody.appendChild(row);
        });

    } catch (error) {
        tbody.innerHTML = `
            <tr><td colspan="5">${escapeHTML(error.message)}</td></tr>
        `;
    }
}

/* =========================================================
   DASHBOARD TABS
   ========================================================= */

function switchAdminTab(tabName) {
    const sections = {
        players: "playersAdminSection",
        games: "gamesAdminSection",
        messages: "messagesAdminSection",
        challenges: "challengesAdminSection"
    };

    Object.entries(sections).forEach(([name, id]) => {
        getElement(id).hidden = name !== tabName;
    });

    document.querySelectorAll(".admin-tab-button").forEach(button => {
        button.classList.toggle(
            "active",
            button.dataset.adminTab === tabName
        );
    });

    if (tabName === "games" && currentGames.length === 0) {
        loadGames(true);
    }

    if (tabName === "challenges") {
        loadInvitations();
    }

    if (tabName === "messages") {
        loadNotificationHistory();
    }
}

/* =========================================================
   DASHBOARD REFRESH
   ========================================================= */

async function refreshAdminDashboard() {
    clearError();
    setLoading(true);

    try {
        await Promise.all([
            loadPlayers(),
            loadGames(true),
            loadAllGamesForStatistics()
        ]);

    } catch (error) {
        showError(error.message);

    } finally {
        setLoading(false);
    }
}

/* =========================================================
   EVENT LISTENERS
   ========================================================= */

function registerAdminEventListeners() {
    getElement("adminLogoutButton").addEventListener(
        "click",
        logoutAdmin
    );

    getElement("refreshAdminDashboard").addEventListener(
        "click",
        refreshAdminDashboard
    );

    getElement("playerSearchInput").addEventListener(
        "input",
        searchPlayers
    );

    getElement("applyGameFilters").addEventListener(
        "click",
        applyGameFilters
    );

    getElement("clearGameFilters").addEventListener(
        "click",
        clearGameFilters
    );

    getElement("adminNextGames").addEventListener(
        "click",
        loadNextGamePage
    );

    getElement("adminPreviousGames").addEventListener(
        "click",
        loadPreviousGamePage
    );

    getElement("adminMessageForm").addEventListener(
        "submit",
        sendPlayerMessage
    );

    getElement("createOwnerInvitation").addEventListener(
        "click",
        createOwnerInvitation
    );

    getElement("closeAdminGameModal").addEventListener(
        "click",
        closeGameModal
    );

    getElement("copyAdminGamePGN").addEventListener(
        "click",
        copyGamePGN
    );

    getElement("adminGameDetailsModal").addEventListener(
        "click",
        event => {
            if (event.target.id === "adminGameDetailsModal") {
                closeGameModal();
            }
        }
    );

    document.querySelectorAll(".admin-tab-button").forEach(button => {
        button.addEventListener("click", () => {
            switchAdminTab(button.dataset.adminTab);
        });
    });
}

/* =========================================================
   INITIALIZATION
   ========================================================= */

async function initializeAdminDashboard() {
    try {
        if (!token) {
            window.location.href = "index.html";
            return;
        }

        setLoading(true);

        const hasAccess = await verifyAdminAccess();

        if (!hasAccess) return;

        registerAdminEventListeners();

        await refreshAdminDashboard();

    } catch (error) {
        showError(error.message);

        if (error.message.includes("Access denied")) {
            setTimeout(() => {
                window.location.href = "index.html";
            }, 2500);
        }

    } finally {
        setLoading(false);
    }
}

document.addEventListener(
    "DOMContentLoaded",
    initializeAdminDashboard
);