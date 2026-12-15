
import logging
import secrets
import time

import chess
import chess.pgn

from django.db import transaction
from django.utils import timezone

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_engine.services import get_move_predictions

from .models import ChessGame, GameMove, STANDARD_STARTING_FEN
from .serializers import (
    CreateGameSerializer,
    SubmitMoveSerializer,
    ChessGameSerializer,
)


logger = logging.getLogger(__name__)


def _player_chess_color(game):
    """Convert the stored player color into a python-chess color."""

    return (
        chess.WHITE
        if game.player_color == ChessGame.PlayerColor.WHITE
        else chess.BLACK
    )


def _load_board_and_history(game):
    """Rebuild the board using server-recorded moves."""

    board = chess.Board(game.initial_fen)
    history = []

    for recorded_move in game.moves.order_by("ply_number"):
        move = chess.Move.from_uci(recorded_move.uci)

        if move not in board.legal_moves:
            raise RuntimeError(
                f"Stored game contains an illegal move at "
                f"ply {recorded_move.ply_number}."
            )

        board.push(move)
        history.append(move)

    if board.fen() != game.current_fen:
        raise RuntimeError(
            "Stored move history does not match the current position."
        )

    return board, history


def _build_pgn(initial_fen, history):
    """Build PGN from the complete recorded move history."""

    starting_board = chess.Board(initial_fen)
    pgn_game = chess.pgn.Game()

    if initial_fen != STANDARD_STARTING_FEN:
        pgn_game.setup(starting_board)

    node = pgn_game

    for move in history:
        node = node.add_variation(move)

    exporter = chess.pgn.StringExporter(
        headers=True,
        variations=False,
        comments=False,
    )

    return pgn_game.accept(exporter)


def _record_move(game, board, move, mover, history):
    """Record a legal move and update the board."""

    fen_before = board.fen()
    san = board.san(move)

    board.push(move)
    history.append(move)

    ply_number = len(history)

    GameMove.objects.create(
        game=game,
        ply_number=ply_number,
        move_number=(ply_number + 1) // 2,
        mover=mover,
        san=san,
        uci=move.uci(),
        fen_before=fen_before,
        fen_after=board.fen(),
        played_at=timezone.now(),
    )

    return san


def _get_end_reason(outcome):
    """Convert chess termination reason into a database choice."""

    reason_map = {
        "CHECKMATE": ChessGame.EndReason.CHECKMATE,
        "STALEMATE": ChessGame.EndReason.STALEMATE,
        "INSUFFICIENT_MATERIAL": (
            ChessGame.EndReason.INSUFFICIENT_MATERIAL
        ),
        "THREEFOLD_REPETITION": ChessGame.EndReason.REPETITION,
        "FIVEFOLD_REPETITION": ChessGame.EndReason.REPETITION,
        "FIFTY_MOVES": ChessGame.EndReason.FIFTY_MOVE_RULE,
        "SEVENTYFIVE_MOVES": ChessGame.EndReason.FIFTY_MOVE_RULE,
    }

    return reason_map.get(
        outcome.termination.name,
        ChessGame.EndReason.OTHER,
    )


def _finish_game(game, result, end_reason):
    """Complete a game and update the player's win streak."""

    if game.status != ChessGame.Status.ACTIVE:
        return

    game.status = ChessGame.Status.COMPLETED
    game.result = result
    game.end_reason = end_reason
    game.completed_at = timezone.now()

    # Stop the active clock when the game finishes.
    game.last_clock_update_at = None

    user = game.player

    if game.opponent_type == ChessGame.OpponentType.AI:
        if result == ChessGame.Result.WIN:
            user.current_win_streak += 1

            user.best_win_streak = max(
                user.best_win_streak,
                user.current_win_streak,
            )

            if user.current_win_streak >= 5:
                user.owner_challenge_unlocked = True

        else:
            user.current_win_streak = 0

        user.save(
            update_fields=[
                "current_win_streak",
                "best_win_streak",
                "owner_challenge_unlocked",
            ]
        )

    game.save(
        update_fields=[
            "status",
            "result",
            "end_reason",
            "completed_at",
            "last_clock_update_at",
            "updated_at",
        ]
    )


def _complete_from_board(game, board):
    """Complete a game if the chess position is terminal."""

    outcome = board.outcome(claim_draw=True)

    if outcome is None:
        return False

    player_color = _player_chess_color(game)

    if outcome.winner is None:
        result = ChessGame.Result.DRAW
    elif outcome.winner == player_color:
        result = ChessGame.Result.WIN
    else:
        result = ChessGame.Result.LOSS

    _finish_game(
        game,
        result,
        _get_end_reason(outcome),
    )

    return True


class CreateGameView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        request_serializer = CreateGameSerializer(data=request.data)

        if not request_serializer.is_valid():
            return Response(
                request_serializer.errors,
                status=status.HTTP_400_BAD_REQUEST,
            )

        minutes = request_serializer.validated_data[
            "time_control_minutes"
        ]

        player_color = secrets.choice([
            ChessGame.PlayerColor.WHITE,
            ChessGame.PlayerColor.BLACK,
        ])

        board = chess.Board(STANDARD_STARTING_FEN)
        ai_opening_move = None
        ai_opening_san = None

        # White always moves first.
        # If the player is Black, the AI makes the opening move.
        if player_color == ChessGame.PlayerColor.BLACK:
            try:
                prediction_result = get_move_predictions(
                    fen=board.fen(),
                    history_uci=[],
                    top_k=1,
                )

                ai_opening_move = chess.Move.from_uci(
                    prediction_result["predictions"][0]["uci"]
                )

                if ai_opening_move not in board.legal_moves:
                    raise RuntimeError(
                        "The AI returned an illegal opening move."
                    )

                ai_opening_san = board.san(ai_opening_move)
                board.push(ai_opening_move)

            except Exception:
                logger.exception(
                    "Could not generate the AI opening move."
                )

                return Response(
                    {
                        "message": (
                            "The AI could not start this game. "
                            "Please try again."
                        )
                    },
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )

        # Both clocks start after AI inference.
        now = timezone.now()
        initial_time_ms = minutes * 60 * 1000

        with transaction.atomic():
            game = ChessGame.objects.create(
                player=request.user,
                opponent_type=ChessGame.OpponentType.AI,
                player_color=player_color,
                time_control_minutes=minutes,
                status=ChessGame.Status.ACTIVE,
                result=ChessGame.Result.PENDING,
                initial_fen=STANDARD_STARTING_FEN,
                current_fen=board.fen(),
                player_time_remaining_ms=initial_time_ms,
                opponent_time_remaining_ms=initial_time_ms,
                last_clock_update_at=now,
                started_at=now,
            )

            if ai_opening_move is not None:
                GameMove.objects.create(
                    game=game,
                    ply_number=1,
                    move_number=1,
                    mover=GameMove.Mover.OPPONENT,
                    san=ai_opening_san,
                    uci=ai_opening_move.uci(),
                    fen_before=STANDARD_STARTING_FEN,
                    fen_after=board.fen(),
                    played_at=now,
                )

                game.pgn = _build_pgn(
                    game.initial_fen,
                    [ai_opening_move],
                )

                game.save(
                    update_fields=["pgn", "updated_at"]
                )

        return Response(
            {
                "message": "Chess game created successfully.",
                "game": ChessGameSerializer(game).data,
            },
            status=status.HTTP_201_CREATED,
        )


class SubmitMoveView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, game_id):
        request_serializer = SubmitMoveSerializer(
            data=request.data
        )

        if not request_serializer.is_valid():
            return Response(
                request_serializer.errors,
                status=status.HTTP_400_BAD_REQUEST,
            )

        uci = request_serializer.validated_data["uci"]

        try:
            submitted_move = chess.Move.from_uci(uci)
        except ValueError:
            return Response(
                {"message": "Invalid UCI move format."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                try:
                    game = (
                        ChessGame.objects
                        .select_for_update()
                        .get(
                            pk=game_id,
                            player=request.user,
                        )
                    )
                except ChessGame.DoesNotExist:
                    return Response(
                        {"message": "Game not found."},
                        status=status.HTTP_404_NOT_FOUND,
                    )

                if game.status != ChessGame.Status.ACTIVE:
                    return Response(
                        {"message": "This game is not active."},
                        status=status.HTTP_409_CONFLICT,
                    )

                board, history = _load_board_and_history(game)

                player_color = _player_chess_color(game)

                if board.turn != player_color:
                    return Response(
                        {
                            "message": (
                                "It is not your turn. "
                                "Wait for the AI move."
                            )
                        },
                        status=status.HTTP_409_CONFLICT,
                    )

                if game.last_clock_update_at is None:
                    return Response(
                        {
                            "message": "Game clock is not initialized."
                        },
                        status=status.HTTP_409_CONFLICT,
                    )

                # Calculate the player's elapsed time.
                now = timezone.now()

                elapsed_ms = max(
                    0,
                    int(
                        (
                            now - game.last_clock_update_at
                        ).total_seconds() * 1000
                    ),
                )

                remaining_ms = max(
                    0,
                    game.player_time_remaining_ms - elapsed_ms,
                )

                # Check whether the player's clock has expired.
                if remaining_ms <= 0:
                    game.player_time_remaining_ms = 0

                    _finish_game(
                        game,
                        ChessGame.Result.LOSS,
                        ChessGame.EndReason.TIMEOUT,
                    )

                    game.save(
                        update_fields=[
                            "player_time_remaining_ms",
                            "updated_at",
                        ]
                    )

                    return Response(
                        {
                            "message": "Your time has expired.",
                            "game": ChessGameSerializer(game).data,
                        },
                        status=status.HTTP_200_OK,
                    )

                # Validate the player's move.
                if submitted_move not in board.legal_moves:
                    return Response(
                        {"message": "Illegal chess move."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                game.player_time_remaining_ms = remaining_ms

                player_san = _record_move(
                    game,
                    board,
                    submitted_move,
                    GameMove.Mover.PLAYER,
                    history,
                )

                # Check if the player's move ended the game.
                if _complete_from_board(game, board):
                    game.current_fen = board.fen()
                    game.pgn = _build_pgn(
                        game.initial_fen,
                        history,
                    )

                    game.save(
                        update_fields=[
                            "current_fen",
                            "pgn",
                            "player_time_remaining_ms",
                            "updated_at",
                        ]
                    )

                    return Response(
                        {
                            "message": "Game completed.",
                            "player_move": {
                                "uci": submitted_move.uci(),
                                "san": player_san,
                            },
                            "ai_move": None,
                            "game": ChessGameSerializer(game).data,
                        },
                        status=status.HTTP_200_OK,
                    )

                # Start measuring actual AI inference time.
                ai_started_at = time.monotonic()

                try:
                    prediction_result = get_move_predictions(
                        fen=board.fen(),
                        history_uci=[
                            move.uci() for move in history[-4:]
                        ],
                        top_k=1,
                    )

                    ai_move = chess.Move.from_uci(
                        prediction_result["predictions"][0]["uci"]
                    )

                    if ai_move not in board.legal_moves:
                        raise RuntimeError(
                            "The AI returned an illegal move."
                        )

                except Exception as exc:
                    logger.exception(
                        "AI prediction failed for game %s.",
                        game.pk,
                    )

                    raise RuntimeError(
                        "AI could not generate a move."
                    ) from exc

                ai_elapsed_ms = max(
                    0,
                    int(
                        (time.monotonic() - ai_started_at) * 1000
                    ),
                )

                # Deduct the AI inference duration from its clock.
                ai_remaining_ms = max(
                    0,
                    game.opponent_time_remaining_ms - ai_elapsed_ms,
                )

                game.opponent_time_remaining_ms = ai_remaining_ms

                # The AI loses if its clock expires before its move.
                if ai_remaining_ms <= 0:
                    _finish_game(
                        game,
                        ChessGame.Result.WIN,
                        ChessGame.EndReason.TIMEOUT,
                    )

                    game.current_fen = board.fen()
                    game.pgn = _build_pgn(
                        game.initial_fen,
                        history,
                    )

                    game.save(
                        update_fields=[
                            "current_fen",
                            "pgn",
                            "player_time_remaining_ms",
                            "opponent_time_remaining_ms",
                            "updated_at",
                        ]
                    )

                    return Response(
                        {
                            "message": "The AI ran out of time. You win!",
                            "player_move": {
                                "uci": submitted_move.uci(),
                                "san": player_san,
                            },
                            "ai_move": None,
                            "game": ChessGameSerializer(game).data,
                        },
                        status=status.HTTP_200_OK,
                    )

                # Record the AI's legal move.
                ai_san = _record_move(
                    game,
                    board,
                    ai_move,
                    GameMove.Mover.OPPONENT,
                    history,
                )

                game_completed = _complete_from_board(
                    game,
                    board,
                )

                game.current_fen = board.fen()
                game.pgn = _build_pgn(
                    game.initial_fen,
                    history,
                )

                # The player's next turn starts after AI inference.
                if not game_completed:
                    game.last_clock_update_at = timezone.now()

                game.save(
                    update_fields=[
                        "current_fen",
                        "pgn",
                        "player_time_remaining_ms",
                        "opponent_time_remaining_ms",
                        "last_clock_update_at",
                        "updated_at",
                    ]
                )

                return Response(
                    {
                        "message": (
                            "Game completed."
                            if game_completed
                            else "Moves played successfully."
                        ),
                        "player_move": {
                            "uci": submitted_move.uci(),
                            "san": player_san,
                        },
                        "ai_move": {
                            "uci": ai_move.uci(),
                            "san": ai_san,
                        },
                        "game": ChessGameSerializer(game).data,
                    },
                    status=status.HTTP_200_OK,
                )

        except RuntimeError:
            return Response(
                {
                    "message": (
                        "The move could not be completed because "
                        "the AI service encountered an error."
                    )
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
