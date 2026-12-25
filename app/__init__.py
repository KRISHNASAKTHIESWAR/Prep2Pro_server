from dotenv import load_dotenv  # type: ignore

load_dotenv()

from flask import Flask  # type: ignore
from flask_cors import CORS  # type: ignore
from app.config import Config
from app.extensions import allowed_origins, socketio
from app.interview.routes import interview_bp
from app.llm.routes import llm_bp
from app.resume.routes import resume_bp
from app.testing.routes import test_bp
from app.user.routes import user_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    origins = allowed_origins()
    CORS(app, origins=origins)

    app.register_blueprint(resume_bp, url_prefix='/resume')
    app.register_blueprint(user_bp, url_prefix='/user')
    app.register_blueprint(test_bp, url_prefix='/testing')
    app.register_blueprint(interview_bp, url_prefix='/interview')
    app.register_blueprint(llm_bp, url_prefix='/llm')

    # Socket.IO loggers stay off: they print interview content.
    socketio.init_app(
        app,
        cors_allowed_origins=origins,
        async_mode='threading',
        ping_timeout=60,
        ping_interval=25,
    )

    return app
