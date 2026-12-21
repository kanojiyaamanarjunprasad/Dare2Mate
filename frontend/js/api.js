/* =========================================
   DARE2MATE - BACKEND API CONNECTION
   ========================================= */

const isLocal = ["localhost", "127.0.0.1"].includes(window.location.hostname);
const API_BASE_URL = isLocal
    ? "http://127.0.0.1:8000/api"
    : "https://dare2mate.onrender.com/api";
    
const API = {
    // Account endpoints
    register: `${API_BASE_URL}/accounts/register/`,
    login: `${API_BASE_URL}/accounts/login/`,
    logout: `${API_BASE_URL}/accounts/logout/`,
    profile: `${API_BASE_URL}/accounts/profile/`,

    // Chess game endpoints
    games: `${API_BASE_URL}/games/`,
    gameHistory: `${API_BASE_URL}/games/history/`,

    gameDetail: (gameId) =>
        `${API_BASE_URL}/games/${gameId}/`,

    submitMove: (gameId) =>
        `${API_BASE_URL}/games/${gameId}/move/`,

    resignGame: (gameId) =>
        `${API_BASE_URL}/games/${gameId}/resign/`,

    // Player notification endpoints
    notifications: `${API_BASE_URL}/notifications/`,

    notificationRead: (notificationId) =>
        `${API_BASE_URL}/notifications/${notificationId}/read/`,

    // Admin notification endpoints
    adminSendMessage:
        `${API_BASE_URL}/notifications/admin/send-message/`,

    adminNotificationHistory:
        `${API_BASE_URL}/notifications/admin/history/`,

    adminCreateInvitation:
        `${API_BASE_URL}/notifications/admin/create-invitation/`,

    adminInvitations:
        `${API_BASE_URL}/notifications/admin/invitations/`
};


/* =========================================
   AUTHENTICATION TOKEN
   ========================================= */

function getAuthToken() {
    return localStorage.getItem("dare2mate_token");
}


/* =========================================
   GENERIC API REQUEST
   ========================================= */

async function apiRequest(url, options = {}, includeAuth = true) { // <-- CHANGED: Added includeAuth = true

    const token = includeAuth ? getAuthToken() : null; // <-- CHANGED: Only read token when includeAuth is true

    const headers = {
        "Content-Type": "application/json",
        ...(options.headers || {})
    };

    if (
        token &&
        token !== "null" &&       // <-- ADDED: Guard against literal "null"
        token !== "undefined" &&  // <-- ADDED: Guard against literal "undefined"
        !headers.Authorization
    ) {
        headers.Authorization = `Token ${token}`;
    }

    let response;

    try {
        response = await fetch(url, {
            ...options,
            headers
        });
    } catch (error) {
        throw new Error(
            "Cannot connect to the Dare2Mate server. " +
            "Please check that the backend is running."
        );
    }

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {

        if (response.status === 401 && includeAuth) {           // <-- ADDED: Auto-clear dead tokens on 401
            localStorage.removeItem("dare2mate_token");         // <-- ADDED
            sessionStorage.removeItem("dare2mate_username");    // <-- ADDED
        }                                                       // <-- ADDED

        let message =
            data.message ||
            data.detail ||
            data.non_field_errors?.[0];

        if (!message) {
            const firstError = Object.values(data)
                .flat()
                .find(value => typeof value === "string");

            message = firstError;
        }

        if (!message) {
            message = `Request failed (${response.status}).`;
        }

        throw new Error(message);
    }

    return data;
}


/* =========================================
   AUTHENTICATION CHECK
   ========================================= */

function requireAuthentication() {

    if (!getAuthToken()) {
        throw new Error("Please log in first.");
    }
}


/* =========================================
   ACCOUNT REGISTRATION
   ========================================= */

async function registerUser(username, password) {

    return apiRequest(
        API.register,
        {
            method: "POST",
            body: JSON.stringify({
                username,
                password
            })
        },
        false // <-- CHANGED: Do not send Authorization header on registration
    );
}


/* =========================================
   ACCOUNT LOGIN
   ========================================= */

async function loginUser(username, password) {

    const data = await apiRequest(
        API.login,
        {
            method: "POST",
            body: JSON.stringify({
                username,
                password
            })
        },
        false // <-- CHANGED: Do not send Authorization header on login
    );

    if (!data.token) {
        throw new Error(
            "Login succeeded but no authentication token was returned."
        );
    }

    localStorage.setItem(
        "dare2mate_token",
        data.token
    );

    return data;
}


/* =========================================
   USER PROFILE
   ========================================= */

async function getUserProfile() {

    requireAuthentication();

    return apiRequest(API.profile, {
        method: "GET"
    });
}


/* =========================================
   ACCOUNT LOGOUT
   ========================================= */

async function logoutUser() {

    const token = getAuthToken();

    if (!token) {
        return;
    }

    try {
        await apiRequest(API.logout, {
            method: "POST"
        });
    } finally {
        localStorage.removeItem("dare2mate_token");
        sessionStorage.removeItem("dare2mate_username");
    }
}


/* =========================================
   CREATE CHESS GAME
   ========================================= */

async function createChessGame(timeControlMinutes) {

    const allowedTimeControls = [5, 10, 20];

    if (!allowedTimeControls.includes(Number(timeControlMinutes))) {
        throw new Error(
            "Choose a valid time control: 5, 10 or 20 minutes."
        );
    }

    return apiRequest(API.games, {
        method: "POST",
        body: JSON.stringify({
            time_control_minutes: Number(timeControlMinutes)
        })
    });
}


/* =========================================
   SUBMIT PLAYER MOVE
   ========================================= */

async function submitChessMove(gameId, uci) {

    if (!gameId) {
        throw new Error("A valid game ID is required.");
    }

    if (!uci) {
        throw new Error("A valid chess move is required.");
    }

    return apiRequest(API.submitMove(gameId), {
        method: "POST",
        body: JSON.stringify({
            uci
        })
    });
}


/* =========================================
   GET GAME DETAILS
   ========================================= */

async function getChessGame(gameId) {

    if (!gameId) {
        throw new Error("A valid game ID is required.");
    }

    return apiRequest(API.gameDetail(gameId), {
        method: "GET"
    });
}


/* =========================================
   GET PLAYER GAME HISTORY
   ========================================= */

async function getGameHistory() {

    requireAuthentication();

    return apiRequest(API.gameHistory, {
        method: "GET"
    });
}


/* =========================================
   RESIGN CHESS GAME
   ========================================= */

async function resignChessGame(gameId) {

    if (!gameId) {
        throw new Error("A valid game ID is required.");
    }

    return apiRequest(API.resignGame(gameId), {
        method: "POST"
    });
}


/* =========================================
   RESIGN GAME DURING PAGE EXIT
   ========================================= */

// Uses fetch keepalive so the resignation request can
// continue while the browser is unloading the page.
//
// This function is intended for page-exit handling.
// It does not replace the normal resignChessGame()
// function used by buttons inside the lobby.

function resignChessGameOnExit(gameId) {

    const token = getAuthToken();

    if (!gameId || !token) {
        return Promise.resolve(false);
    }

    try {

        return fetch(API.resignGame(gameId), {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Token ${token}`
            },
            body: JSON.stringify({}),
            keepalive: true
        })
            .then(response => response.ok)
            .catch(error => {

                console.error(
                    "Page-exit resignation request failed:",
                    error
                );

                return false;
            });

    } catch (error) {

        console.error(
            "Could not start page-exit resignation:",
            error
        );

        return Promise.resolve(false);
    }
}


/* =========================================
   PLAYER NOTIFICATIONS
   ========================================= */

// Get notifications belonging to the logged-in player.
// Response: { unread_count, notifications }

async function getNotifications() {

    requireAuthentication();

    return apiRequest(API.notifications, {
        method: "GET"
    });
}


// Mark one of the player's notifications as read.

async function markNotificationAsRead(notificationId) {

    requireAuthentication();

    if (!notificationId) {
        throw new Error("A valid notification ID is required.");
    }

    return apiRequest(
        API.notificationRead(notificationId),
        {
            method: "POST"
        }
    );
}


/* =========================================
   ADMIN - SEND MESSAGE
   ========================================= */

// Admin sends a text message or clickable link to a player.
// The backend checks admin permissions.

async function sendAdminMessage(
    recipientId,
    subject,
    message,
    linkUrl = ""
) {

    requireAuthentication();

    if (!recipientId) {
        throw new Error("Please select a recipient.");
    }

    if (!message || !message.trim()) {
        throw new Error("Message cannot be empty.");
    }

    return apiRequest(API.adminSendMessage, {
        method: "POST",
        body: JSON.stringify({
            recipient_id: Number(recipientId),
            subject: subject || "",
            message: message.trim(),
            link_url: linkUrl.trim()
        })
    });
}


/* =========================================
   ADMIN - CREATE OWNER MATCH INVITATION
   ========================================= */

// Creates a secure invitation for a selected player.
// The backend generates the invitation link.

async function createOwnerMatchInvitation(invitedPlayerId) {

    requireAuthentication();

    if (!invitedPlayerId) {
        throw new Error("Please select a player.");
    }

    return apiRequest(API.adminCreateInvitation, {
        method: "POST",
        body: JSON.stringify({
            invited_player_id: Number(invitedPlayerId)
        })
    });
}


/* =========================================
   ADMIN - NOTIFICATION HISTORY
   ========================================= */

// Pass recipientId to filter messages for one player.
// Leave empty to retrieve all notification history.

async function getAdminNotificationHistory(recipientId = null) {

    requireAuthentication();

    let url = API.adminNotificationHistory;

    if (recipientId) {
        url += `?recipient_id=${encodeURIComponent(recipientId)}`;
    }

    return apiRequest(url, {
        method: "GET"
    });
}


/* =========================================
   ADMIN - OWNER INVITATION HISTORY
   ========================================= */

async function getAdminInvitations() {

    requireAuthentication();

    return apiRequest(API.adminInvitations, {
        method: "GET"
    });
}
