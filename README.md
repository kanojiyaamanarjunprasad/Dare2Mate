# ♟️ Dare2Mate – Dare to Mate?

### An AI-Powered Chess Platform with a Custom History-Aware Deep Learning Model

\<p align="center">   \<strong>Challenge the AI. Test Your Strategy. Dare to Mate!\</strong> \</p>

\<p align="center">   A chess platform powered by a custom-trained Convolutional Neural Network (CNN) that predicts chess moves using board positions and recent move history. \</p>

---

## 📌 About The Project

**Dare2Mate** is an AI-powered chess application designed to provide an interactive chess-playing experience against a custom-trained Artificial Intelligence opponent.

Unlike traditional chess applications that rely entirely on predefined chess engines, Dare2Mate incorporates a custom-trained, history-aware CNN model that learns chess move patterns from historical chess games.

The system analyzes chessboard positions along with recent move history to predict possible moves. It also incorporates tactical-risk evaluation to improve move selection.

The platform combines:

- A custom-trained Chess AI.
- A history-aware CNN deep learning architecture.
- Tactical-risk-aware move prediction.
- A Django REST Framework backend.
- An interactive JavaScript chess interface.
- User authentication and profile management.
- Game history and time management.
- Administrative dashboard and notification system.

The primary objective of Dare2Mate is to combine Machine Learning, Deep Learning, Chess Theory and Full-Stack Web Development into a single interactive application.

---

## 🎯 Project Objectives

1. Develop a custom AI model capable of predicting chess moves.
2. Train the model using historical chess game datasets.
3. Incorporate recent move history into chessboard representations.
4. Implement tactical-risk evaluation during move prediction.
5. Develop a secure backend for game management and user authentication.
6. Provide an interactive frontend for playing chess against AI.
7. Maintain complete game records and player statistics.
8. Implement an administrative system for player management and notifications.

---

## ✨ Key Features

### ♟️ 1. AI-Powered Chess Opponent

- Play chess against a custom-trained AI model.
- Predict moves using a History-Aware CNN.
- Analyze the current chessboard position.
- Consider recent chess move history.
- Filter predictions using legal chess moves.
- Apply tactical-risk adjustments to move selection.

### 🧠 2. Custom Deep Learning Model

- Custom CNN architecture built using PyTorch.
- History-aware input representation.
- Residual convolutional blocks.
- Multi-class chess move prediction.
- Model training and fine-tuning.
- Model checkpoints and evaluation reports.

### ⏱️ 3. Multiple Time Controls

Choose from three available chess time controls:

- 5 Minutes
- 10 Minutes
- 20 Minutes

The backend manages player and AI clocks independently.

### 👤 4. User Authentication and Profiles

- User registration.
- Password-based authentication.
- Token-based API authentication.
- User profile management.
- Player win streak tracking.
- Best win streak tracking.
- Owner challenge unlock status.

### 📊 5. Game History and Management

- Store completed and active games.
- Maintain chess move history.
- Store FEN positions.
- Store PGN game notation.
- Track game results.
- Record checkmate, resignation and timeout results.
- Manage game lifecycle.

### 🔔 6. Notification System

- Player notifications.
- Admin-to-player messaging.
- Notification read status.
- Owner-match invitation generation.
- Invitation token management.
- Invitation expiration tracking.

### 🛡️ 7. Administrative Dashboard

- View registered players.
- Monitor player information.
- Access game history.
- Inspect game details.
- Send notifications.
- Generate owner-match invitations.

### 🏆 8. Owner Challenge System

Dare2Mate includes a win-streak-based owner challenge unlocking mechanism.

- Tracks consecutive wins against AI.
- Unlocks the owner challenge after five consecutive wins.
- Maintains challenge completion status.
- Supports administrative invitation generation.

---

## 🏗️ System Architecture

Dare2Mate follows a modular architecture consisting of four major components:

1. Frontend
2. Backend
3. AI Engine
4. Chess Game Logic

### Architecture Diagram

```mermaid
flowchart TD
    A[User / Admin] --> B[Frontend]
    B --> C[HTML / CSS / JavaScript]
    C --> D[Django REST Framework]

    D --> E[Accounts]
    D --> F[Games]
    D --> G[AI Engine]
    D --> H[Notifications]

    G --> I[History-Aware CNN]
    G --> J[Tactical Risk Evaluation]

    F --> K[python-chess]
    D --> L[PostgreSQL Database]

    L --> M[Users]
    L --> N[Games and Moves]
    L --> O[Notifications]
```

### Chess Move Execution Flow

1. The player makes a move on the chessboard.
2. The frontend sends the move in UCI notation to the Django backend.
3. The backend retrieves the current game state.
4. The move is validated using `python-chess`.
5. The valid player move is recorded.
6. The AI Engine receives the updated board position and recent move history.
7. The History CNN generates move predictions.
8. The prediction system selects a legal move with tactical-risk consideration.
9. The AI move is validated and recorded.
10. The backend updates the FEN, PGN and clock information.
11. The updated game state is returned to the frontend.

---

## 🧠 AI Model Architecture

The most important technical component of Dare2Mate is its custom-trained History-Aware CNN.

### Model Name

`Dare2MateHistoryCNN`

### Architecture Overview

The model uses a Convolutional Neural Network with residual blocks to extract chessboard features and predict chess moves.

**Model configuration:**

| Parameter           | Value             |
| ------------------- | ----------------- |
| Framework           | PyTorch           |
| Model Type          | History-Aware CNN |
| Input Channels      | 26                |
| Chessboard Size     | 8 × 8             |
| CNN Channels        | 32                |
| Residual Blocks     | 3                 |
| Hidden Features     | 256               |
| Dropout             | 0.3               |
| Output Move Classes | 1,776             |

### Input Representation

The model receives 26 input channels:

- 18 original chessboard feature planes.
- 8 additional history feature planes.

The input tensor has the following shape:

```python
(batch_size, 26, 8, 8)
```

Recent move history is incorporated to provide additional context about the current chess position.

### CNN Architecture

```mermaid
flowchart TD
    A["Input Tensor (26 × 8 × 8)"] --> B["Initial Convolution (26 → 32)"]
    B --> C["Batch Normalization"]
    C --> D["ReLU"]
    D --> E["Residual Block 1"]
    E --> F["Residual Block 2"]
    F --> G["Residual Block 3"]
    G --> H["Flatten"]
    H --> I["Fully Connected (16384 → 256)"]
    I --> J["ReLU"]
    J --> K["Dropout (0.3)"]
    K --> L["Output Classifier (256 → 1776)"]
    L --> M["Move Predictions"]
```

### AI Training Pipeline

The AI development pipeline consists of the following stages:

1. Collect historical chess game datasets.
2. Extract chess positions and moves.
3. Clean and validate the datasets.
4. Split the dataset into training, validation and testing sets.
5. Generate numerical chessboard features.
6. Generate historical move features.
7. Train the History CNN model.
8. Fine-tune the trained model.
9. Save model checkpoints.
10. Evaluate prediction accuracy and tactical-risk behaviour.

### Model Prediction and Tactical Evaluation

The AI prediction system uses:

- Trained CNN predictions.
- Chess move-class mapping.
- Legal move filtering.
- Recent move history.
- Tactical-risk evaluation.

The model produces scores for possible move classes. The prediction pipeline uses the mapping and current legal moves to identify playable candidate moves.

**Note:** The model is a learned move-prediction system, not a complete replacement for a traditional chess engine's search and evaluation algorithms.

### AI Evaluation

The repository includes a held-out evaluation containing 3,956 chess positions.

The recorded results compare the original CNN predictions against tactically adjusted predictions.

| Metric         | Original CNN | Tactical Adjustment |
| -------------- | -----------: | ------------------: |
| Top-1 Accuracy |       32.76% |              34.15% |
| Top-3 Accuracy |       51.87% |              54.42% |
| Top-5 Accuracy |       59.96% |              62.29% |

These values represent agreement with historical target moves in the evaluation dataset. They should not be interpreted as chess Elo ratings or proof of playing strength.

---

## 🛠️ Technology Stack

### Frontend

| Technology      | Purpose                              |
| --------------- | ------------------------------------ |
| HTML5           | Application structure                |
| CSS3            | User interface styling               |
| JavaScript      | Frontend functionality               |
| Chess.js 0.10.3 | Chessboard move and game interaction |

### Backend

| Technology                  | Purpose                       |
| --------------------------- | ----------------------------- |
| Python                      | Backend programming language  |
| Django                      | Backend web framework         |
| Django REST Framework       | REST API development          |
| Django Token Authentication | API authentication            |
| django-cors-headers         | Cross-origin resource sharing |

### Artificial Intelligence and Machine Learning

| Technology   | Purpose                      |
| ------------ | ---------------------------- |
| PyTorch      | Deep learning framework      |
| CNN          | Chess move prediction        |
| NumPy        | Numerical operations         |
| Pandas       | Dataset processing           |
| python-chess | Chessboard and move handling |

### Database

| Technology | Purpose                        |
| ---------- | ------------------------------ |
| PostgreSQL | Production relational database |
| Neon       | Managed PostgreSQL hosting     |

### Deployment and Hosting

| Technology       | Purpose                        |
| ---------------- | ------------------------------ |
| Cloudflare Pages | Frontend hosting               |
| Render           | Backend hosting                |
| Neon             | Cloud PostgreSQL database      |
| Gunicorn         | Python WSGI application server |
| WhiteNoise       | Static file serving            |

---

## 📂 Project Directory Structure

```text
Dare2Mate/
│
├── ai/
│   ├── dataset/
│   │   ├── raw/
│   │   ├── processed/
│   │   └── features/
│   │
│   ├── models/
│   │   └── chess_history_cnn.py
│   │
│   ├── preprocessing/
│   │   ├── extract_my_moves.py
│   │   ├── inspect_dataset.py
│   │   ├── prepare_features.py
│   │   ├── prepare_gru_features.py
│   │   ├── prepare_history_features.py
│   │   ├── split_dataset.py
│   │   └── validate_dataset.py
│   │
│   ├── training/
│   │   ├── history_dataset.py
│   │   ├── metrics.py
│   │   ├── move_class_mapping.json
│   │   ├── move_mapping.py
│   │   ├── train_history_model.py
│   │   ├── train_history_model_recovery_exp1.py
│   │   └── checkpoints/
│   │
│   └── evaluation/
│       ├── predict_move.py
│       ├── analyze_error_patterns.py
│       ├── analyze_history_errors.py
│       ├── analyze_move_coverage.py
│       ├── analyze_move_distribution.py
│       ├── evaluate_tactical_safety_on_games.py
│       ├── evaluate_tactical_safety_on_heldout_test.py
│       └── other evaluation scripts
│
├── backend/
│   ├── manage.py
│   │
│   ├── config/
│   │   ├── settings.py
│   │   ├── urls.py
│   │   ├── wsgi.py
│   │   ├── asgi.py
│   │   └── email_backend.py
│   │
│   ├── accounts/
│   │   ├── models.py
│   │   ├── serializers.py
│   │   ├── views.py
│   │   ├── urls.py
│   │   └── migrations/
│   │
│   ├── games/
│   │   ├── models.py
│   │   ├── serializers.py
│   │   ├── views.py
│   │   ├── history_views.py
│   │   ├── lifecycle_views.py
│   │   ├── urls.py
│   │   └── migrations/
│   │
│   ├── ai_engine/
│   │   ├── models.py
│   │   ├── services.py
│   │   ├── views.py
│   │   └── admin.py
│   │
│   └── notifications/
│       ├── models.py
│       ├── serializers.py
│       ├── views.py
│       ├── urls.py
│       ├── admin.py
│       └── migrations/
│
├── frontend/
│   ├── index.html
│   ├── dashboard.html
│   ├── lobby.html
│   ├── admin-dashboard.html
│   │
│   ├── css/
│   │   ├── style.css
│   │   ├── dashboard.css
│   │   ├── lobby.css
│   │   └── admin-dashboard.css
│   │
│   ├── js/
│   │   ├── api.js
│   │   ├── homepage.js
│   │   ├── dashboard.js
│   │   ├── lobby.js
│   │   ├── admin-dashboard.js
│   │   ├── admin-notifications.js
│   │   ├── notifications.js
│   │   └── route-guard.js
│   │
│   └── assets/
│       └── images/
│
├── games/
│   └── views.py
│
├── requirements.txt
├── project_structure.txt
├── Dare2Mate_notification_source.txt
├── .gitignore
└── README.md
```

---

## 🗄️ Database Design

Dare2Mate uses Django ORM to manage application data.

### Main Database Models

#### 1. User

Custom user model extending Django's `AbstractUser`.

Important fields:

- username
- display_name
- current_win_streak
- best_win_streak
- owner_challenge_unlocked
- owner_challenge_completed

#### 2. ChessGame

Stores chess game information.

Important fields:

- player
- opponent_type
- player_color
- time_control_minutes
- status
- result
- end_reason
- initial_fen
- current_fen
- pgn
- player_time_remaining_ms
- opponent_time_remaining_ms
- started_at
- completed_at

#### 3. GameMove

Stores individual moves made during a chess game.

Important fields:

- game
- ply_number
- move_number
- mover
- san
- uci
- fen_before
- fen_after
- played_at

#### 4. Notification

Stores notifications and messages sent to players.

#### 5. OwnerMatchInvitation

Manages owner-match invitation records, including invitation tokens, status and expiration.

---

## 🔌 REST API Documentation

The backend exposes REST APIs for authentication, game management, player history and notifications.

Base URL (local development):

```text
http://127.0.0.1:8000/api/
```

### Health Check

| Method | Endpoint   | Description           |
| ------ | ---------- | --------------------- |
| GET    | `/health/` | Backend health status |

### Account APIs

| Method | Endpoint                   | Description           |
| ------ | -------------------------- | --------------------- |
| POST   | `/accounts/register/`      | Register a new user   |
| POST   | `/accounts/login/`         | Authenticate user     |
| POST   | `/accounts/logout/`        | Logout user           |
| GET    | `/accounts/profile/`       | Retrieve user profile |
| PATCH  | `/accounts/profile/`       | Update user profile   |
| GET    | `/accounts/admin/players/` | Retrieve player list  |

### Chess Game APIs

| Method | Endpoint                   | Description           |
| ------ | -------------------------- | --------------------- |
| POST   | `/games/`                  | Create a chess game   |
| GET    | `/games/history/`          | Retrieve game history |
| GET    | `/games/{game_id}/`        | Retrieve game details |
| POST   | `/games/{game_id}/move/`   | Submit a chess move   |
| POST   | `/games/{game_id}/resign/` | Resign from a game    |
| GET    | `/games/admin/`            | Admin game history    |
| GET    | `/games/admin/{game_id}/`  | Admin game details    |

### Notification APIs

| Method | Endpoint                                  | Description               |
| ------ | ----------------------------------------- | ------------------------- |
| GET    | `/notifications/`                         | Retrieve notifications    |
| POST   | `/notifications/{id}/read/`               | Mark notification as read |
| POST   | `/notifications/admin/send-message/`      | Send player message       |
| GET    | `/notifications/admin/history/`           | Notification history      |
| POST   | `/notifications/admin/create-invitation/` | Create owner invitation   |
| GET    | `/notifications/admin/invitations/`       | Retrieve invitations      |

Protected endpoints use token-based authentication.

Authentication header:

```http
Authorization: Token YOUR_AUTH_TOKEN
```

---

## 💻 Local Development Setup

Follow these instructions to run Dare2Mate on your local Windows machine.

### Prerequisites

- Python 3.11
- Git
- Visual Studio Code (recommended)
- A modern web browser

### Step 1: Clone the Repository

```bash
git clone https://github.com/kanojiyaamanarjunprasad/Dare2Mate.git
```

Navigate to the project directory:

```bash
cd Dare2Mate
```

### Step 2: Open Two Separate Terminals

Run the backend and frontend independently using two different terminals.

### Terminal 1 – Start Django Backend

Navigate to the backend directory:

```cmd
cd C:\Users\Aman\Desktop\Dare2Mate\backend
```

Start the Django development server using the project's virtual environment:

```cmd
..\.venv\Scripts\python.exe manage.py runserver
```

Backend URL:

```text
http://127.0.0.1:8000/
```

Keep this terminal running.

### Terminal 2 – Start Frontend

Open a second terminal and navigate to the frontend directory:

```cmd
cd C:\Users\Aman\Desktop\Dare2Mate\frontend
```

Start the frontend HTTP server using Python 3.11:

```cmd
py -3.11 -m http.server 5500
```

Frontend URL:

```text
http://127.0.0.1:5500/
```

Open the frontend URL in your browser.

**Important:** Both terminals must remain active while using the locally running application.

The commands above reflect the current Windows development setup. If you clone the project into a different directory, update the paths accordingly.

---

## 🌐 Production Deployment Architecture

Dare2Mate uses a cloud-based deployment architecture with separate frontend hosting, backend hosting and database hosting.
Live weblink: https://dare2mate.amankanojiya627.workers.dev/

### Deployment Services

| Component | Platform         | Purpose                     |
| --------- | ---------------- | --------------------------- |
| Frontend  | Cloudflare Pages | Static frontend hosting     |
| Backend   | Render           | Django application hosting  |
| Database  | Neon             | Managed PostgreSQL database |

### Deployment Architecture

```mermaid
flowchart TD
    A[Internet / Users] --> B[Cloudflare Pages]
    B --> C[Frontend HTML CSS JavaScript]
    C --> D[REST API Requests]
    D --> E[Render - Django Backend]
    E --> F[AI Engine]
    E --> G[Game Management]
    E --> H[Neon PostgreSQL Database]
```

### 1. Frontend Deployment – Cloudflare Pages

The frontend is deployed using Cloudflare Pages.

Cloudflare Pages hosts the static application files, including:

- HTML pages.
- CSS stylesheets.
- JavaScript files.
- Images and other static assets.

### 2. Backend Deployment – Render

The Django backend is deployed on Render.

Render hosts the backend application and provides:

- Django REST API services.
- User authentication.
- Chess game management.
- AI model integration.
- Notification management.
- Database connectivity.

Gunicorn is used as the production WSGI application server.

### 3. Database Deployment – Neon

Dare2Mate uses Neon as its managed PostgreSQL database provider.

Neon provides cloud-hosted PostgreSQL database infrastructure.

The Django backend connects to Neon through the PostgreSQL database connection configuration.

The database stores:

- User accounts.
- Player profiles.
- Chess game information.
- Individual chess moves.
- Game history.
- Notifications.
- Owner-match invitation records.

### Production Environment Configuration

The deployed application uses environment-based configuration.

Important environment variables include:

| Variable                   | Description                    |
| -------------------------- | ------------------------------ |
| `DJANGO_SECRET_KEY`        | Django secret key              |
| `DJANGO_DEBUG`             | Debug mode                     |
| `ALLOWED_HOSTS`            | Allowed backend hostnames      |
| `CORS_ALLOWED_ORIGINS`     | Allowed frontend origins       |
| `DATABASE_URL`             | Neon PostgreSQL connection URL |
| `EMAIL_HOST`               | SMTP server                    |
| `EMAIL_PORT`               | SMTP port                      |
| `EMAIL_HOST_USER`          | SMTP username                  |
| `EMAIL_HOST_PASSWORD`      | SMTP password or app password  |
| `DEFAULT_FROM_EMAIL`       | Default sender address         |
| `OWNER_NOTIFICATION_EMAIL` | Owner notification email       |
| `OWNER_LICHESS_URL`        | Owner's Lichess profile URL    |

**Production security requirements:**

- Set `DJANGO_DEBUG=False`.
- Configure a strong secret key.
- Restrict allowed hostnames.
- Configure Cloudflare Pages as an allowed CORS origin.
- Keep Neon database credentials private.
- Never commit environment secrets to GitHub.
- Use secure database connections.

---

## 🧪 Testing and Evaluation

Dare2Mate includes separate evaluation scripts for its AI model.

The evaluation module includes:

- Move prediction evaluation.
- Color distribution analysis.
- Move distribution analysis.
- Move coverage analysis.
- Historical prediction error analysis.
- Middlegame error analysis.
- Tactical safety evaluation.
- Held-out test evaluation.

AI prediction scripts are located in:

```text
ai/evaluation/
```

Model training scripts are located in:

```text
ai/training/
```

---

## 🔮 Future Improvements

Potential improvements for future versions include:

- Real-time multiplayer chess.
- WebSocket-based communication.
- Advanced AI search and position evaluation.
- Elo-based player rating system.
- Difficulty-level selection.
- Chess puzzles and training mode.
- Opening book integration.
- More detailed AI performance analytics.
- Automated backend testing.
- Docker-based deployment.
- Improved model inference performance.
- Completed owner-match acceptance and gameplay flow.

---

## 🎓 Academic and Technical Significance

Dare2Mate demonstrates the practical application of several important computer science concepts:

| Domain                  | Implementation                            |
| ----------------------- | ----------------------------------------- |
| Artificial Intelligence | Chess move prediction                     |
| Deep Learning           | CNN and residual learning                 |
| Machine Learning        | Training and evaluation                   |
| Data Processing         | Historical chess datasets                 |
| Backend Development     | Django REST Framework                     |
| Frontend Development    | HTML, CSS and JavaScript                  |
| Database Management     | PostgreSQL and Django ORM                 |
| API Development         | RESTful APIs                              |
| Game Development        | Chess move validation and game management |
| Cloud Computing         | Cloudflare, Render and Neon               |
| Software Engineering    | Modular application architecture          |

This project demonstrates how a custom deep learning model can be integrated into a complete, cloud-deployed full-stack application.

---

## 👨‍💻 Author

**Aman Kanojiya**

- GitHub: [@kanojiyaamanarjunprasad](https://github.com/kanojiyaamanarjunprasad)
- Project Repository: [Dare2Mate](https://github.com/kanojiyaamanarjunprasad/Dare2Mate)

---


---

\<p align="center">
&#x20; \<strong>♟️ Dare2Mate – Dare to Mate?\</strong>
&#x20; \<br>
&#x20; \<em>Think Strategically. Predict Intelligently. Play Fearlessly.\</em>
\</p>
