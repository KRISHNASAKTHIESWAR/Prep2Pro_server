# from flask import Blueprint, request, jsonify  # type: ignore
# from app.supabase_client import supabase_client
# from .utils import extract_text_from_pdf, problems_DS, problems_SDE
# import google.generativeai as genai  # type: ignore
# import os
# from dotenv import load_dotenv  # type: ignore
# from app.redis_client import redis_client
# import json
# from langchain_google_genai import GoogleGenerativeAIEmbeddings # type: ignore
# import pandas as pd
# from langchain_core.documents import Document  # type: ignore
# from langchain_community.vectorstores import FAISS # type: ignore
# import io
# from datetime import datetime
# from google.oauth2 import service_account # type: ignore

# interview_bp = Blueprint('interview', __name__)

# @interview_bp.route('/initialize', methods=['POST'])
# def initialize_interview():
#     # Initialize an interview session.
#     data = request.form
#     domain = data.get('domain').strip()
#     interview_type = data.get('type').strip()
#     resume = request.files.get('resume')
    
#     # Check for missing required fields
#     if not domain or not interview_type or not resume:
#         return jsonify({"error": "Missing required fields"}), 400

#     # Check for valid file format
#     if not resume.filename.endswith('.pdf'):
#         return jsonify({"error": "Invalid file format, only PDFs are allowed"}), 400
    
#     resume_text = extract_text_from_pdf(resume)

#     # Query domain ID
#     response = supabase_client.table("domains").select("id").eq("name", domain).execute()

#     if not response.data:
#         return jsonify({"error": f"No domain found for {domain}"}), 404
#     domain_id = response.data[0]["id"]

#     # Query round ID
#     response = supabase_client.table("rounds").select("id").eq("name", interview_type).execute()
#     if not response.data:
#         return jsonify({"error": f"No round found for {interview_type}"}), 404
#     round_id = response.data[0]["id"]
    
#     # Query interview rules
#     response = supabase_client.table("interview_rules").select("rule_content").eq("domain_id", domain_id).eq("round_id", round_id).execute()
#     if not response.data:
#         return jsonify({"error": "No rules found for the selected domain and type"}), 404

#     interview_rules = response.data[0]

#     # Create session state (In-Memory, Redis, or DB)
#     session_id = f"{domain}_{interview_type}_{resume.filename.split('.')[0]}"

#     #Problems retrieval from database
#     if interview_type == "TECHNICAL_1":
#         problems = problems_SDE()
#     if domain == "DS" and interview_type == "TECHNICAL":
#         problems = problems_DS()

#     session_data = {
#         "domain": domain,
#         "type": interview_type,
#         "resume": resume_text,
#         "rules": interview_rules,
#         "chat_history": [
#             {"role": "system", "content": "Hi I am Alice. I am your interviewer today. Could you please introduce yourself?"}
#         ],
#         "start_time": datetime.now().isoformat()  # Add start time
#     }
#     if 'problems' in locals() and problems:  # Check if problems is defined and not empty
#         session_data["problems"] = problems 
#     # Serialize session_data before storing it in Redis
#     session_data_str = json.dumps(session_data)

#     # Now store the serialized session_data in Redis
#     redis_client.hset(session_id, "session_data", session_data_str)

#     # For now, we'll return it as a response.
#     return jsonify({"session_id": session_id, "interviewer_response": session_data["chat_history"]}), 200

# @interview_bp.route('/next_question', methods=['POST'])
# def next_question():
#     data = request.form
#     session_id = data.get('session_id')
#     user_answer = data.get('user_answer')
#     st = datetime.now().isoformat()

#     if not session_id or not user_answer:
#         return jsonify({"error": "Missing session ID or user answer"}), 400

#     # Debugging to check the Redis key type
#     redis_key_type = redis_client.type(session_id)

#     if redis_key_type != 'hash':
#         return jsonify({"error": "Invalid Redis key type. Expected hash."}), 400

#     # Retrieve session data from Redis
#     session_data_str = redis_client.hget(session_id, 'session_data')
#     if session_data_str is None:
#         return jsonify({"error": "Invalid session ID or missing session data"}), 404

#     if isinstance(session_data_str, bytes):
#         session_data_str = session_data_str.decode('utf-8')

#     try:
#         session_data = json.loads(session_data_str)
#     except json.JSONDecodeError:
#         return jsonify({"error": "Error decoding session data"}), 500

#     # Update chat history
#     session_data["chat_history"].append({"role": "user", "content": user_answer})
#     start_time = session_data.get('start_time')
#     elapsed_time = (datetime.now() - datetime.fromisoformat(start_time)).total_seconds() / 60

#     interview_info = session_data["rules"]
#     chat_history = session_data["chat_history"]
#     resume_text = session_data["resume"]
#     problems = session_data.get("problems")

#     # RAG best practices file
#     try:
#         best_practices_file = supabase_client.storage.from_('ragfiles').download('answers_followup_questions.csv')
#         best_practices_file = io.BytesIO(best_practices_file)
#     except Exception as e:
#         print('Error fetching RAG file:', e)
#         best_practices_file = None

#     # Load .env and configure Gemini API
#     load_dotenv()
#     GEMINI_KEY = os.getenv('GEMINI_KEY')
#     if not GEMINI_KEY:
#         return jsonify({"error": "GEMINI_KEY not found in environment"}), 500

#     genai.configure(api_key=GEMINI_KEY)

#     # Embeddings for RAG
#     embeddings = GoogleGenerativeAIEmbeddings(model="models/embedding-001")

#     best_practice = []
#     if best_practices_file:
#         df = pd.read_csv(best_practices_file)
#         texts = df[['Answer', 'Follow-Up Question']].agg(' '.join, axis=1).tolist()
#         documents = [Document(page_content=text) for text in texts]
#         db = FAISS.from_documents(documents, embeddings)

#         def retrieve_info(query):
#             similar_response = db.similarity_search(query, k=3)
#             return [doc.page_content for doc in similar_response]

#         best_practice = retrieve_info(user_answer)

#     gemini_model = genai.GenerativeModel("gemini-1.5-flash")

#     prompt = f'''
#     You are a world-class interviewer with expertise in various technical domains. 
#     Your task is to frame a highly specific technical follow-up question based on the provided resources and context.

#     Context:
#     Interview Structure and Rules: {interview_info}
#     Best Practices for Question Framing: {best_practice}
#     Chat History of the Interview So Far: {chat_history}
#     This is the user's answer to your previous question : {user_answer}
#     This is the user' resume : {resume_text}
#     Current duration of the interview : {elapsed_time}

#     Instructions:
#     - Only ask ONE precise, medium-difficulty follow-up question at a time.
#     - If clarification is required, ask a short follow-up question.
#     - Maintain a formal tone.
#     - Do NOT start with "Given your...".
#     - If elapsed_time > 30 and interview_rules allow ending, respond with "conclude".
#     '''
#     if problems:
#         prompt += f"\nHere are the problems that should be included in this session: {problems}"

#     try:
#         response = gemini_model.generate_content(prompt)
#     except Exception as e:
#         print(f"Error occurred while fetching follow-up: {e}")
#         return jsonify({"error": "No follow-up available"}), 500

#     question = response.text.strip()

#     if "conclude" in question.lower():
#         conclusion_message = (
#             "Thank you so much for taking the time to talk with us today. "
#             "We really enjoyed learning more about your background and the skills you bring to the role. "
#             "We'll review everything and be in touch soon about the next steps. "
#             "If you have any questions in the meantime, feel free to reach out. Have a great day!"
#         )
#         return jsonify({"message": conclusion_message, "status_code": 408, "session_id": session_id}), 408

#     session_data["chat_history"].append({"role": "interviewer", "content": question})
#     session_data_str = json.dumps(session_data)
#     redis_client.hset(session_id, 'session_data', session_data_str)

#     return jsonify({"question": question}), 200


# @interview_bp.route('/improvements', methods=['POST'])
# def generate_improvements():
#     data = request.form
#     session_id = data.get('session_id')

#     if not session_id:
#         return jsonify({"error": "Missing session ID"}), 400

#     session_data_str = redis_client.hget(session_id, 'session_data')

#     if session_data_str is None:
#         return jsonify({"error": "Invalid session ID or missing session data"}), 404

#     # Decode the data if stored as bytes
#     if isinstance(session_data_str, bytes):
#         session_data_str = session_data_str.decode('utf-8')

#     # Deserialize session data (assuming it's stored as JSON)
#     try:
#         session_data = json.loads(session_data_str)
#     except json.JSONDecodeError:
#         return jsonify({"error": "Error decoding session data"}), 500

#     # Generate improvements using Gemini
#     chat_history = session_data["chat_history"]
#     load_dotenv()
#     GEMINI_KEY = os.getenv('GEMINI_KEY')
#     genai.configure(api_key=GEMINI_KEY)
#     gemini_model = genai.GenerativeModel("gemini-1.5-flash")

#     prompt = f'''
#     You are an expert interviewer. Based on the following chat history, provide detailed and constructive improvement suggestions for the user in bullet points:
#     {chat_history}
#     '''
#     try:
#         response = gemini_model.generate_content(prompt)
#         improvements = response.text
#     except Exception as e:
#         print(f"Error occurred while generating improvements: {e}")
#         return jsonify({"error": "Could not generate improvements"}), 500

#     # Clear the session data
#     redis_client.delete(session_id)

#     return jsonify({"improvements": improvements}), 200

# UPDATED WORKING CODE BELOW

from flask import Blueprint, request, jsonify  # type: ignore
from app.supabase_client import supabase_client
from .utils import extract_text_from_pdf, problems_DS, problems_SDE
import google.generativeai as genai  # type: ignore
import os
from dotenv import load_dotenv  # type: ignore
from app.redis_client import redis_client
import json
import pandas as pd
import io
from datetime import datetime
from flask_socketio import emit
from flask import current_app

interview_bp = Blueprint('interview', __name__)

@interview_bp.route('/initialize', methods=['POST'])
@interview_bp.route('/initialize', methods=['POST'])
def initialize_interview():
    data = request.form
    domain = data.get('domain').strip()
    round_name = data.get('type').strip()  # Renamed for clarity, but can use interview_type
    
    resume = request.files.get('resume')

    if not domain or not round_name or not resume:
        return jsonify({"error": "Missing required fields"}), 400

    if not resume.filename.endswith('.pdf'):
        return jsonify({"error": "Invalid file format, only PDFs are allowed"}), 400

    resume_text = extract_text_from_pdf(resume)

    # --- ADD THE MAPPING DICTIONARIES HERE ---
    round_map = {
        "SDE": {
            "TECHNICAL_1": {"round_id": 1, "rule_type": "CODING_PROMPT"},
            "TECHNICAL_2": {"round_id": 2, "rule_type": "CONCEPT_PROMPT"},
            "HR":          {"round_id": 3, "rule_type": "HR_PROMPT"},
        },
        "FSD": {
            "TECHNICAL":   {"round_id": 4, "rule_type": "CODING_PROMPT"},
            "HR":          {"round_id": 5, "rule_type": "HR_PROMPT"},
        },
        "DS": {
            "TECHNICAL":   {"round_id": 6, "rule_type": "CODING_PROMPT"},
            "HR":          {"round_id": 7, "rule_type": "HR_PROMPT"},
        }
    }
    domain_map = {
        "SDE": 1,
        "FSD": 2,
        "DS": 3,
    }

    # --- USE THE MAPPING ---
    if domain not in domain_map or round_name not in round_map[domain]:
        return jsonify({"error": f"No round mapping for domain {domain} and round {round_name}"}), 404

    domain_id = domain_map[domain]
    round_id = round_map[domain][round_name]["round_id"]
    rule_type = round_map[domain][round_name]["rule_type"]

    # --- NOW QUERY ---    
    # This fetches by domain_id, round_id, rule_type directly
    response = supabase_client.table("interview_rules") \
        .select("rule_content") \
        .eq("domain_id", domain_id) \
        .eq("round_id", round_id) \
        .eq("rule_type", rule_type) \
        .execute()
    if not response.data:
        return jsonify({"error": "No rules found for the selected domain and type"}), 404

    interview_rules = response.data[0]

    session_id = f"{domain}_{round_name}_{resume.filename.split('.')[0]}"

    # Problems retrieval
    if domain == "SDE" and round_name == "TECHNICAL_1":
        problems = problems_SDE()
    if domain == "DS" and round_name == "TECHNICAL":
        problems = problems_DS()

    session_data = {
        "domain": domain,
        "type": round_name,
        "resume": resume_text,
        "rules": interview_rules,
        "chat_history": [
            {"role": "system", "content": "Hi I am Alice. I am your interviewer today. Could you please introduce yourself?"}
        ],
        "start_time": datetime.now().isoformat()
    }
    if 'problems' in locals() and problems:
        session_data["problems"] = problems

    session_data_str = json.dumps(session_data)
    redis_client.hset(session_id, "session_data", session_data_str)

    # Emit the initial interviewer message via WebSocket
    socketio = current_app.extensions['socketio']
    socketio.emit('interviewer_message', {'session_id': session_id, 'message': session_data["chat_history"][0]["content"]}, namespace='/')
    return jsonify({"session_id": session_id, "interviewer_response": session_data["chat_history"]}), 200


@interview_bp.route('/next_question', methods=['POST'])
def next_question():
    data = request.form
    session_id = data.get('session_id')
    user_answer = data.get('user_answer')

    if not session_id or not user_answer:
        return jsonify({"error": "Missing session ID or user answer"}), 400

    redis_key_type = redis_client.type(session_id)
    if redis_key_type != 'hash':
        return jsonify({"error": "Invalid Redis key type. Expected hash."}), 400

    session_data_str = redis_client.hget(session_id, 'session_data')
    if session_data_str is None:
        return jsonify({"error": "Invalid session ID or missing session data"}), 404

    if isinstance(session_data_str, bytes):
        session_data_str = session_data_str.decode('utf-8')

    try:
        session_data = json.loads(session_data_str)
    except json.JSONDecodeError:
        return jsonify({"error": "Error decoding session data"}), 500

    session_data["chat_history"].append({"role": "user", "content": user_answer})
    start_time = session_data.get('start_time')
    elapsed_time = (datetime.now() - datetime.fromisoformat(start_time)).total_seconds() / 60

    interview_info = session_data["rules"]
    chat_history = session_data["chat_history"]
    resume_text = session_data["resume"]
    problems = session_data.get("problems")

    # Configure Gemini
    load_dotenv()
    GEMINI_KEY = os.getenv('GEMINI_KEY')
    if not GEMINI_KEY:
        return jsonify({"error": "GEMINI_KEY not found in environment"}), 500

    genai.configure(api_key=GEMINI_KEY)
    gemini_model = genai.GenerativeModel("gemini-2.5-flash")

    # Simplified prompt for faster generation
    prompt = f'''
    You are an expert interviewer. Based on the user's last answer, ask ONE precise follow-up question.

    Interview Rules: {interview_info}
    Recent Chat: {chat_history[-4:]}  
    User's Answer: {user_answer}
    Resume: {resume_text[:500]}  
    Time: {elapsed_time:.1f} min

    Instructions:
    - ONE short question only
    - Formal tone
    - If time > 30 min, respond "conclude"
    '''
    if problems:
        prompt += f"\nProblems: {problems[:200]}"

    try:
        # Use Gemini's STREAMING API for real-time generation
        socketio = current_app.extensions['socketio']
        full_question = ""
        
        # Stream the response as it's being generated
        response = gemini_model.generate_content(prompt, stream=True)
        
        import time
        chunk_count = 0
        for chunk in response:
            if chunk.text:
                chunk_text = chunk.text
                full_question += chunk_text
                chunk_count += 1
                print(f"[Chunk {chunk_count}] Streaming: '{chunk_text}'")  # Debug log
                
                # Emit each chunk as it arrives from Gemini
                socketio.emit('interviewer_chunk', {
                    'session_id': session_id, 
                    'chunk': chunk_text
                }, namespace='/')
                
                # Small delay to make streaming visible
                time.sleep(0.05)
        
        question = full_question.strip()
        print(f"[COMPLETE] Total chunks: {chunk_count}, Full question: {question}")  # Debug log
        
        # Fallback: If Gemini sent everything in 1 chunk, manually split for better UX
        if chunk_count <= 2 and len(question) > 20:
            print("[FALLBACK] Using manual word-by-word streaming for better UX")
            # Clear the buffer on frontend first
            socketio.emit('clear_buffer', {'session_id': session_id}, namespace='/')
            time.sleep(0.1)
            
            # Stream word by word
            words = question.split()
            for i, word in enumerate(words):
                word_chunk = word if i == 0 else ' ' + word
                socketio.emit('interviewer_chunk', {
                    'session_id': session_id, 
                    'chunk': word_chunk
                }, namespace='/')
                time.sleep(0.08)  # Delay between words
        
    except Exception as e:
        print(f"Error while generating follow-up: {e}")
        return jsonify({"error": "No follow-up available"}), 500

    if "conclude" in question.lower():
        conclusion_message = (
            "Thank you so much for taking the time to talk with us today. "
            "We really enjoyed learning more about your background and the skills you bring to the role. "
            "We'll review everything and be in touch soon about the next steps. "
            "If you have any questions in the meantime, feel free to reach out. Have a great day!"
        )
        return jsonify({"message": conclusion_message, "status_code": 408, "session_id": session_id}), 408

    session_data["chat_history"].append({"role": "interviewer", "content": question})
    session_data_str = json.dumps(session_data)
    redis_client.hset(session_id, 'session_data', session_data_str)

    return jsonify({"question": question}), 200


@interview_bp.route('/improvements', methods=['POST'])
def generate_improvements():
    data = request.form
    session_id = data.get('session_id')

    if not session_id:
        return jsonify({"error": "Missing session ID"}), 400

    session_data_str = redis_client.hget(session_id, 'session_data')
    if session_data_str is None:
        return jsonify({"error": "Invalid session ID or missing session data"}), 404

    if isinstance(session_data_str, bytes):
        session_data_str = session_data_str.decode('utf-8')

    try:
        session_data = json.loads(session_data_str)
    except json.JSONDecodeError:
        return jsonify({"error": "Error decoding session data"}), 500

    chat_history = session_data["chat_history"]
    load_dotenv()
    GEMINI_KEY = os.getenv('GEMINI_KEY')
    if not GEMINI_KEY:
        return jsonify({"error": "GEMINI_KEY not found in environment"}), 500

    genai.configure(api_key=GEMINI_KEY)
    gemini_model = genai.GenerativeModel("gemini-1.5-flash")

    prompt = f'''
    You are an expert interviewer. Based on this chat history, provide detailed and constructive improvement suggestions for the user in bullet points:
    {chat_history}
    '''
    try:
        response = gemini_model.generate_content(prompt)
        improvements = response.text
    except Exception as e:
        print(f"Error occurred while generating improvements: {e}")
        return jsonify({"error": "Could not generate improvements"}), 500

    redis_client.delete(session_id)

    return jsonify({"improvements": improvements}), 200


@interview_bp.route('/text-to-speech', methods=['POST'])
def text_to_speech_endpoint():
    """
    Convert text to speech using Google Cloud TTS
    Returns base64 encoded MP3 audio
    """
    try:
        from .tts_utils import text_to_speech
        
        data = request.get_json()
        text = data.get('text')
        
        if not text:
            return jsonify({"error": "Missing text parameter"}), 400
        
        # Generate speech
        audio_base64 = text_to_speech(text)
        
        return jsonify({
            "audio": audio_base64,
            "format": "mp3"
        }), 200
        
    except Exception as e:
        print(f"Error in TTS endpoint: {e}")
        return jsonify({"error": str(e)}), 500
