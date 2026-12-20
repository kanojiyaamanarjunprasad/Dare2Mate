
/* =========================================
   DARE2MATE - PLAYER NOTIFICATIONS
========================================= */

document.addEventListener("DOMContentLoaded", () => {
    const API_BASE_URL = ["localhost", "127.0.0.1"].includes(window.location.hostname)
    ? "http://127.0.0.1:8000/api"
    : "https://dare2mate.onrender.com/api";

    const notificationButton = document.getElementById("notificationButton");
    const notificationPanel = document.getElementById("notificationPanel");
    const notificationBadge = document.getElementById("notificationBadge");
    const notificationList = document.getElementById("notificationList");
    const notificationSummary = document.getElementById("notificationSummary");
    const closeNotificationButton = document.getElementById("closeNotificationButton");

    const token = localStorage.getItem("dare2mate_token");

    if (!token || !notificationButton || !notificationPanel || !notificationList) {
        return;
    }

    let notifications = [];
    let unreadCount = 0;
    let loading = false;

    async function apiRequest(endpoint, options = {}) {
        const response = await fetch(`${API_BASE_URL}${endpoint}`, {
            ...options,
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Token ${token}`,
                ...options.headers
            }
        });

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
                "Unable to complete the notification request."
            );
        }

        return data;
    }

    function updateUnreadBadge() {
        if (unreadCount > 0) {
            notificationBadge.textContent =
                unreadCount > 99 ? "99+" : String(unreadCount);

            notificationBadge.hidden = false;
        } else {
            notificationBadge.hidden = true;
        }

        notificationSummary.textContent =
            unreadCount === 1
                ? "1 unread notification"
                : `${unreadCount} unread notifications`;
    }

    function formatDate(dateValue) {
        if (!dateValue) {
            return "";
        }

        const date = new Date(dateValue);

        if (Number.isNaN(date.getTime())) {
            return "";
        }

        return date.toLocaleString("en-IN", {
            day: "numeric",
            month: "short",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit"
        });
    }

    function createElement(tag, className, text = "") {
        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        element.textContent = text;

        return element;
    }

    function getSafeLink(linkValue) {
        if (!linkValue || typeof linkValue !== "string") {
            return null;
        }

        try {
            const url = new URL(linkValue, window.location.origin);

            if (!["http:", "https:"].includes(url.protocol)) {
                return null;
            }

            return url.href;
        } catch {
            return null;
        }
    }

    function renderNotifications() {
        notificationList.replaceChildren();

        if (!notifications.length) {
            notificationList.appendChild(
                createElement(
                    "p",
                    "notification-empty",
                    "You don't have any notifications yet."
                )
            );

            return;
        }

        notifications.forEach(notification => {
            const item = createElement(
                "article",
                `notification-item${notification.is_read ? "" : " unread"}`
            );

            const header = createElement(
                "div",
                "notification-item-header"
            );

            const title = createElement(
                "strong",
                "",
                notification.subject || "Dare2Mate Notification"
            );

            header.appendChild(title);

            if (!notification.is_read) {
                header.appendChild(
                    createElement("span", "notification-unread-dot")
                );
            }

            item.appendChild(header);

            item.appendChild(
                createElement(
                    "p",
                    "notification-message",
                    notification.message || ""
                )
            );

            const dateText = formatDate(notification.created_at);

            if (dateText) {
                item.appendChild(
                    createElement("span", "notification-date", dateText)
                );
            }

            const safeLink = getSafeLink(notification.link_url);

            if (safeLink) {
                const link = createElement(
                    "a",
                    "notification-link",
                    notification.notification_type === "OWNER_MATCH_INVITATION"
                        ? "Open Owner Match Invitation →"
                        : "Open Link →"
                );

                link.href = safeLink;

                if (new URL(safeLink).origin !== window.location.origin) {
                    link.target = "_blank";
                    link.rel = "noopener noreferrer";
                }

                item.appendChild(link);
            }

            if (!notification.is_read) {
                const markReadButton = createElement(
                    "button",
                    "notification-mark-read",
                    "Mark as read"
                );

                markReadButton.type = "button";

                markReadButton.addEventListener("click", async () => {
                    markReadButton.disabled = true;

                    try {
                        await markNotificationAsRead(notification.id);

                        notification.is_read = true;
                        unreadCount = Math.max(0, unreadCount - 1);

                        updateUnreadBadge();
                        renderNotifications();
                    } catch (error) {
                        markReadButton.disabled = false;
                        console.error("Mark notification as read failed:", error);
                        alert(error.message);
                    }
                });

                item.appendChild(markReadButton);
            }

            notificationList.appendChild(item);
        });
    }

    async function loadNotifications() {
        if (loading) {
            return;
        }

        loading = true;

        notificationList.replaceChildren(
            createElement(
                "p",
                "notification-empty",
                "Loading notifications..."
            )
        );

        try {
            const data = await apiRequest("/notifications/");

            notifications = Array.isArray(data.notifications)
                ? data.notifications
                : [];

            unreadCount = Number(data.unread_count) || 0;

            updateUnreadBadge();
            renderNotifications();

        } catch (error) {
            console.error("Notification loading failed:", error);

            notificationList.replaceChildren(
                createElement(
                    "p",
                    "notification-empty",
                    "Unable to load notifications. Please try again."
                )
            );
        } finally {
            loading = false;
        }
    }

    async function markNotificationAsRead(notificationId) {
        await apiRequest(
            `/notifications/${encodeURIComponent(notificationId)}/read/`,
            {
                method: "POST"
            }
        );
    }

    function openNotificationPanel() {
        notificationPanel.hidden = false;
        notificationButton.setAttribute("aria-expanded", "true");

        loadNotifications();
    }

    function closeNotificationPanel() {
        notificationPanel.hidden = true;
        notificationButton.setAttribute("aria-expanded", "false");
    }

    notificationButton.addEventListener("click", () => {
        if (notificationPanel.hidden) {
            openNotificationPanel();
        } else {
            closeNotificationPanel();
        }
    });

    if (closeNotificationButton) {
        closeNotificationButton.addEventListener(
            "click",
            closeNotificationPanel
        );
    }

    document.addEventListener("click", event => {
        if (
            !notificationPanel.hidden &&
            !notificationPanel.contains(event.target) &&
            !notificationButton.contains(event.target)
        ) {
            closeNotificationPanel();
        }
    });

    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && !notificationPanel.hidden) {
            closeNotificationPanel();
        }
    });

    // Load unread count when the lobby opens.
    loadNotifications();
});
