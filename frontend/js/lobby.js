
/* =========================================
   DARE2MATE - CHESS LOBBY
   Responsive Chess + Move Navigation
   ========================================= */

document.addEventListener("DOMContentLoaded", () => {

    /* =====================================
       AUTHENTICATION CHECK
    ===================================== */

    const token = localStorage.getItem("dare2mate_token");

    if (!token) {
        window.location.href = "index.html";
        return;
    }

    /* =====================================
       DOM ELEMENTS
    ===================================== */

    const usernameElement =
        document.getElementById("loggedInUsername");

    const boardUsername =
        document.getElementById("boardUsername");

    const gameSetup =
        document.getElementById("gameSetup");

    const gameArea =
        document.getElementById("gameArea");

    const gameResult =
        document.getElementById("gameResult");

    const startGameButton =
        document.getElementById("startGameButton");

    const newGameButton =
        document.getElementById("newGameButton");

    const backToSetupButton =
        document.getElementById("backToSetupButton");

    const logoutButton =
        document.getElementById("logoutButton");

    const resignButton =
        document.getElementById("resignButton");

    const resultNewGameButton =
        document.getElementById("resultNewGameButton");

    const resultLobbyButton =
        document.getElementById("resultLobbyButton");

    const setupMessage =
        document.getElementById("setupMessage");

    const gameError =
        document.getElementById("gameError");

    const chessBoardElement =
        document.getElementById("chessBoard");

    const gameTimeControl =
        document.getElementById("gameTimeControl");

    const playerColorElement =
        document.getElementById("playerColor");

    const opponentClock =
        document.getElementById("opponentClock");

    const playerClock =
        document.getElementById("playerClock");

    const gameStatus =
        document.getElementById("gameStatus");

    const gameMessage =
        document.getElementById("gameMessage");

    const moveHistory =
        document.getElementById("moveHistory");

    const resultTitle =
        document.getElementById("resultTitle");

    const resultMessage =
        document.getElementById("resultMessage");


    /* =====================================
       OWNER CHALLENGE ELEMENTS
    ===================================== */

    const streakProgressCount =
        document.getElementById("streakProgressCount");

    const streakProgressMessage =
        document.getElementById("streakProgressMessage");

    const streakSteps =
        document.querySelectorAll("#streakSteps .streak-step");

    const resultStreakProgressCount =
        document.getElementById("resultStreakProgressCount");

    const resultStreakProgressMessage =
        document.getElementById("resultStreakProgressMessage");

    const resultStreakSteps =
        document.querySelectorAll("#resultStreakSteps .streak-step");

    const ownerChallengePopup =
        document.getElementById("ownerChallengeModal");

    const ownerChallengeClose =
        document.getElementById("closeOwnerChallengeModal");

    const ownerChallengeContinue =
        document.getElementById("ownerChallengeContinueButton");


    /* =====================================
       REQUIRED ELEMENT CHECK
    ===================================== */

    const requiredElements = [
        usernameElement,
        gameSetup,
        gameArea,
        gameResult,
        startGameButton,
        newGameButton,
        backToSetupButton,
        logoutButton,
        resignButton,
        resultNewGameButton,
        resultLobbyButton,
        setupMessage,
        gameError,
        chessBoardElement,
        gameTimeControl,
        playerColorElement,
        opponentClock,
        playerClock,
        gameStatus,
        gameMessage,
        moveHistory
    ];

    if (requiredElements.some(element => !element)) {

        console.error(
            "Dare2Mate lobby initialization failed. One or more required HTML elements are missing."
        );

        return;
    }


    /* =====================================
       GAME STATE
    ===================================== */

    let selectedTimeControl = 5;

    let currentGame = null;

    let chess = null;

    let playerColor = "WHITE";

    let selectedSquare = null;

    let legalTargets = [];

    let isSubmittingMove = false;

    let isGameActive = false;

    let playerRemainingMs = 300000;

    let opponentRemainingMs = 300000;

    let clockInterval = null;

    let activeClock = null;

    let lastMoveSquares = [];

    let isLeavingGame = false;

    let exitResignationStarted = false;


    /* =====================================
       MOVE REVIEW STATE
    ===================================== */

    let positionHistory = [];

    let moveRecords = [];

    let reviewPly = 0;

    let isReviewingHistory = false;

    let reviewNavigation = null;

    let reviewPositionLabel = null;

    let reviewModeMessage = null;

    let currentUserProfile = null;

    let ownerChallengePopupShown = false;


    /* =====================================
       CHESS PIECES
    ===================================== */

    const PIECES = {

        w: {
            k: "♔",
            q: "♕",
            r: "♖",
            b: "♗",
            n: "♘",
            p: "♙"
        },

        b: {
            k: "♚",
            q: "♛",
            r: "♜",
            b: "♝",
            n: "♞",
            p: "♟"
        }

    };


    /* =====================================
       OWNER CHALLENGE PROGRESS
    ===================================== */

    function updateOwnerChallengeProgress(profile) {

        if (!profile) return;

        const streak = Math.min(
            5,
            Math.max(0, Number(profile.current_win_streak) || 0)
        );

        const unlocked = Boolean(profile.owner_challenge_unlocked);

        const countText = unlocked
            ? "Unlocked!"
            : `${streak} / 5 wins`;

        const remaining = Math.max(0, 5 - streak);

        const message = unlocked
            ? "Congratulations! You have unlocked the chance to challenge the owner."
            : `${remaining} more consecutive ${remaining === 1 ? "win" : "wins"} to unlock the owner challenge. A loss or draw resets your streak.`;


        function updateTracker(
            countElement,
            messageElement,
            steps
        ) {

            if (countElement) {
                countElement.textContent = countText;
            }

            if (messageElement) {
                messageElement.textContent = message;
            }

            steps.forEach((step, index) => {

                const milestone = Number(
                    step.dataset.streakStep || index + 1
                );

                const completed =
                    unlocked || streak >= milestone;

                step.classList.toggle(
                    "completed",
                    completed
                );

                const icon = step.querySelector(
                    ".streak-step-icon"
                );

                if (icon) {
                    icon.textContent = completed
                        ? "✓"
                        : String(milestone);
                }

                step.setAttribute(
                    "aria-label",
                    completed
                        ? `Win ${milestone} completed`
                        : `Win ${milestone} not completed`
                );
            });
        }


        /* Main lobby tracker */

        updateTracker(
            streakProgressCount,
            streakProgressMessage,
            streakSteps
        );


        /* Game result tracker */

        updateTracker(
            resultStreakProgressCount,
            resultStreakProgressMessage,
            resultStreakSteps
        );
    }


    /* =====================================
       SHOW OWNER CHALLENGE POPUP
    ===================================== */

    function showOwnerChallengePopup() {

        if (
            !ownerChallengePopup ||
            ownerChallengePopupShown
        ) {
            return;
        }

        ownerChallengePopupShown = true;

        ownerChallengePopup.hidden = false;

        ownerChallengePopup.setAttribute(
            "aria-hidden",
            "false"
        );
    }


    /* =====================================
       CLOSE OWNER CHALLENGE POPUP
    ===================================== */

    function closeOwnerChallengePopup() {

        if (!ownerChallengePopup) return;

        ownerChallengePopup.hidden = true;

        ownerChallengePopup.setAttribute(
            "aria-hidden",
            "true"
        );
    }


    /* =====================================
       REFRESH OWNER CHALLENGE PROGRESS
    ===================================== */

    async function refreshOwnerChallengeProgress() {

        try {

            const previousUnlocked = Boolean(
                currentUserProfile &&
                currentUserProfile.owner_challenge_unlocked
            );


            // Fetch the latest profile after the game ends.
            const updatedProfile = await getUserProfile();

            currentUserProfile = updatedProfile;


            // Update both streak trackers.
            updateOwnerChallengeProgress(updatedProfile);


            // Detect the moment the player unlocks the challenge.
            const newlyUnlocked = (
                !previousUnlocked &&
                Boolean(updatedProfile.owner_challenge_unlocked)
            );


            if (newlyUnlocked) {
                showOwnerChallengePopup();
            }

        } catch (error) {

            console.error(
                "Owner challenge progress refresh error:",
                error
            );
        }
    }


    /* =====================================
       LOAD USER PROFILE
    ===================================== */

    async function loadProfile() {

        try {

            const profile = await getUserProfile();

            currentUserProfile = profile;

            updateOwnerChallengeProgress(profile);

            const username = profile.username || "Player";

            usernameElement.textContent = username;

            if (boardUsername) {
                boardUsername.textContent = username;
            }

            sessionStorage.setItem(
                "dare2mate_username",
                username
            );

        } catch (error) {

            console.error(
                "Profile loading error:",
                error
            );

            localStorage.removeItem(
                "dare2mate_token"
            );

            sessionStorage.removeItem(
                "dare2mate_username"
            );

            window.location.href = "index.html";
        }
    }


    /* =====================================
       SELECT TIME CONTROL
    ===================================== */

    document.querySelectorAll("[data-time-control]")
        .forEach(button => {

            button.addEventListener("click", () => {

                if (
                    isSubmittingMove ||
                    isLeavingGame
                ) return;

                selectedTimeControl = Number(
                    button.dataset.timeControl
                );

                document.querySelectorAll("[data-time-control]")
                    .forEach(item => {

                        item.classList.remove("active");

                    });

                button.classList.add("active");

                setupMessage.textContent =
                    `${selectedTimeControl} minute game selected.`;

            });

        });


    /* =====================================
       CHECK CHESS LIBRARY
    ===================================== */

    function checkChessLibrary() {

        if (typeof Chess === "undefined") {

            throw new Error(
                "Chess.js could not load. Please refresh the page and check your internet connection."
            );
        }
    }


    /* =====================================
       MOVE NAVIGATION INTERFACE
    ===================================== */

    function createMoveNavigation() {

        if (!moveHistory || reviewNavigation) return;

        reviewModeMessage = document.createElement("div");

        reviewModeMessage.className = "review-mode-message";

        reviewModeMessage.textContent =
            "Reviewing previous position";

        reviewModeMessage.hidden = true;


        reviewNavigation = document.createElement("div");

        reviewNavigation.className = "move-navigation";


        const firstButton = createNavigationButton(
            "⏮",
            "Go to first position"
        );

        const previousButton = createNavigationButton(
            "◀",
            "Previous move"
        );

        const nextButton = createNavigationButton(
            "▶",
            "Next move"
        );

        const latestButton = createNavigationButton(
            "⏭",
            "Go to latest position"
        );


        reviewPositionLabel = document.createElement("span");

        reviewPositionLabel.className =
            "move-position-label";

        reviewPositionLabel.textContent = "0 / 0";


        firstButton.addEventListener("click", () => {

            showReviewedPosition(0);

        });

        previousButton.addEventListener("click", () => {

            showReviewedPosition(reviewPly - 1);

        });

        nextButton.addEventListener("click", () => {

            showReviewedPosition(reviewPly + 1);

        });

        latestButton.addEventListener("click", () => {

            returnToLatestPosition();

        });


        reviewNavigation.append(
            firstButton,
            previousButton,
            reviewPositionLabel,
            nextButton,
            latestButton
        );


        const card = moveHistory.parentElement;

        card.insertBefore(
            reviewModeMessage,
            moveHistory
        );

        card.insertBefore(
            reviewNavigation,
            moveHistory
        );


        reviewNavigation.firstButton = firstButton;

        reviewNavigation.previousButton = previousButton;

        reviewNavigation.nextButton = nextButton;

        reviewNavigation.latestButton = latestButton;


        updateNavigationControls();
    }


    function createNavigationButton(symbol, label) {

        const button = document.createElement("button");

        button.type = "button";

        button.textContent = symbol;

        button.title = label;

        button.setAttribute(
            "aria-label",
            label
        );

        return button;
    }


    /* =====================================
       SHOW AND HIDE SCREENS
    ===================================== */

    function showSetup() {

        stopClock();

        gameSetup.hidden = false;

        gameArea.hidden = true;

        gameResult.hidden = true;

        currentGame = null;

        chess = null;

        selectedSquare = null;

        legalTargets = [];

        isSubmittingMove = false;

        isGameActive = false;

        positionHistory = [];

        moveRecords = [];

        reviewPly = 0;

        isReviewingHistory = false;

        lastMoveSquares = [];

        gameError.textContent = "";

        setupMessage.textContent = "";

        clearBoard();

        updateNavigationControls();
    }


    function showGame() {

        gameSetup.hidden = true;

        gameArea.hidden = false;

        gameResult.hidden = true;
    }


    function showResult(title, message) {

        stopClock();

        isGameActive = false;

        isSubmittingMove = false;

        gameSetup.hidden = true;

        gameArea.hidden = true;

        gameResult.hidden = false;

        if (resultTitle) {
            resultTitle.textContent = title;
        }

        if (resultMessage) {
            resultMessage.textContent = message;
        }
    }


    /* =====================================
       RESIGN ACTIVE GAME BEFORE LEAVING
    ===================================== */

    async function resignActiveGameBeforeLeaving() {

        if (
            !currentGame ||
            !isGameActive ||
            !isActiveGame(currentGame)
        ) {
            return true;
        }

        if (isSubmittingMove) {

            throw new Error(
                "Your move is still being processed. Please wait before leaving the game."
            );
        }

        if (isLeavingGame) {
            return false;
        }

        isLeavingGame = true;

        stopClock();

        try {

            const response = await resignChessGame(
                currentGame.id
            );

            if (!response || !response.game) {

                throw new Error(
                    "The server did not confirm the game resignation. Please try again."
                );
            }

            currentGame = response.game;

            if (isActiveGame(currentGame)) {

                throw new Error(
                    "The server has not completed the game yet. Please try again."
                );
            }

            if (currentGame.current_fen) {

                chess = new Chess(
                    currentGame.current_fen
                );
            }

            finishGame(currentGame);

            return true;

        } catch (error) {

            console.error(
                "Active game resignation error:",
                error
            );

            if (
                currentGame &&
                isActiveGame(currentGame)
            ) {
                isGameActive = true;

                startClock();
            }

            throw error;

        } finally {

            isLeavingGame = false;
        }
    }


    /* =====================================
       NAVIGATE TO LOBBY SAFELY
    ===================================== */

    async function leaveGameAndShowSetup() {

        try {

            const resigned =
                await resignActiveGameBeforeLeaving();

            if (!resigned) return;

            showSetup();

        } catch (error) {

            gameError.textContent = error.message;

            setupMessage.textContent = error.message;
        }
    }


    /* =====================================
       START NEW GAME
    ===================================== */

    async function startNewGame() {

        if (
            isSubmittingMove ||
            isLeavingGame
        ) return;

        try {

            checkChessLibrary();

        } catch (error) {

            setupMessage.textContent = error.message;

            return;
        }

        stopClock();

        startGameButton.disabled = true;

        startGameButton.textContent = "Creating game...";

        setupMessage.textContent = "";

        gameError.textContent = "";

        try {

            const response = await createChessGame(
                selectedTimeControl
            );

            if (!response.game) {

                throw new Error(
                    "The server did not return game information."
                );
            }

            currentGame = response.game;

            initializeGame(currentGame);

            showGame();

        } catch (error) {

            console.error(
                "Game creation error:",
                error
            );

            setupMessage.textContent = error.message;

        } finally {

            startGameButton.disabled = false;

            startGameButton.textContent = "Start New Game";
        }
    }


    /* =====================================
       INITIALIZE GAME
    ===================================== */

    function initializeGame(game) {

        checkChessLibrary();

        playerColor = String(
            game.player_color || "WHITE"
        ).toUpperCase();

        chess = new Chess(
            game.current_fen || undefined
        );

        selectedSquare = null;

        legalTargets = [];

        lastMoveSquares = [];

        isSubmittingMove = false;

        playerColorElement.textContent =
            playerColor === "BLACK" ? "Black" : "White";

        gameTimeControl.textContent =
            `${game.time_control_minutes} + 0`;

        playerRemainingMs =
            Number(game.player_time_remaining_ms) ||
            Number(game.time_control_minutes) * 60000;

        opponentRemainingMs =
            Number(game.opponent_time_remaining_ms) ||
            Number(game.time_control_minutes) * 60000;

        isGameActive = isActiveGame(game);

        createMoveNavigation();

        buildPositionHistory(game);

        renderBoard();

        renderMoveHistory();

        updateGameStatus(game);

        updateClocks();

        if (isGameActive) {

            startClock();

        } else {

            finishGame(game);
        }
    }


    /* =====================================
       ACTIVE GAME CHECK
    ===================================== */

    function isActiveGame(game) {

        return String(game.status || "").toUpperCase() === "ACTIVE";
    }


    /* =====================================
       REBUILD POSITION HISTORY
    ===================================== */

    function buildPositionHistory(game) {

        positionHistory = [];

        moveRecords = [];

        const initialFen =
            game.initial_fen ||
            game.starting_fen ||
            game.start_fen ||
            new Chess().fen();


        let replayChess;

        try {

            replayChess = new Chess(initialFen);

        } catch (error) {

            console.error(
                "Invalid initial FEN:",
                error
            );

            replayChess = new Chess();
        }


        positionHistory.push(
            replayChess.fen()
        );


        const moves = Array.isArray(game.moves)
            ? game.moves
            : [];


        moves.forEach((move, index) => {

            const uci = String(move.uci || "");

            if (uci.length < 4) {

                console.warn(
                    "Skipping invalid UCI move:",
                    move
                );

                return;
            }

            try {

                const result = replayChess.move({

                    from: uci.substring(0, 2),

                    to: uci.substring(2, 4),

                    promotion: uci.length > 4
                        ? uci.substring(4, 5)
                        : "q"

                });


                if (!result) {

                    console.warn(
                        "Could not replay move:",
                        uci
                    );

                    return;
                }


                positionHistory.push(
                    replayChess.fen()
                );


                moveRecords.push({

                    ...move,

                    originalIndex: index,

                    ply: positionHistory.length - 1,

                    uci: uci

                });

            } catch (error) {

                console.error(
                    "Move replay error:",
                    uci,
                    error
                );
            }
        });


        reviewPly = moveRecords.length;

        isReviewingHistory = false;

        updateNavigationControls();
    }


    /* =====================================
       BOARD ORIENTATION
    ===================================== */

    function getDisplaySquares() {

        const squares = [];

        const ranks = playerColor === "BLACK"
            ? [1, 2, 3, 4, 5, 6, 7, 8]
            : [8, 7, 6, 5, 4, 3, 2, 1];

        const files = playerColor === "BLACK"
            ? ["h", "g", "f", "e", "d", "c", "b", "a"]
            : ["a", "b", "c", "d", "e", "f", "g", "h"];


        ranks.forEach(rank => {

            files.forEach(file => {

                squares.push(`${file}${rank}`);

            });

        });

        return squares;
    }


    /* =====================================
       CLEAR CHESSBOARD
    ===================================== */

    function clearBoard() {

        chessBoardElement.innerHTML = "";
    }


    /* =====================================
       RENDER CHESSBOARD
    ===================================== */

    function renderBoard(
        positionChess = chess,
        interactive = true
    ) {

        if (!positionChess) return;

        clearBoard();

        const board = positionChess.board();

        const displaySquares = getDisplaySquares();


        displaySquares.forEach(squareName => {

            const file =
                squareName.charCodeAt(0) - 97;

            const rank =
                Number(squareName[1]) - 1;

            const piece =
                board[7 - rank][file];


            const squareElement =
                document.createElement("button");

            squareElement.type = "button";

            squareElement.className = "chess-square";

            squareElement.dataset.square = squareName;


            const isLightSquare =
                (file + rank) % 2 === 1;

            squareElement.classList.add(
                isLightSquare ? "light" : "dark"
            );


            if (
                interactive &&
                selectedSquare === squareName
            ) {

                squareElement.classList.add("selected");
            }


            if (
                interactive &&
                legalTargets.includes(squareName)
            ) {

                const isCapture =
                    chess.get(squareName) !== null;

                squareElement.classList.add(
                    isCapture
                        ? "legal-capture"
                        : "legal-target"
                );
            }


            if (lastMoveSquares.includes(squareName)) {

                squareElement.classList.add("last-move");
            }


            if (piece) {

                const pieceElement =
                    document.createElement("span");

                pieceElement.className =
                    "chess-piece " +
                    (
                        piece.color === "w"
                            ? "white-piece"
                            : "black-piece"
                    );

                pieceElement.textContent =
                    PIECES[piece.color][piece.type];

                squareElement.appendChild(pieceElement);
            }


            squareElement.setAttribute(
                "aria-label",
                squareName
            );


            if (interactive) {

                squareElement.addEventListener(
                    "click",
                    () => handleSquareClick(squareName)
                );

            } else {

                squareElement.disabled = true;

                squareElement.tabIndex = -1;
            }


            chessBoardElement.appendChild(squareElement);

        });
    }


    /* =====================================
       HANDLE BOARD CLICK
    ===================================== */

    function handleSquareClick(square) {

        if (
            !chess ||
            !isGameActive ||
            isSubmittingMove ||
            isReviewingHistory ||
            isLeavingGame
        ) {
            return;
        }


        if (!isPlayersTurn()) {

            gameMessage.textContent =
                "Please wait for the AI to move.";

            return;
        }


        const clickedPiece = chess.get(square);


        if (selectedSquare) {

            if (square === selectedSquare) {

                selectedSquare = null;

                legalTargets = [];

                renderBoard();

                return;
            }


            if (legalTargets.includes(square)) {

                submitPlayerMove(
                    selectedSquare,
                    square
                );

                return;
            }


            if (
                clickedPiece &&
                clickedPiece.color === chess.turn()
            ) {

                selectPiece(square);

                return;
            }


            selectedSquare = null;

            legalTargets = [];

            renderBoard();

            return;
        }


        if (
            clickedPiece &&
            clickedPiece.color === chess.turn()
        ) {

            selectPiece(square);
        }
    }


    /* =====================================
       SELECT PIECE
    ===================================== */

    function selectPiece(square) {

        selectedSquare = square;

        const moves = chess.moves({

            square: square,

            verbose: true

        });

        legalTargets = moves.map(
            move => move.to
        );

        renderBoard();
    }


    /* =====================================
       CHECK PLAYER TURN
    ===================================== */

    function isPlayersTurn() {

        if (!chess) return false;

        return (

            (
                chess.turn() === "w" &&
                playerColor === "WHITE"
            ) ||

            (
                chess.turn() === "b" &&
                playerColor === "BLACK"
            )

        );
    }


    /* =====================================
       SUBMIT PLAYER MOVE
    ===================================== */

    async function submitPlayerMove(from, to) {

        if (
            !currentGame ||
            !chess ||
            isSubmittingMove ||
            isLeavingGame
        ) {
            return;
        }


        const temporaryChess =
            new Chess(chess.fen());

        let move;


        try {

            move = temporaryChess.move({

                from: from,

                to: to,

                promotion: "q"

            });

        } catch (error) {

            console.error(
                "Move validation error:",
                error
            );

            return;
        }


        if (!move) return;


        const uci =
            move.from +
            move.to +
            (move.promotion || "");


        isSubmittingMove = true;

        selectedSquare = null;

        legalTargets = [];

        gameError.textContent = "";

        gameMessage.textContent =
            "Sending your move...";

        renderBoard();


        try {

            const response = await submitChessMove(
                currentGame.id,
                uci
            );


            if (!response.game) {

                throw new Error(
                    "The server did not return updated game information."
                );
            }


            updateGameFromServer(response.game);


        } catch (error) {

            console.error(
                "Move submission error:",
                error
            );

            gameError.textContent = error.message;


            try {

                const response = await getChessGame(
                    currentGame.id
                );

                const refreshedGame =
                    response.game || response;

                updateGameFromServer(refreshedGame);


            } catch (refreshError) {

                console.error(
                    "Game refresh error:",
                    refreshError
                );

                gameMessage.textContent =
                    "Could not refresh the game. Please try again.";
            }


        } finally {

            isSubmittingMove = false;
        }
    }


    /* =====================================
       UPDATE GAME FROM SERVER
    ===================================== */

    function updateGameFromServer(game) {

        currentGame = game;

        chess = new Chess(game.current_fen);

        if (
            game.player_time_remaining_ms !== null &&
            game.player_time_remaining_ms !== undefined
        ) {

            playerRemainingMs =
                Number(game.player_time_remaining_ms);
        }


        if (
            game.opponent_time_remaining_ms !== null &&
            game.opponent_time_remaining_ms !== undefined
        ) {

            opponentRemainingMs =
                Number(game.opponent_time_remaining_ms);
        }


        selectedSquare = null;

        legalTargets = [];


        const moves = game.moves || [];


        if (moves.length > 0) {

            const latestMove =
                moves[moves.length - 1];

            if (latestMove.uci) {

                lastMoveSquares = [

                    latestMove.uci.substring(0, 2),

                    latestMove.uci.substring(2, 4)

                ];
            }

        } else {

            lastMoveSquares = [];
        }


        buildPositionHistory(game);

        renderBoard();

        renderMoveHistory();

        updateGameStatus(game);

        updateClocks();


        if (isActiveGame(game)) {

            isGameActive = true;

            startClock();

        } else {

            finishGame(game);
        }
    }


    /* =====================================
       RENDER MOVE HISTORY
    ===================================== */

    function renderMoveHistory() {

        moveHistory.innerHTML = "";

        if (!moveRecords.length) {

            const emptyMessage =
                document.createElement("p");

            emptyMessage.textContent =
                "No moves yet.";

            moveHistory.appendChild(emptyMessage);

            updateNavigationControls();

            return;
        }


        const movePairs = new Map();


        moveRecords.forEach(move => {

            const moveNumber =
                Number(move.move_number) ||
                Math.floor(move.originalIndex / 2) + 1;


            if (!movePairs.has(moveNumber)) {

                movePairs.set(moveNumber, {

                    number: moveNumber,

                    white: null,

                    black: null

                });
            }


            const pair = movePairs.get(moveNumber);

            const mover =
                String(move.mover || "").toUpperCase();


            if (
                mover.includes("WHITE") ||
                mover === "W"
            ) {

                pair.white = move;

            } else if (
                mover.includes("BLACK") ||
                mover === "B"
            ) {

                pair.black = move;

            } else if (
                move.originalIndex % 2 === 0
            ) {

                pair.white = move;

            } else {

                pair.black = move;
            }
        });


        [...movePairs.values()].forEach(pair => {

            const row =
                document.createElement("div");

            row.className = "move-item";


            const number =
                document.createElement("span");

            number.textContent =
                `${pair.number}.`;


            const notation =
                document.createElement("div");


            const whiteButton =
                document.createElement("button");

            whiteButton.type = "button";

            whiteButton.textContent =
                pair.white?.san || "...";

            whiteButton.disabled =
                !pair.white;


            if (pair.white) {

                whiteButton.addEventListener(
                    "click",
                    () => {

                        showReviewedPosition(
                            pair.white.ply
                        );

                    }
                );
            }


            const blackButton =
                document.createElement("button");

            blackButton.type = "button";

            blackButton.textContent =
                pair.black?.san || "";

            blackButton.disabled =
                !pair.black;


            if (pair.black) {

                blackButton.addEventListener(
                    "click",
                    () => {

                        showReviewedPosition(
                            pair.black.ply
                        );

                    }
                );
            }


            notation.appendChild(whiteButton);

            notation.appendChild(blackButton);


            row.appendChild(number);

            row.appendChild(notation);


            moveHistory.appendChild(row);
        });


        updateNavigationControls();

        highlightReviewedMove();

        moveHistory.scrollTop =
            moveHistory.scrollHeight;
    }


    /* =====================================
       SHOW REVIEWED POSITION
    ===================================== */

    function showReviewedPosition(ply) {

        if (!positionHistory.length) return;


        const safePly = Math.max(

            0,

            Math.min(
                ply,
                positionHistory.length - 1
            )

        );


        reviewPly = safePly;


        isReviewingHistory =
            reviewPly !== positionHistory.length - 1;


        const reviewedChess =
            new Chess(positionHistory[reviewPly]);


        selectedSquare = null;

        legalTargets = [];


        if (reviewPly > 0) {

            const previousMove =
                moveRecords[reviewPly - 1];

            lastMoveSquares = [

                previousMove.uci.substring(0, 2),

                previousMove.uci.substring(2, 4)

            ];

        } else {

            lastMoveSquares = [];
        }


        renderBoard(
            reviewedChess,
            false
        );


        if (isReviewingHistory) {

            reviewModeMessage.hidden = false;

            gameMessage.textContent =
                "You are reviewing a previous position. Return to the latest move to continue playing.";

        } else {

            reviewModeMessage.hidden = true;

            if (currentGame) {
                updateGameStatus(currentGame);
            }
        }


        updateNavigationControls();

        highlightReviewedMove();
    }


    /* =====================================
       RETURN TO LATEST POSITION
    ===================================== */

    function returnToLatestPosition() {

        if (!positionHistory.length) return;


        reviewPly =
            positionHistory.length - 1;

        isReviewingHistory = false;

        reviewModeMessage.hidden = true;


        if (
            currentGame &&
            currentGame.moves &&
            currentGame.moves.length > 0
        ) {

            const latestMove =
                currentGame.moves[
                    currentGame.moves.length - 1
                ];


            lastMoveSquares = latestMove.uci
                ? [

                    latestMove.uci.substring(0, 2),

                    latestMove.uci.substring(2, 4)

                ]
                : [];

        } else {

            lastMoveSquares = [];
        }


        renderBoard(
            chess,
            true
        );


        if (currentGame) {
            updateGameStatus(currentGame);
        }


        updateNavigationControls();

        highlightReviewedMove();
    }


    /* =====================================
       UPDATE NAVIGATION CONTROLS
    ===================================== */

    function updateNavigationControls() {

        if (!reviewNavigation) return;


        const latestPly = Math.max(

            0,

            positionHistory.length - 1

        );


        reviewNavigation.firstButton.disabled =
            reviewPly <= 0;

        reviewNavigation.previousButton.disabled =
            reviewPly <= 0;

        reviewNavigation.nextButton.disabled =
            reviewPly >= latestPly;

        reviewNavigation.latestButton.disabled =
            reviewPly >= latestPly;


        reviewPositionLabel.textContent =
            `${reviewPly} / ${latestPly}`;


        if (reviewModeMessage) {

            reviewModeMessage.hidden =
                !isReviewingHistory;
        }
    }


    /* =====================================
       HIGHLIGHT REVIEWED MOVE
    ===================================== */

    function highlightReviewedMove() {

        if (!moveHistory) return;


        moveHistory.querySelectorAll(
            ".move-item button"
        ).forEach(button => {

            button.classList.remove(
                "review-active"
            );

        });


        if (reviewPly <= 0) return;


        const reviewedMove =
            moveRecords[reviewPly - 1];

        if (!reviewedMove) return;


        const moveButtons =
            moveHistory.querySelectorAll(
                ".move-item button"
            );


        moveButtons.forEach(button => {

            if (
                button.textContent === reviewedMove.san
            ) {

                button.classList.add(
                    "review-active"
                );
            }
        });
    }


    /* =====================================
       UPDATE GAME STATUS
    ===================================== */

    function updateGameStatus(game) {

        if (!game || !chess) return;


        if (!isActiveGame(game)) {

            gameStatus.textContent =
                "Game completed";

            return;
        }


        if (chess.in_checkmate()) {

            gameStatus.textContent =
                "Checkmate";

            gameMessage.textContent =
                "The game has ended.";

        } else if (chess.in_check()) {

            gameStatus.textContent =
                "Check";

            gameMessage.textContent =
                "The king is under attack.";

        } else if (chess.in_draw()) {

            gameStatus.textContent =
                "Draw";

            gameMessage.textContent =
                "The position is drawn.";

        } else {

            gameStatus.textContent =
                "Game in progress";


            const playerTurn =
                isPlayersTurn();


            gameMessage.textContent =
                playerTurn
                    ? "Your turn. Make your move."
                    : "Dare2Mate AI is thinking...";
        }
    }


    /* =====================================
       GAME RESULT
    ===================================== */

    function finishGame(game) {

        stopClock();

        isGameActive = false;

        let title = "Game Completed";

        let message = "This game has ended.";


        const result =
            String(game.result || "").trim();


        const endReason =
            String(game.end_reason || "")
                .replace(/_/g, " ")
                .toLowerCase();


        if (result === "1-0") {

            title = playerColor === "WHITE"
                ? "You Won!"
                : "AI Won!";

        } else if (result === "0-1") {

            title = playerColor === "BLACK"
                ? "You Won!"
                : "AI Won!";

        } else if (result === "1/2-1/2") {

            title = "It's a Draw!";
        }


        if (endReason) {

            message =
                `Game ended: ${endReason}.`;
        }


        if (title === "You Won!") {

            message +=
                " Congratulations! Keep winning to unlock the owner challenge.";
        }


        showResult(
            title,
            message
        );


        // The server updates the win streak when it completes the game.
        // Reload the authenticated profile to display the saved streak.
        refreshOwnerChallengeProgress();
    }


    /* =====================================
       FORMAT CLOCK
    ===================================== */

    function formatClock(milliseconds) {

        const totalSeconds = Math.max(

            0,

            Math.ceil(milliseconds / 1000)

        );


        const minutes =
            Math.floor(totalSeconds / 60);

        const seconds =
            totalSeconds % 60;


        return (

            String(minutes).padStart(2, "0") +

            ":" +

            String(seconds).padStart(2, "0")

        );
    }


    /* =====================================
       UPDATE CLOCK DISPLAY
    ===================================== */

    function updateClocks() {

        playerClock.textContent =
            formatClock(playerRemainingMs);

        opponentClock.textContent =
            formatClock(opponentRemainingMs);


        playerClock.classList.remove(
            "active",
            "low-time"
        );

        opponentClock.classList.remove(
            "active",
            "low-time"
        );


        const activeElement = isPlayersTurn()
            ? playerClock
            : opponentClock;


        activeElement.classList.add("active");


        if (playerRemainingMs <= 30000) {

            playerClock.classList.add("low-time");
        }

        if (opponentRemainingMs <= 30000) {

            opponentClock.classList.add("low-time");
        }
    }


    /* =====================================
       STOP CLOCK
    ===================================== */

    function stopClock() {

        if (clockInterval) {

            clearInterval(clockInterval);

            clockInterval = null;
        }

        activeClock = null;
    }


    /* =====================================
       START CLOCK
    ===================================== */

    function startClock() {

        stopClock();

        if (
            !isGameActive ||
            !chess ||
            isLeavingGame
        ) return;


        activeClock = isPlayersTurn()
            ? "player"
            : "opponent";


        clockInterval = setInterval(() => {

            if (
                !isGameActive ||
                isSubmittingMove ||
                isLeavingGame
            ) {
                return;
            }


            if (activeClock === "player") {

                playerRemainingMs -= 1000;

            } else {

                opponentRemainingMs -= 1000;
            }


            updateClocks();

        }, 1000);
    }


    /* =====================================
       RESIGN GAME
    ===================================== */

    async function resignCurrentGame() {

        if (
            !currentGame ||
            !isGameActive ||
            isSubmittingMove ||
            isLeavingGame
        ) {
            return;
        }


        const confirmed = window.confirm(
            "Are you sure you want to resign this game?"
        );


        if (!confirmed) return;


        resignButton.disabled = true;

        resignButton.textContent =
            "Resigning...";


        try {

            const response = await resignChessGame(
                currentGame.id
            );


            if (!response || !response.game) {

                throw new Error(
                    "The server did not confirm the resignation."
                );
            }

            currentGame = response.game;

            if (isActiveGame(currentGame)) {

                throw new Error(
                    "The server has not completed the game yet."
                );
            }

            if (currentGame.current_fen) {

                chess = new Chess(
                    currentGame.current_fen
                );
            }


            finishGame(currentGame);


        } catch (error) {

            console.error(
                "Resignation error:",
                error
            );

            gameError.textContent =
                error.message;

            if (
                currentGame &&
                isActiveGame(currentGame)
            ) {
                isGameActive = true;

                startClock();
            }


        } finally {

            resignButton.disabled = false;

            resignButton.textContent =
                "Resign Game";
        }
    }


    /* =====================================
       OWNER CHALLENGE POPUP EVENTS
    ===================================== */

    if (ownerChallengeClose) {
        ownerChallengeClose.addEventListener(
            "click",
            closeOwnerChallengePopup
        );
    }

    if (ownerChallengeContinue) {
        ownerChallengeContinue.addEventListener(
            "click",
            closeOwnerChallengePopup
        );
    }

    if (ownerChallengePopup) {
        ownerChallengePopup.addEventListener(
            "click",
            (event) => {

                if (event.target === ownerChallengePopup) {
                    closeOwnerChallengePopup();
                }

            }
        );
    }

    document.addEventListener("keydown", event => {

        if (
            event.key === "Escape" &&
            ownerChallengePopup &&
            !ownerChallengePopup.hidden
        ) {
            closeOwnerChallengePopup();
        }

    });


    /* =====================================
       EVENT LISTENERS
    ===================================== */

    startGameButton.addEventListener(
        "click",
        startNewGame
    );


    newGameButton.addEventListener(
        "click",
        leaveGameAndShowSetup
    );


    backToSetupButton.addEventListener(
        "click",
        leaveGameAndShowSetup
    );


    resultNewGameButton.addEventListener(
        "click",
        async () => {

            try {

                const resigned =
                    await resignActiveGameBeforeLeaving();

                if (!resigned) return;

                showSetup();

                await startNewGame();

            } catch (error) {

                gameError.textContent = error.message;

                setupMessage.textContent = error.message;
            }
        }
    );


    resultLobbyButton.addEventListener(
        "click",
        leaveGameAndShowSetup
    );


    resignButton.addEventListener(
        "click",
        resignCurrentGame
    );


    /* =====================================
       LOGOUT
    ===================================== */

    logoutButton.addEventListener(
        "click",
        async () => {

            if (isLeavingGame) return;

            logoutButton.disabled = true;

            logoutButton.textContent =
                "Checking active game...";


            try {

                const resigned =
                    await resignActiveGameBeforeLeaving();

                if (!resigned) {
                    throw new Error(
                        "Please wait for the current game to finish."
                    );
                }

            } catch (error) {

                console.error(
                    "Logout resignation error:",
                    error
                );

                gameError.textContent =
                    error.message;

                logoutButton.disabled = false;

                logoutButton.textContent =
                    "Logout";

                return;
            }


            logoutButton.textContent =
                "Logging out...";


            try {

                await logoutUser();

            } catch (error) {

                console.error(
                    "Logout error:",
                    error
                );

            } finally {

                localStorage.removeItem(
                    "dare2mate_token"
                );

                sessionStorage.removeItem(
                    "dare2mate_username"
                );

                window.location.href =
                    "index.html";
            }
        }
    );


    /* =====================================
       HANDLE PAGE EXIT / TAB CLOSURE
    ===================================== */

    window.addEventListener(
        "pagehide",
        (event) => {

            // Do not skip this request for BFCache navigation.
            // The browser Back button can also trigger pagehide
            // with event.persisted === true.

            if (
                !currentGame ||
                !isGameActive ||
                !isActiveGame(currentGame) ||
                exitResignationStarted
            ) {
                return;
            }

            exitResignationStarted = true;

            stopClock();

            if (
                typeof resignChessGameOnExit === "function"
            ) {

                resignChessGameOnExit(currentGame.id);

            } else {

                console.error(
                    "Page-exit resignation helper is unavailable."
                );
            }
        }
    );


    /* =====================================
       INITIALIZE LOBBY
    ===================================== */

    async function initializeLobby() {

        createMoveNavigation();

        await loadProfile();

        if (
            localStorage.getItem("dare2mate_token")
        ) {

            showSetup();
        }
    }


    initializeLobby();

});
