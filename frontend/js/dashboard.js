
/* =========================================
   DARE2MATE - USER DASHBOARD
   Profile, Statistics, Game History,
   IST Dates, Notifications and PGN Details
========================================= */

document.addEventListener("DOMContentLoaded", () => {

    const API_BASE_URL = ["localhost", "127.0.0.1"].includes(window.location.hostname)
    ? "http://127.0.0.1:8000/api"
    : "https://dare2mate.onrender.com/api";
    
    const TOKEN_KEY = "dare2mate_token";
    const IST_TIME_ZONE = "Asia/Kolkata";
    const LICHESS_PROFILE_URL = "https://lichess.org/@/AK_314285714";

    const token = localStorage.getItem(TOKEN_KEY);

    // =====================================
    // AUTHENTICATION
    // =====================================

    if (!token) {
        window.location.href = "index.html";
        return;
    }

    // =====================================
    // DOM ELEMENTS
    // =====================================

    const elements = {
        profileDisplayName: document.getElementById("profileDisplayName"),
        profileUsername: document.getElementById("profileUsername"),
        profileJoinDate: document.getElementById("profileJoinDate"),
        ownerChallengeStatus: document.getElementById("ownerChallengeStatus"),
        ownerLichessProfileLink: document.getElementById("ownerLichessProfileLink"),

        totalGames: document.getElementById("totalGames"),
        totalWins: document.getElementById("totalWins"),
        totalLosses: document.getElementById("totalLosses"),
        totalDraws: document.getElementById("totalDraws"),
        currentWinStreak: document.getElementById("currentWinStreak"),
        bestWinStreak: document.getElementById("bestWinStreak"),

        gameHistoryBody: document.getElementById("gameHistoryBody"),
        historyLoading: document.getElementById("historyLoading"),
        historyError: document.getElementById("historyError"),

        gameResultFilter: document.getElementById("gameResultFilter"),
        gameOpponentFilter: document.getElementById("gameOpponentFilter"),

        refreshHistoryButton: document.getElementById("refreshHistoryButton"),
        previousHistoryPage: document.getElementById("previousHistoryPage"),
        nextHistoryPage: document.getElementById("nextHistoryPage"),
        historyPageInformation: document.getElementById("historyPageInformation"),

        dashboardNotificationList:
            document.getElementById("dashboardNotificationList"),

        dashboardUnreadCount:
            document.getElementById("dashboardUnreadCount"),

        refreshNotificationsButton:
            document.getElementById("refreshNotificationsButton"),

        gameDetailsModal: document.getElementById("gameDetailsModal"),
        gameDetailsTitle: document.getElementById("gameDetailsTitle"),
        gameDetailsContent: document.getElementById("gameDetailsContent"),
        gamePGN: document.getElementById("gamePGN"),

        closeGameDetailsButton:
            document.getElementById("closeGameDetailsButton"),

        copyPGNButton: document.getElementById("copyPGNButton"),
        dashboardLogoutButton:
            document.getElementById("dashboardLogoutButton")
    };

    // =====================================
    // APPLICATION STATE
    // =====================================

    let currentProfile = null;
    let allGames = [];
    let filteredGames = [];
    let notifications = [];

    let currentPage = 1;
    const PAGE_SIZE = 10;

    let currentPGN = "";

    // =====================================
    // API REQUEST
    // =====================================

    async function apiRequest(endpoint, options = {}) {

        const headers = {
            "Authorization": `Token ${token}`,
            ...options.headers
        };

        if (options.body && !headers["Content-Type"]) {
            headers["Content-Type"] = "application/json";
        }

        const response = await fetch(`${API_BASE_URL}${endpoint}`, {
            ...options,
            headers
        });

        let data = {};

        try {
            data = await response.json();
        } catch {
            data = {};
        }

        if (response.status === 401 || response.status === 403) {

            if (response.status === 401) {
                localStorage.removeItem(TOKEN_KEY);
                sessionStorage.removeItem("dare2mate_username");

                window.location.href = "index.html";
            }

            throw new Error(
                data.detail || "You are not authorized to perform this action."
            );
        }

        if (!response.ok) {
            throw new Error(
                data.detail ||
                data.message ||
                "The request could not be completed."
            );
        }

        return data;
    }

    // =====================================
    // DATE AND TIME - INDIAN TIME ZONE
    // =====================================

    function formatIST(dateValue) {

        if (!dateValue) {
            return "Not available";
        }

        const date = new Date(dateValue);

        if (Number.isNaN(date.getTime())) {
            return "Not available";
        }

        return new Intl.DateTimeFormat("en-IN", {
            timeZone: IST_TIME_ZONE,
            day: "2-digit",
            month: "short",
            year: "numeric"
        }).format(date);
    }

    function formatISTTime(dateValue) {

        if (!dateValue) {
            return "";
        }

        const date = new Date(dateValue);

        if (Number.isNaN(date.getTime())) {
            return "";
        }

        return new Intl.DateTimeFormat("en-IN", {
            timeZone: IST_TIME_ZONE,
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
            hour12: true
        }).format(date);
    }

    function formatISTDateTime(dateValue) {

        if (!dateValue) {
            return "Not available";
        }

        const date = new Date(dateValue);

        if (Number.isNaN(date.getTime())) {
            return "Not available";
        }

        return `${formatIST(dateValue)} | ${formatISTTime(dateValue)} IST`;
    }

    function getGameDate(game) {
        return game.started_at || game.created_at || game.completed_at;
    }

    // =====================================
    // SAFE DOM HELPERS
    // =====================================

    function createElement(tag, className = "", text = "") {

        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        element.textContent = text;

        return element;
    }

    function setText(element, value) {

        if (element) {
            element.textContent = value ?? "";
        }
    }

    function showHistoryError(message) {

        if (!elements.historyError) {
            return;
        }

        elements.historyError.textContent = message;
        elements.historyError.hidden = false;
    }

    function hideHistoryError() {

        if (elements.historyError) {
            elements.historyError.hidden = true;
            elements.historyError.textContent = "";
        }
    }

    // =====================================
    // LOAD USER PROFILE
    // =====================================

    async function loadProfile() {

        try {

            const profile = await apiRequest("/accounts/profile/");

            currentProfile = profile;

            const displayName =
                profile.display_name ||
                profile.username ||
                "Player";

            setText(elements.profileDisplayName, displayName);
            setText(elements.profileUsername, `@${profile.username || ""}`);

            setText(
                elements.profileJoinDate,
                `Member since: ${formatIST(profile.date_joined)}`
            );

            const challengeUnlocked =
                profile.owner_challenge_unlocked === true;

            // =====================================
            // OWNER CHALLENGE STATUS
            // =====================================

            if (elements.ownerChallengeStatus) {

                if (challengeUnlocked) {

                    elements.ownerChallengeStatus.textContent =
                        "Owner Challenge Unlocked";

                    elements.ownerChallengeStatus.classList.add("unlocked");

                } else {

                    elements.ownerChallengeStatus.textContent =
                        "Owner Challenge Locked";

                    elements.ownerChallengeStatus.classList.remove("unlocked");
                }
            }

            // =====================================
            // OWNER LICHESS PROFILE LINK
            // Show only when owner challenge is unlocked.
            // =====================================

            if (elements.ownerLichessProfileLink) {

                const ownerLink = elements.ownerLichessProfileLink;

                ownerLink.href = LICHESS_PROFILE_URL;
                ownerLink.target = "_blank";
                ownerLink.rel = "noopener noreferrer";

                if (challengeUnlocked) {

                    // Make the link visible.
                    ownerLink.hidden = false;
                    ownerLink.removeAttribute("hidden");
                    ownerLink.style.display = "inline-flex";

                    ownerLink.setAttribute("aria-hidden", "false");

                } else {

                    // Hide the link while the challenge is locked.
                    ownerLink.hidden = true;
                    ownerLink.style.display = "none";

                    ownerLink.setAttribute("aria-hidden", "true");
                }
            }

            // =====================================
            // WIN STREAK STATISTICS
            // =====================================

            setText(
                elements.currentWinStreak,
                profile.current_win_streak ?? 0
            );

            setText(
                elements.bestWinStreak,
                profile.best_win_streak ?? 0
            );

            sessionStorage.setItem(
                "dare2mate_username",
                profile.username || ""
            );

        } catch (error) {

            console.error("Profile loading failed:", error);

            if (elements.profileDisplayName) {
                elements.profileDisplayName.textContent = "Unable to load profile";
            }

            // Never expose the owner profile link if profile loading fails.
            if (elements.ownerLichessProfileLink) {
                elements.ownerLichessProfileLink.hidden = true;
                elements.ownerLichessProfileLink.style.display = "none";
                elements.ownerLichessProfileLink.setAttribute(
                    "aria-hidden",
                    "true"
                );
            }

            throw error;
        }
    }

    // =====================================
    // NORMALIZE GAME HISTORY RESPONSE
    // =====================================

    function extractGames(data) {

        if (Array.isArray(data)) {
            return data;
        }

        if (data && Array.isArray(data.games)) {
            return data.games;
        }

        if (data && Array.isArray(data.results)) {
            return data.results;
        }

        return [];
    }

    // =====================================
    // LOAD GAME HISTORY
    // =====================================

    async function loadGameHistory() {

        if (elements.historyLoading) {
            elements.historyLoading.hidden = false;
            elements.historyLoading.textContent =
                "Loading your game history...";
        }

        hideHistoryError();

        try {

            const data = await apiRequest("/games/history/");

            allGames = extractGames(data);

            // Most recent games first.
            allGames.sort((a, b) => {
                const dateA = new Date(getGameDate(a) || 0).getTime();
                const dateB = new Date(getGameDate(b) || 0).getTime();

                return dateB - dateA;
            });

            calculateStatistics();

            applyGameFilters();

        } catch (error) {

            console.error("Game history loading failed:", error);

            showHistoryError(
                "Unable to load your game history. Please refresh and try again."
            );

            if (elements.gameHistoryBody) {

                elements.gameHistoryBody.replaceChildren(
                    createElement("tr", "", "")
                );

                const row = elements.gameHistoryBody.firstElementChild;

                const cell = createElement(
                    "td",
                    "empty-history",
                    "Unable to load game history."
                );

                cell.colSpan = 7;
                row.appendChild(cell);
            }

        } finally {

            if (elements.historyLoading) {
                elements.historyLoading.hidden = true;
            }
        }
    }

    // =====================================
    // CALCULATE STATISTICS
    // =====================================

    function calculateStatistics() {

        const stats = {
            total: allGames.length,
            wins: 0,
            losses: 0,
            draws: 0
        };

        allGames.forEach(game => {

            const result = String(game.result || "").toUpperCase();

            if (result === "WIN") {
                stats.wins++;
            } else if (result === "LOSS") {
                stats.losses++;
            } else if (result === "DRAW") {
                stats.draws++;
            }
        });

        setText(elements.totalGames, stats.total);
        setText(elements.totalWins, stats.wins);
        setText(elements.totalLosses, stats.losses);
        setText(elements.totalDraws, stats.draws);

        // Streak values come from the authenticated profile API.
        if (currentProfile) {

            setText(
                elements.currentWinStreak,
                currentProfile.current_win_streak ?? 0
            );

            setText(
                elements.bestWinStreak,
                currentProfile.best_win_streak ?? 0
            );
        }
    }

    // =====================================
    // GAME FILTERS
    // =====================================

    function applyGameFilters() {

        const resultFilter =
            elements.gameResultFilter?.value || "ALL";

        const opponentFilter =
            elements.gameOpponentFilter?.value || "ALL";

        filteredGames = allGames.filter(game => {

            const result = String(game.result || "").toUpperCase();
            const opponent = String(game.opponent_type || "").toUpperCase();

            const resultMatches =
                resultFilter === "ALL" ||
                result === resultFilter;

            const opponentMatches =
                opponentFilter === "ALL" ||
                opponent === opponentFilter;

            return resultMatches && opponentMatches;
        });

        currentPage = 1;

        renderGameHistory();
    }

    // =====================================
    // GAME RESULT BADGE
    // =====================================

    function createResultBadge(resultValue) {

        const result = String(resultValue || "PENDING").toUpperCase();

        let className = "pending";
        let label = "In Progress";

        if (result === "WIN") {
            className = "win";
            label = "Win";
        } else if (result === "LOSS") {
            className = "loss";
            label = "Loss";
        } else if (result === "DRAW") {
            className = "draw";
            label = "Draw";
        }

        return createElement(
            "span",
            `history-result ${className}`,
            label
        );
    }

    // =====================================
    // RENDER GAME HISTORY
    // =====================================

    function renderGameHistory() {

        if (!elements.gameHistoryBody) {
            return;
        }

        elements.gameHistoryBody.replaceChildren();

        if (!filteredGames.length) {

            const row = document.createElement("tr");

            const cell = createElement(
                "td",
                "empty-history",
                "No games found for the selected filters."
            );

            cell.colSpan = 7;
            row.appendChild(cell);

            elements.gameHistoryBody.appendChild(row);

            updatePagination();
            return;
        }

        const startIndex = (currentPage - 1) * PAGE_SIZE;

        const pageGames = filteredGames.slice(
            startIndex,
            startIndex + PAGE_SIZE
        );

        pageGames.forEach(game => {

            const row = document.createElement("tr");

            const gameId = game.id;

            const opponentType =
                String(game.opponent_type || "AI").toUpperCase();

            const opponentName =
                opponentType === "OWNER"
                    ? "Platform Owner"
                    : "Dare2Mate AI";

            const timeControl =
                game.time_control_minutes
                    ? `${game.time_control_minutes} + 0`
                    : "Not available";

            const status =
                String(game.status || "UNKNOWN").toUpperCase();

            const dateValue = getGameDate(game);

            const cells = [
                String(gameId ?? "—"),
                opponentName,
                timeControl
            ];

            cells.forEach(value => {
                row.appendChild(createElement("td", "", value));
            });

            const resultCell = document.createElement("td");

            resultCell.appendChild(createResultBadge(game.result));

            row.appendChild(resultCell);

            row.appendChild(
                createElement(
                    "td",
                    "history-status",
                    status
                )
            );

            const dateCell = document.createElement("td");

            dateCell.className = "history-date";
            dateCell.textContent = formatISTDateTime(dateValue);

            row.appendChild(dateCell);

            const detailsCell = document.createElement("td");

            const detailsButton = createElement(
                "button",
                "game-details-button",
                "View Details"
            );

            detailsButton.type = "button";

            detailsButton.addEventListener("click", () => {
                openGameDetails(gameId);
            });

            detailsCell.appendChild(detailsButton);
            row.appendChild(detailsCell);

            elements.gameHistoryBody.appendChild(row);
        });

        updatePagination();
    }

    // =====================================
    // PAGINATION
    // =====================================

    function updatePagination() {

        const totalPages = Math.max(
            1,
            Math.ceil(filteredGames.length / PAGE_SIZE)
        );

        if (currentPage > totalPages) {
            currentPage = totalPages;
        }

        setText(
            elements.historyPageInformation,
            `Page ${currentPage} of ${totalPages}`
        );

        if (elements.previousHistoryPage) {
            elements.previousHistoryPage.disabled = currentPage <= 1;
        }

        if (elements.nextHistoryPage) {
            elements.nextHistoryPage.disabled = currentPage >= totalPages;
        }
    }

    // =====================================
    // GAME DETAILS
    // =====================================

    async function openGameDetails(gameId) {

        if (!gameId || !elements.gameDetailsModal) {
            return;
        }

        elements.gameDetailsModal.hidden = false;

        setText(
            elements.gameDetailsTitle,
            `Game #${gameId}`
        );

        setText(
            elements.gameDetailsContent,
            "Loading game details..."
        );

        currentPGN = "";

        setText(
            elements.gamePGN,
            "Loading PGN..."
        );

        try {

            const game = await apiRequest(
                `/games/${encodeURIComponent(gameId)}/`
            );

            renderGameDetails(game);

        } catch (error) {

            console.error("Game detail loading failed:", error);

            setText(
                elements.gameDetailsContent,
                "Unable to load this game's details."
            );

            setText(
                elements.gamePGN,
                "PGN is unavailable."
            );
        }
    }

    // =====================================
    // RENDER GAME DETAILS
    // =====================================

    function renderGameDetails(game) {

        const container = elements.gameDetailsContent;

        if (!container) {
            return;
        }

        container.replaceChildren();

        const detailGrid = createElement(
            "div",
            "game-detail-grid"
        );

        const details = [
            ["Game ID", game.id],
            ["Player", game.player_username || currentProfile?.username],
            [
                "Opponent",
                String(game.opponent_type || "AI").toUpperCase() === "OWNER"
                    ? "Platform Owner"
                    : "Dare2Mate AI"
            ],
            ["Player Color", game.player_color],
            [
                "Time Control",
                game.time_control_minutes
                    ? `${game.time_control_minutes} + 0`
                    : "Not available"
            ],
            ["Result", game.result],
            ["Status", game.status],
            ["End Reason", game.end_reason],
            [
                "Started",
                formatISTDateTime(game.started_at || game.created_at)
            ],
            ["Completed", formatISTDateTime(game.completed_at)]
        ];

        details.forEach(([label, value]) => {

            const item = createElement(
                "div",
                "game-detail-item"
            );

            item.appendChild(
                createElement("span", "", label)
            );

            item.appendChild(
                createElement(
                    "strong",
                    "",
                    value === null || value === undefined || value === ""
                        ? "Not available"
                        : String(value)
                )
            );

            detailGrid.appendChild(item);
        });

        container.appendChild(detailGrid);

        // Display recorded moves, if available.
        if (Array.isArray(game.moves) && game.moves.length) {

            const movesHeading = createElement(
                "h3",
                "",
                "Recorded Moves"
            );

            movesHeading.style.marginTop = "20px";
            movesHeading.style.color = "var(--text)";

            container.appendChild(movesHeading);

            const movesList = createElement("ol", "");

            game.moves.forEach(move => {

                const moveText = [
                    move.move_number ? `${move.move_number}.` : "",
                    move.mover || "",
                    move.san || move.uci || ""
                ].filter(Boolean).join(" ");

                movesList.appendChild(
                    createElement("li", "", moveText)
                );
            });

            movesList.style.paddingLeft = "22px";
            movesList.style.marginTop = "10px";

            container.appendChild(movesList);
        }

        currentPGN = game.pgn || "";

        setText(
            elements.gamePGN,
            currentPGN || "No PGN available for this game."
        );
    }

    // =====================================
    // CLOSE GAME DETAILS MODAL
    // =====================================

    function closeGameDetails() {

        if (elements.gameDetailsModal) {
            elements.gameDetailsModal.hidden = true;
        }
    }

    // =====================================
    // COPY PGN
    // =====================================

    async function copyPGN() {

        if (!currentPGN) {
            alert("No PGN is available to copy.");
            return;
        }

        try {

            await navigator.clipboard.writeText(currentPGN);

            const originalText = elements.copyPGNButton.textContent;

            elements.copyPGNButton.textContent = "Copied!";

            setTimeout(() => {
                elements.copyPGNButton.textContent = originalText;
            }, 1500);

        } catch (error) {

            console.error("PGN copy failed:", error);

            alert("Unable to copy PGN. Please copy it manually.");
        }
    }

    // =====================================
    // LOAD NOTIFICATIONS
    // =====================================

    async function loadNotifications() {

        if (!elements.dashboardNotificationList) {
            return;
        }

        elements.dashboardNotificationList.replaceChildren(
            createElement(
                "p",
                "dashboard-message",
                "Loading notifications..."
            )
        );

        try {

            const data = await apiRequest("/notifications/");

            notifications = Array.isArray(data.notifications)
                ? data.notifications
                : [];

            const unreadCount = Number(data.unread_count) || 0;

            setText(
                elements.dashboardUnreadCount,
                unreadCount
            );

            renderNotifications();

        } catch (error) {

            console.error("Notification loading failed:", error);

            elements.dashboardNotificationList.replaceChildren(
                createElement(
                    "p",
                    "dashboard-message error-message",
                    "Unable to load notifications. Please try again."
                )
            );
        }
    }

    // =====================================
    // SAFE NOTIFICATION LINKS
    // =====================================

    function getSafeNotificationLink(value) {

        if (!value || typeof value !== "string") {
            return null;
        }

        try {

            const url = new URL(value, window.location.origin);

            if (!["http:", "https:"].includes(url.protocol)) {
                return null;
            }

            return url.href;

        } catch {
            return null;
        }
    }

    // =====================================
    // RENDER NOTIFICATIONS
    // =====================================

    function renderNotifications() {

        const container = elements.dashboardNotificationList;

        if (!container) {
            return;
        }

        container.replaceChildren();

        if (!notifications.length) {

            container.appendChild(
                createElement(
                    "p",
                    "dashboard-message",
                    "You don't have any notifications yet."
                )
            );

            return;
        }

        notifications.forEach(notification => {

            const card = createElement(
                "article",
                `dashboard-notification-card${notification.is_read ? "" : " unread"}`
            );

            card.appendChild(
                createElement(
                    "h3",
                    "",
                    notification.subject || "Dare2Mate Notification"
                )
            );

            card.appendChild(
                createElement(
                    "p",
                    "",
                    notification.message || ""
                )
            );

            card.appendChild(
                createElement(
                    "span",
                    "dashboard-notification-date",
                    formatISTDateTime(notification.created_at)
                )
            );

            const safeLink = getSafeNotificationLink(
                notification.link_url
            );

            if (safeLink) {

                const link = createElement(
                    "a",
                    "dashboard-notification-link",
                    notification.notification_type === "OWNER_MATCH_INVITATION"
                        ? "Open Owner Match Invitation →"
                        : "Open Link →"
                );

                link.href = safeLink;

                if (new URL(safeLink).origin !== window.location.origin) {
                    link.target = "_blank";
                    link.rel = "noopener noreferrer";
                }

                card.appendChild(link);
            }

            if (!notification.is_read) {

                const markReadButton = createElement(
                    "button",
                    "dashboard-mark-read",
                    "Mark as read"
                );

                markReadButton.type = "button";

                markReadButton.addEventListener("click", async () => {

                    markReadButton.disabled = true;

                    try {

                        await apiRequest(
                            `/notifications/${encodeURIComponent(notification.id)}/read/`,
                            {
                                method: "POST"
                            }
                        );

                        notification.is_read = true;

                        await loadNotifications();

                    } catch (error) {

                        markReadButton.disabled = false;

                        console.error(
                            "Mark notification as read failed:",
                            error
                        );

                        alert(error.message);
                    }
                });

                card.appendChild(markReadButton);
            }

            container.appendChild(card);
        });
    }

    // =====================================
    // LOGOUT
    // =====================================

    async function logout() {

        if (elements.dashboardLogoutButton) {
            elements.dashboardLogoutButton.disabled = true;
        }

        try {

            await apiRequest("/accounts/logout/", {
                method: "POST"
            });

        } catch (error) {

            console.error("Logout request failed:", error);

        } finally {

            localStorage.removeItem(TOKEN_KEY);
            sessionStorage.removeItem("dare2mate_username");

            window.location.href = "index.html";
        }
    }

    // =====================================
    // EVENT LISTENERS
    // =====================================

    if (elements.gameResultFilter) {
        elements.gameResultFilter.addEventListener(
            "change",
            applyGameFilters
        );
    }

    if (elements.gameOpponentFilter) {
        elements.gameOpponentFilter.addEventListener(
            "change",
            applyGameFilters
        );
    }

    if (elements.refreshHistoryButton) {
        elements.refreshHistoryButton.addEventListener(
            "click",
            loadGameHistory
        );
    }

    if (elements.refreshNotificationsButton) {
        elements.refreshNotificationsButton.addEventListener(
            "click",
            loadNotifications
        );
    }

    if (elements.previousHistoryPage) {

        elements.previousHistoryPage.addEventListener("click", () => {

            if (currentPage > 1) {
                currentPage--;
                renderGameHistory();
            }
        });
    }

    if (elements.nextHistoryPage) {

        elements.nextHistoryPage.addEventListener("click", () => {

            const totalPages = Math.ceil(
                filteredGames.length / PAGE_SIZE
            );

            if (currentPage < totalPages) {
                currentPage++;
                renderGameHistory();
            }
        });
    }

    if (elements.closeGameDetailsButton) {
        elements.closeGameDetailsButton.addEventListener(
            "click",
            closeGameDetails
        );
    }

    if (elements.copyPGNButton) {
        elements.copyPGNButton.addEventListener(
            "click",
            copyPGN
        );
    }

    if (elements.gameDetailsModal) {

        elements.gameDetailsModal.addEventListener("click", event => {

            if (event.target === elements.gameDetailsModal) {
                closeGameDetails();
            }
        });
    }

    document.addEventListener("keydown", event => {

        if (
            event.key === "Escape" &&
            elements.gameDetailsModal &&
            !elements.gameDetailsModal.hidden
        ) {
            closeGameDetails();
        }
    });

    if (elements.dashboardLogoutButton) {
        elements.dashboardLogoutButton.addEventListener(
            "click",
            logout
        );
    }

    // =====================================
    // INITIALIZE DASHBOARD
    // =====================================

    async function initializeDashboard() {

        try {

            await loadProfile();

            // Load history and notifications independently.
            await Promise.all([
                loadGameHistory(),
                loadNotifications()
            ]);

        } catch (error) {

            console.error("Dashboard initialization failed:", error);
        }
    }

    initializeDashboard();

});
