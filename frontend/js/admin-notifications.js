
"use strict";

/* =========================================================
   DARE2MATE - ADMIN WIN-STREAK NOTIFICATIONS
   Displays a bell badge for unread five-win achievements.
   ========================================================= */

(() => {
    const API_BASE_URL = ["localhost", "127.0.0.1"].includes(window.location.hostname)
    ? "http://127.0.0.1:8000/api"
    : "https://dare2mate.onrender.com/api";

    const TOKEN_KEY = "dare2mate_token";
    const REFRESH_INTERVAL_MS = 30000;

    const token = localStorage.getItem(TOKEN_KEY);
    const button = document.getElementById("adminNotificationButton");
    const panel = document.getElementById("adminNotificationPanel");
    const badge = document.getElementById("adminNotificationBadge");
    const list = document.getElementById("adminNotificationList");
    const summary = document.getElementById("adminNotificationSummary");
    const closeButton = document.getElementById("closeAdminNotificationPanel");
    const viewAllButton = document.getElementById("viewAllWinStreakNotifications");

    if (!token || !button || !panel || !badge || !list) return;

    let notifications = [];
    let unreadCount = 0;
    let loading = false;

    function apiRequest(url, options = {}) {
        return fetch(url, {
            ...options,
            headers: {
                "Authorization": `Token ${token}`,
                "Accept": "application/json",
                ...(options.body ? { "Content-Type": "application/json" } : {}),
                ...options.headers
            }
        }).then(async response => {
            let data = {};

            try {
                data = await response.json();
            } catch {
                data = {};
            }

            if (!response.ok) {
                throw new Error(
                    data.detail ||
                    data.message ||
                    `Request failed (${response.status}).`
                );
            }

            return data;
        });
    }

    function formatDate(value) {
        if (!value) return "Date unavailable";

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) {
            return "Date unavailable";
        }

        return new Intl.DateTimeFormat("en-IN", {
            timeZone: "Asia/Kolkata",
            day: "2-digit",
            month: "short",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
            hour12: true
        }).format(date);
    }

    function isWinStreakAchievement(notification) {
        return String(notification.subject || "")
            .toLowerCase()
            .includes("five consecutive ai wins");
    }

    function updateBadge() {
        unreadCount = notifications.filter(
            item => !item.is_read
        ).length;

        badge.textContent = unreadCount > 99
            ? "99+"
            : String(unreadCount);

        badge.hidden = unreadCount === 0;

        summary.textContent = unreadCount
            ? `${unreadCount} unread win-streak achievement${unreadCount === 1 ? "" : "s"}`
            : "Win-streak achievements";
    }

    function createTextElement(tag, className, text) {
        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        element.textContent = text || "";

        return element;
    }

    function renderNotifications() {
        list.replaceChildren();

        if (!notifications.length) {
            list.appendChild(
                createTextElement(
                    "p",
                    "admin-notification-empty",
                    "No five-win achievements yet."
                )
            );

            updateBadge();
            return;
        }

        notifications.slice(0, 10).forEach(notification => {
            const item = createTextElement(
                "article",
                `admin-notification-item${notification.is_read ? "" : " unread"}`
            );

            const heading = createTextElement(
                "h3",
                "",
                notification.subject ||
                "Five consecutive AI wins achieved"
            );

            const message = createTextElement(
                "p",
                "",
                notification.message ||
                "A player has won five consecutive games against Dare2Mate AI."
            );

            const sender = notification.sender_username || "Player";

            const meta = createTextElement(
                "p",
                "admin-notification-meta",
                `Player: ${sender} · ${formatDate(notification.created_at)}`
            );

            item.append(heading, message, meta);

            if (!notification.is_read) {
                const markRead = createTextElement(
                    "button",
                    "admin-notification-mark-read",
                    "Mark as read"
                );

                markRead.type = "button";

                markRead.addEventListener(
                    "click",
                    () => markAsRead(notification, markRead)
                );

                item.appendChild(markRead);

            } else {
                item.appendChild(
                    createTextElement(
                        "p",
                        "admin-notification-meta",
                        "Read"
                    )
                );
            }

            list.appendChild(item);
        });

        updateBadge();
    }

    async function loadNotifications() {
        if (loading) return;

        loading = true;

        try {
            const data = await apiRequest(
                `${API_BASE_URL}/notifications/admin/history/`
            );

            const allNotifications = Array.isArray(data.notifications)
                ? data.notifications
                : [];

            notifications = allNotifications.filter(
                isWinStreakAchievement
            );

            renderNotifications();

        } catch (error) {
            console.error(
                "Could not load admin win-streak notifications:",
                error
            );

            if (!notifications.length) {
                list.replaceChildren(
                    createTextElement(
                        "p",
                        "admin-notification-empty",
                        "Unable to load notifications. Please refresh the dashboard."
                    )
                );
            }

        } finally {
            loading = false;
        }
    }

    async function markAsRead(notification, markReadButton) {
        markReadButton.disabled = true;

        try {
            await apiRequest(
                `${API_BASE_URL}/notifications/${notification.id}/read/`,
                {
                    method: "POST"
                }
            );

            notification.is_read = true;

            renderNotifications();

        } catch (error) {
            markReadButton.disabled = false;

            console.error(
                "Could not mark admin notification as read:",
                error
            );

            alert(
                error.message ||
                "Unable to mark notification as read."
            );
        }
    }

    function openPanel() {
        panel.hidden = false;

        button.setAttribute("aria-expanded", "true");

        loadNotifications();
    }

    function closePanel() {
        panel.hidden = true;

        button.setAttribute("aria-expanded", "false");
    }

    button.addEventListener("click", () => {
        if (panel.hidden) {
            openPanel();
        } else {
            closePanel();
        }
    });

    closeButton.addEventListener("click", closePanel);

    document.addEventListener("click", event => {
        if (
            !panel.hidden &&
            !event.target.closest(".admin-notification-wrapper")
        ) {
            closePanel();
        }
    });

    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && !panel.hidden) {
            closePanel();
        }
    });

    viewAllButton.addEventListener("click", () => {
        closePanel();

        const notificationsTab = document.querySelector(
            '[data-admin-tab="notifications"]'
        );

        if (notificationsTab) {
            notificationsTab.click();
        }
    });

    // Load immediately when the admin dashboard opens.
    loadNotifications();

    // Check for new achievements every 30 seconds.
    window.setInterval(
        loadNotifications,
        REFRESH_INTERVAL_MS
    );

})();
