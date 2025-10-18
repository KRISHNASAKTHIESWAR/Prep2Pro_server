"""
Text-to-Speech utilities using gTTS (Google Text-to-Speech - Free)
"""
from gtts import gTTS
import base64
import io

def text_to_speech(text: str) -> str:
    """
    Convert text to speech using gTTS (free Google TTS)
    
    Args:
        text: The text to convert to speech
        
    Returns:
        Base64 encoded audio data (MP3 format)
    """
    try:
        print(f"🎙️ TTS: Converting text to speech: {text[:50]}...")
        
        # Create TTS object
        tts = gTTS(text=text, lang='en', slow=False)
        
        # Save to BytesIO instead of file
        audio_bytes = io.BytesIO()
        tts.write_to_fp(audio_bytes)
        audio_bytes.seek(0)
        
        # Encode as base64
        audio_base64 = base64.b64encode(audio_bytes.read()).decode('utf-8')
        
        print(f"✅ TTS: Generated {len(audio_base64)} bytes of audio data")
        
        return audio_base64
        
    except Exception as e:
        print(f"❌ Error in text_to_speech: {e}")
        raise e
