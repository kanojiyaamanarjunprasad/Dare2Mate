/* =========================================
   DARE2MATE - ROLE-BASED PAGE ACCESS GUARD
   ========================================= */

document.addEventListener("DOMContentLoaded", async () => {

    const token = localStorage.getItem("dare2mate_token");
    const isLocal = ["localhost", "127.0.0.1"].includes(window.location.hostname);
    const API_BASE_URL = isLocal
        ? "http://127.0.0.1:8000/api"
        : "https://dare2mate.onrender.com/api";

    const page = window.location.pathname
        .split("/")
        .pop()
        .toLowerCase();

    const adminPages = ["admin-dashboard.html"];

    const playerPages = [
        "lobby.html",
        "dashboard.html"
    ];

    if (
        !adminPages.includes(page) &&
        !playerPages.includes(page)
    ) {
        return;
    }

    if (!token) {
        window.location.replace("index.html");
        return;
    }

    try {

        const response = await fetch(
            `${API_BASE_URL}/accounts/profile/`,
            {
                method: "GET",
                headers: {
                    "Authorization": `Token ${token}`,
                    "Content-Type": "application/json"
                }
            }
        );

        if (!response.ok) {
            throw new Error("Authentication failed");
        }

        const profile = await response.json();

        const isAdmin =
            profile.is_staff === true ||
            profile.is_superuser === true;

        if (adminPages.includes(page) && !isAdmin) {
            window.location.replace("lobby.html");
            return;
        }

        if (playerPages.includes(page) && isAdmin) {
            window.location.replace("admin-dashboard.html");
            return;
        }

    } catch (error) {

        console.error("Page access verification failed:", error);

        localStorage.removeItem("dare2mate_token");
        sessionStorage.removeItem("dare2mate_username");

        window.location.replace("index.html");
    }

});