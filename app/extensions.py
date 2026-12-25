import os
from flask_socketio import SocketIO  # type: ignore


def allowed_origins():
    """Browser origins allowed to call the API. Comma-separated CLIENT_ORIGINS."""
    raw = os.getenv("CLIENT_ORIGINS", "http://localhost:8080,http://127.0.0.1:8080")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


# The single SocketIO instance; create_app() attaches it to the Flask app.
socketio = SocketIO()
