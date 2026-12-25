from flask import Blueprint, jsonify  # type: ignore
from app.llm import PROVIDERS, LLMError, config_from_request, custom_url_allowed, generate, list_models

llm_bp = Blueprint('llm', __name__)


@llm_bp.app_errorhandler(LLMError)
def handle_llm_error(error):
    return jsonify({"error": error.message}), error.status


@llm_bp.route('/providers', methods=['GET'])
def providers():
    names = list(PROVIDERS) + (["custom"] if custom_url_allowed() else [])
    return jsonify({"providers": names}), 200


@llm_bp.route('/models', methods=['POST'])
def models():
    return jsonify({"models": list_models(config_from_request(require_model=False))}), 200


@llm_bp.route('/test', methods=['POST'])
def test_key():
    """Make one tiny request, since some providers list models without a key."""
    generate(config_from_request(), "Reply with the single word: ok")
    return jsonify({"ok": True}), 200
