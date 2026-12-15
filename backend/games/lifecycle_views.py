
from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ChessGame
from .serializers import ChessGameSerializer
from .views import _finish_game


class ResignGameView(APIView):
    """
    Allow an authenticated player to resign their own active game.

    Resigning an active game records a LOSS for the player.
    Completed games are never modified.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, game_id):
        with transaction.atomic():
            game = get_object_or_404(
                ChessGame.objects.select_for_update().filter(
                    player=request.user
                ),
                pk=game_id,
            )

            # Do not modify a game that has already finished.
            if game.status != ChessGame.Status.ACTIVE:
                return Response(
                    {
                        "message": "This game is already completed.",
                        "game": ChessGameSerializer(game).data,
                    },
                    status=status.HTTP_200_OK,
                )

            # An active game abandoned by its player is a loss.
            _finish_game(
                game,
                ChessGame.Result.LOSS,
                ChessGame.EndReason.RESIGNATION,
            )

            game.refresh_from_db()

        return Response(
            {
                "message": "Game resigned successfully. Result recorded as a loss.",
                "game": ChessGameSerializer(game).data,
            },
            status=status.HTTP_200_OK,
        )
