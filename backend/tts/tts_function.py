import json
import base64
import boto3
import os
from openai import OpenAI

# Initialize AWS clients
secrets_client = boto3.client('secretsmanager')

# Global OpenAI client (initialized on cold start)
openai_client = None

def get_openai_client():
    """Get or create OpenAI client with API key from Secrets Manager."""
    global openai_client
    
    if openai_client is not None:
        return openai_client
    
    try:
        print("🔐 Fetching OpenAI API key from Secrets Manager...")
        secret_response = secrets_client.get_secret_value(
            SecretId=os.environ.get('SECRET_NAME', 'iris-openai-key')
        )
        secret_data = json.loads(secret_response['SecretString'])
        api_key = secret_data['openai_api_key']
        print("✅ API key retrieved successfully")
        
        openai_client = OpenAI(api_key=api_key)
        return openai_client
        
    except Exception as e:
        print(f"❌ Failed to get API key: {str(e)}")
        raise


def text_to_speech(text, voice='nova', model='tts-1'):
    """
    Convert text to speech using OpenAI TTS API
    
    Args:
        text: Text to convert to speech
        voice: Voice to use (alloy, echo, fable, onyx, nova, shimmer)
        model: Model to use (tts-1 for faster, tts-1-hd for higher quality)
        
    Returns:
        Dict with audio_base64, audio_size_bytes, and format
    """
    
    print(f"🔊 Converting text to speech: '{text[:50]}...'")
    print(f"🎤 Voice: {voice}, Model: {model}")
    
    client = get_openai_client()
    
    try:
        # Call OpenAI TTS API
        response = client.audio.speech.create(
            model=model,
            voice=voice,
            input=text,
            response_format='mp3'
        )
        
        # Read the audio bytes
        audio_bytes = response.content
        audio_size = len(audio_bytes)
        
        print(f"✅ Generated audio: {audio_size} bytes ({audio_size/1024:.2f} KB)")
        
        # Encode to base64
        audio_base64 = base64.b64encode(audio_bytes).decode('utf-8')
        
        return {
            'success': True,
            'audio_base64': audio_base64,
            'audio_size_bytes': audio_size,
            'format': 'mp3'
        }
        
    except Exception as e:
        print(f"❌ Error generating speech: {str(e)}")
        raise


def lambda_handler(event, context):
    """
    Lambda handler for Text-to-Speech conversion
    
    Expects:
    {
      "text": "I found 5 emails for you.",
      "voice": "nova",  # optional, defaults to nova
      "model": "tts-1"  # optional, defaults to tts-1
    }
    
    Returns:
    {
      "success": true,
      "audio_base64": "base64_encoded_audio...",
      "audio_size_bytes": 12345,
      "format": "mp3"
    }
    """
    
    print("🔊 TTS Lambda invoked")
    
    # CORS headers
    headers = {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type,Authorization',
        'Access-Control-Allow-Methods': 'POST,OPTIONS'
    }
    
    # Handle OPTIONS for CORS
    if event.get('httpMethod') == 'OPTIONS':
        return {
            'statusCode': 200,
            'headers': headers,
            'body': json.dumps({'message': 'CORS preflight'})
        }
    
    try:
        # Parse request
        body = json.loads(event.get('body', '{}'))
        
        text = body.get('text', '').strip()
        voice = body.get('voice', 'nova')
        model = body.get('model', 'tts-1')
        
        if not text:
            return {
                'statusCode': 400,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'text is required'
                })
            }
        
        # Validate voice
        valid_voices = ['alloy', 'echo', 'fable', 'onyx', 'nova', 'shimmer']
        if voice not in valid_voices:
            return {
                'statusCode': 400,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': f'Invalid voice. Must be one of: {", ".join(valid_voices)}'
                })
            }
        
        # Validate model
        valid_models = ['tts-1', 'tts-1-hd']
        if model not in valid_models:
            return {
                'statusCode': 400,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': f'Invalid model. Must be one of: {", ".join(valid_models)}'
                })
            }
        
        print(f"📝 Text: {text[:100]}...")
        
        # Convert text to speech
        result = text_to_speech(text, voice, model)
        
        return {
            'statusCode': 200,
            'headers': headers,
            'body': json.dumps(result)
        }
        
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        
        return {
            'statusCode': 500,
            'headers': headers,
            'body': json.dumps({
                'success': False,
                'error': str(e)
            })
        }
