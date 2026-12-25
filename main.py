import os
from app import create_app
from app.extensions import socketio

app = create_app()

if __name__ == '__main__':
    # Set HOST=0.0.0.0 only when deploying. Keep FLASK_DEBUG off there: the
    # debugger lets anyone who can reach it run code on the server.
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    print(f"Starting server on http://{host}:{port}")
    socketio.run(app, host=host, port=port, debug=debug)
