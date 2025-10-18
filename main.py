import os
from app import create_app
from flask_cors import CORS
from flask_socketio import SocketIO

app = create_app()
CORS(app, resources={r"/*": {"origins": "*"}})

# Configure SocketIO with proper settings
socketio = SocketIO(
    app, 
    cors_allowed_origins="*",
    async_mode='eventlet',
    logger=True,
    engineio_logger=True,
    ping_timeout=60,
    ping_interval=25
)

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    print(f"Starting server on port {port} with WebSocket support...")
    # Use eventlet for async WebSocket support
    socketio.run(app, host="0.0.0.0", port=port, debug=True, allow_unsafe_werkzeug=True)