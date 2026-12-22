from django.contrib import admin
from django.http import JsonResponse          # <-- ADDED
from django.urls import include, path


def health_check(request):                    # <-- ADDED
    return JsonResponse({"status": "ok"})     # <-- ADDED


urlpatterns = [
    # Health check endpoint for keep-alive pings
    path("health/", health_check),            # <-- ADDED

    # Django administration
    path("admin/", admin.site.urls),

    # Dare2Mate account APIs
    path("api/accounts/", include("accounts.urls")),

    # Dare2Mate chess game APIs
    path("api/games/", include("games.urls")),

    # Dare2Mate notification and admin messaging APIs
    path("api/notifications/", include("notifications.urls")),
]
