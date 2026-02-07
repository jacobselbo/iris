import json
import base64
import boto3
import requests
import os

# Initialize AWS clients
secrets_client = boto3.client('secretsmanager')

def lambda_handler(event, context):
    """
    Lambda function to transcribe audio using OpenAI Whisper API.
    
    Expected input (POST /stt/transcribe):
    {
        "audio": "base64_encoded_audio_data"
    }
    
    Returns:
    {
        "success": true,
        "text": "transcribed text here"
    }
    """
    
    print("🎤 STT Lambda invoked")
    
    # CORS headers
    headers = {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type,Authorization',
        'Access-Control-Allow-Methods': 'POST,OPTIONS'
    }
    
    # Handle OPTIONS request for CORS
    if event.get('httpMethod') == 'OPTIONS':
        return {
            'statusCode': 200,
            'headers': headers,
            'body': json.dumps({'message': 'CORS preflight'})
        }
    
    try:
        # Parse request body
        body = json.loads(event.get('body', '{}'))
        audio_base64 = body.get('audio')
        
        if not audio_base64:
            print("❌ No audio data provided")
            return {
                'statusCode': 400,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'No audio data provided'
                })
            }
        
        print(f"📦 Received audio data: {len(audio_base64)} characters (base64)")
        
        # Decode base64 audio
        try:
            audio_bytes = base64.b64decode(audio_base64)
            print(f"📦 Decoded audio: {len(audio_bytes)} bytes ({len(audio_bytes)/1024:.2f} KB)")
        except Exception as e:
            print(f"❌ Failed to decode base64 audio: {str(e)}")
            return {
                'statusCode': 400,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Invalid base64 audio data'
                })
            }
        
        # Get OpenAI API key from Secrets Manager
        try:
            print("🔐 Fetching OpenAI API key from Secrets Manager...")
            secret_response = secrets_client.get_secret_value(
                SecretId=os.environ.get('SECRET_NAME', 'iris-openai-key')
            )
            secret_data = json.loads(secret_response['SecretString'])
            openai_api_key = secret_data['openai_api_key']
            print("✅ API key retrieved successfully")
        except Exception as e:
            print(f"❌ Failed to get API key from Secrets Manager: {str(e)}")
            return {
                'statusCode': 500,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Failed to retrieve API credentials'
                })
            }
        
        # Call OpenAI Whisper API
        print("🎙️ Sending audio to OpenAI Whisper API...")
        
        files = {
            'file': ('recording.webm', audio_bytes, 'audio/webm'),
            'model': (None, 'whisper-1'),
            'language': (None, 'en'),  # Optional: force English
            'response_format': (None, 'json')
        }
        
        openai_headers = {
            'Authorization': f'Bearer {openai_api_key}'
        }
        
        try:
            whisper_response = requests.post(
                'https://api.openai.com/v1/audio/transcriptions',
                headers=openai_headers,
                files=files,
                timeout=30
            )
            
            print(f"📥 Whisper API response: {whisper_response.status_code}")
            
            if whisper_response.status_code != 200:
                print(f"❌ Whisper API error: {whisper_response.text}")
                return {
                    'statusCode': 500,
                    'headers': headers,
                    'body': json.dumps({
                        'success': False,
                        'error': f'Whisper API error: {whisper_response.status_code}'
                    })
                }
            
            result = whisper_response.json()
            transcript = result.get('text', '').strip()
            
            print(f"✅ Transcription successful: \"{transcript}\"")
            
            return {
                'statusCode': 200,
                'headers': headers,
                'body': json.dumps({
                    'success': True,
                    'text': transcript,
                    'metadata': {
                        'audio_size_kb': round(len(audio_bytes) / 1024, 2),
                        'language': result.get('language', 'unknown')
                    }
                })
            }
            
        except requests.exceptions.Timeout:
            print("❌ Whisper API request timed out")
            return {
                'statusCode': 504,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Transcription request timed out'
                })
            }
        except Exception as e:
            print(f"❌ Error calling Whisper API: {str(e)}")
            return {
                'statusCode': 500,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': f'Failed to transcribe audio: {str(e)}'
                })
            }
    
    except Exception as e:
        print(f"❌ Unexpected error: {str(e)}")
        return {
            'statusCode': 500,
            'headers': headers,
            'body': json.dumps({
                'success': False,
                'error': f'Internal server error: {str(e)}'
            })
        }
