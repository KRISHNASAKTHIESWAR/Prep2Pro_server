import os
import signal
import sys
import threading
from app import create_app
from app.extensions import socketio
from app.resume.utils import warm_up

app = create_app()

# Load the ATS models in the background so the first check is not slow.
threading.Thread(target=warm_up, daemon=True).start()

# For deployment, run one worker with many threads (a socket session must
# stay in one process):
#   gunicorn --worker-class gthread --workers 1 --threads 100 --bind 0.0.0.0:$PORT main:app
# To try that on a Mac, set OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES first.
if __name__ == '__main__':
    # Exit cleanly when stopped, so the Java grammar checker is stopped too.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    # Set HOST=0.0.0.0 only when deploying. Keep FLASK_DEBUG off there: the
    # debugger lets anyone who can reach it run code on the server.
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    print(f"Starting server on http://{host}:{port}")
    socketio.run(app, host=host, port=port, debug=debug, allow_unsafe_werkzeug=True)
