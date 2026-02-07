import json
import base64
from email.mime.text import MIMEText
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

def lambda_handler(event, context):
    """
    Lambda function to send emails via Gmail API.
    
    Expected input (POST /gmail/send):
    {
        "to": "recipient@example.com",
        "subject": "Email subject",
        "body": "Email body text",
        "accessToken": "user's OAuth token"
    }
    
    Returns:
    {
        "success": true,
        "messageId": "17abc...",
        "message": "Email sent successfully"
    }
    """
    
    print("📧 Gmail Send Lambda invoked")
    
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
        
        # Extract parameters
        recipient = body.get('to', '').strip()
        subject = body.get('subject', '').strip()
        message_body = body.get('body', '').strip()
        
        # Get access token from Authorization header
        auth_header = event.get('headers', {}).get('Authorization') or event.get('headers', {}).get('authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            print("❌ Missing or invalid Authorization header")
            return {
                'statusCode': 401,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Missing or invalid Authorization header. Expected: Bearer <token>'
                })
            }
        
        access_token = auth_header.replace('Bearer ', '')
        
        # Validate required fields
        if not recipient:
            return {
                'statusCode': 400,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Recipient email address is required'
                })
            }
        
        if not message_body:
            return {
                'statusCode': 400,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Email body is required'
                })
            }
        
        # Default subject if not provided
        if not subject:
            subject = '(No Subject)'
        
        print(f"📤 Sending email to: {recipient}")
        print(f"📋 Subject: {subject}")
        print(f"📝 Body length: {len(message_body)} characters")
        
        # Create credentials from access token
        credentials = Credentials(token=access_token)
        
        # Build Gmail service
        service = build('gmail', 'v1', credentials=credentials)
        
        # Create email message
        message = MIMEText(message_body)
        message['to'] = recipient
        message['subject'] = subject
        
        # Encode message
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
        
        # Send email
        try:
            sent_message = service.users().messages().send(
                userId='me',
                body={'raw': raw_message}
            ).execute()
            
            message_id = sent_message.get('id')
            print(f"✅ Email sent successfully! Message ID: {message_id}")
            
            return {
                'statusCode': 200,
                'headers': headers,
                'body': json.dumps({
                    'success': True,
                    'messageId': message_id,
                    'message': f'Email sent to {recipient}'
                })
            }
            
        except HttpError as error:
            print(f"❌ Gmail API error: {error}")
            
            # Handle specific errors
            if error.resp.status == 401:
                return {
                    'statusCode': 401,
                    'headers': headers,
                    'body': json.dumps({
                        'success': False,
                        'error': 'Invalid or expired access token'
                    })
                }
            elif error.resp.status == 403:
                return {
                    'statusCode': 403,
                    'headers': headers,
                    'body': json.dumps({
                        'success': False,
                        'error': 'Insufficient permissions. Gmail send scope required.'
                    })
                }
            else:
                return {
                    'statusCode': 500,
                    'headers': headers,
                    'body': json.dumps({
                        'success': False,
                        'error': f'Gmail API error: {str(error)}'
                    })
                }
    
    except json.JSONDecodeError:
        print("❌ Invalid JSON in request body")
        return {
            'statusCode': 400,
            'headers': headers,
            'body': json.dumps({
                'success': False,
                'error': 'Invalid JSON in request body'
            })
        }
    except Exception as e:
        print(f"❌ Unexpected error: {str(e)}")
        import traceback
        traceback.print_exc()
        
        return {
            'statusCode': 500,
            'headers': headers,
            'body': json.dumps({
                'success': False,
                'error': f'Internal server error: {str(e)}'
            })
        }
