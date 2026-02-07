import json
import boto3
import time
from datetime import datetime

# Initialize AWS clients
lambda_client = boto3.client('lambda')

def invoke_lambda(function_name, payload):
    """
    Invoke another Lambda function
    
    Args:
        function_name: Name of the Lambda function to invoke
        payload: Dict payload to send
        
    Returns:
        Response payload as dict
    """
    
    print(f"📞 Invoking Lambda: {function_name}")
    print(f"📦 Payload: {json.dumps(payload, indent=2)[:200]}...")
    
    try:
        response = lambda_client.invoke(
            FunctionName=function_name,
            InvocationType='RequestResponse',
            Payload=json.dumps(payload)
        )
        
        response_payload = json.loads(response['Payload'].read())
        print(f"✅ Lambda {function_name} responded")
        
        return response_payload
        
    except Exception as e:
        print(f"❌ Error invoking {function_name}: {str(e)}")
        raise


def execute_action(action_type, parameters, auth_token):
    """
    Execute a planned action by calling the appropriate Lambda function
    
    Args:
        action_type: Type of action (gmail_search, calendar_list, etc.)
        parameters: Action parameters
        auth_token: User's OAuth token
        
    Returns:
        Action result dict
    """
    
    print(f"🎯 Executing action: {action_type}")
    
    # Map action types to Lambda function names and handlers
    action_map = {
        'gmail_search': 'IrisGmailHandler',
        'gmail_send': 'IrisGmailSendHandler',
        'calendar_list': 'IrisCalendarHandler',
        'calendar_create': 'IrisCalendarHandler',
        'docs_list': 'IrisDocsHandler',
        'docs_create': 'IrisDocsHandler',
        'contacts_search': 'IrisContactsSearchHandler'
    }
    
    function_name = action_map.get(action_type)
    
    if not function_name:
        raise ValueError(f"Unknown action type: {action_type}")
    
    # Build payload for the action Lambda
    action_payload = {
        'httpMethod': 'POST',
        'body': json.dumps({
            'authToken': auth_token,
            'action': action_type,
            **parameters
        })
    }
    
    # Invoke the action Lambda
    response = invoke_lambda(function_name, action_payload)
    
    # Parse response
    if response.get('statusCode') == 200:
        body = json.loads(response.get('body', '{}'))
        return body
    else:
        error_body = json.loads(response.get('body', '{}'))
        raise Exception(f"Action failed: {error_body.get('error', 'Unknown error')}")


def lambda_handler(event, context):
    """
    Lambda handler for conversation orchestration
    
    End-to-end conversation handling:
    1. Receive audio or text input
    2. Convert audio to text (if needed) via STT Lambda
    3. Plan action via Planner Lambda
    4. Execute action (Gmail, Calendar, Docs, etc.)
    5. Generate conversational response via Response Generator
    6. Convert response to speech via TTS Lambda
    7. Return complete response with audio
    
    Input:
    {
      "audio_base64": "...",  // OR "text": "show my emails"
      "auth_token": "user_oauth_token",
      "user_name": "Alex",
      "return_audio": true  // optional, defaults to true
    }
    
    Output:
    {
      "success": true,
      "transcript": "show my emails",
      "action": {"tool": "gmail_search", "parameters": {...}},
      "action_result": {...},
      "conversational_text": "I found 5 emails...",
      "audio_base64": "...",
      "execution_time_ms": 3456
    }
    """
    
    print("🎭 Conversation Orchestrator Lambda invoked")
    start_time = time.time()
    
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
        
        audio_base64 = body.get('audio_base64')
        text_input = body.get('text')
        auth_token = body.get('auth_token')
        user_name = body.get('user_name', '')
        return_audio = body.get('return_audio', True)
        
        if not auth_token:
            return {
                'statusCode': 400,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'auth_token is required'
                })
            }
        
        transcript = None
        
        # Step 1: Speech-to-Text (if audio provided)
        if audio_base64:
            print("🎤 Step 1: Converting audio to text...")
            stt_payload = {
                'httpMethod': 'POST',
                'body': json.dumps({
                    'audio': audio_base64
                })
            }
            stt_response = invoke_lambda('IrisSTTFunction', stt_payload)
            
            if stt_response.get('statusCode') == 200:
                stt_body = json.loads(stt_response['body'])
                transcript = stt_body.get('text', '')
                print(f"✅ Transcript: {transcript}")
            else:
                raise Exception("STT conversion failed")
        elif text_input:
            transcript = text_input
            print(f"📝 Using text input: {transcript}")
        else:
            return {
                'statusCode': 400,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Either audio_base64 or text is required'
                })
            }
        
        # Step 2: Plan action
        print("🧠 Step 2: Planning action...")
        planner_payload = {
            'httpMethod': 'POST',
            'body': json.dumps({
                'transcript': transcript,
                'userName': user_name
            })
        }
        planner_response = invoke_lambda('IrisPlannerFunction', planner_payload)
        
        if planner_response.get('statusCode') == 200:
            planner_body = json.loads(planner_response['body'])
            action_plan = planner_body.get('plan', {})
            action_type = action_plan.get('tool')
            parameters = action_plan.get('parameters', {})
            print(f"✅ Planned action: {action_type}")
        else:
            raise Exception("Action planning failed")
        
        # Step 3: Execute action
        print("🎯 Step 3: Executing action...")
        action_result = execute_action(action_type, parameters, auth_token)
        print(f"✅ Action completed")
        
        # Step 4: Generate conversational response
        print("💬 Step 4: Generating conversational response...")
        response_payload = {
            'httpMethod': 'POST',
            'body': json.dumps({
                'action_type': action_type,
                'action_result': action_result,
                'user_query': transcript,
                'user_name': user_name
            })
        }
        response_gen = invoke_lambda('IrisResponseGeneratorHandler', response_payload)
        
        if response_gen.get('statusCode') == 200:
            response_body = json.loads(response_gen['body'])
            conversational_text = response_body.get('conversational_text', '')
            print(f"✅ Response: {conversational_text[:100]}...")
        else:
            raise Exception("Response generation failed")
        
        # Step 5: Text-to-Speech (if requested)
        audio_base64_result = None
        if return_audio and conversational_text:
            print("🔊 Step 5: Converting response to speech...")
            tts_payload = {
                'httpMethod': 'POST',
                'body': json.dumps({
                    'text': conversational_text,
                    'voice': 'nova',
                    'model': 'tts-1'
                })
            }
            tts_response = invoke_lambda('IrisTTSHandler', tts_payload)
            
            if tts_response.get('statusCode') == 200:
                tts_body = json.loads(tts_response['body'])
                audio_base64_result = tts_body.get('audio_base64')
                print(f"✅ Audio generated")
            else:
                print("⚠️ TTS failed, continuing without audio")
        
        # Calculate execution time
        execution_time = int((time.time() - start_time) * 1000)
        
        # Build final response
        result = {
            'success': True,
            'transcript': transcript,
            'action': {
                'tool': action_type,
                'parameters': parameters
            },
            'action_result': action_result,
            'conversational_text': conversational_text,
            'execution_time_ms': execution_time
        }
        
        if audio_base64_result:
            result['audio_base64'] = audio_base64_result
        
        print(f"✅ Conversation completed in {execution_time}ms")
        
        return {
            'statusCode': 200,
            'headers': headers,
            'body': json.dumps(result)
        }
        
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        
        execution_time = int((time.time() - start_time) * 1000)
        
        return {
            'statusCode': 500,
            'headers': headers,
            'body': json.dumps({
                'success': False,
                'error': str(e),
                'execution_time_ms': execution_time
            })
        }
