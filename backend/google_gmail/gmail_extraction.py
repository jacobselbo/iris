import json
import os
import base64
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

def extract_email_body(payload):
    """
    Extract the full text body from a Gmail message payload.
    Handles plain text, HTML, and multipart emails.
    
    Args:
        payload: Gmail message payload object
        
    Returns:
        dict with 'text' and 'html' keys containing email body
    """
    
    body = {
        'text': '',
        'html': ''
    }
    
    # Check if body is directly in payload
    if 'body' in payload and 'data' in payload['body']:
        body['text'] = base64.urlsafe_b64decode(payload['body']['data']).decode('utf-8', errors='ignore')
        return body
    
    # Check parts for multipart emails
    if 'parts' not in payload:
        return body
    
    def parse_parts(parts):
        """Recursively parse email parts"""
        text_content = ''
        html_content = ''
        
        for part in parts:
            mime_type = part.get('mimeType', '')
            
            # Handle nested parts (multipart/alternative, etc.)
            if 'parts' in part:
                nested_text, nested_html = parse_parts(part['parts'])
                text_content += nested_text
                html_content += nested_html
                continue
            
            # Extract body data
            if 'body' not in part or 'data' not in part['body']:
                continue
            
            try:
                decoded = base64.urlsafe_b64decode(part['body']['data']).decode('utf-8', errors='ignore')
                
                if mime_type == 'text/plain':
                    text_content += decoded
                elif mime_type == 'text/html':
                    html_content += decoded
            except Exception as e:
                print(f"Error decoding part: {str(e)}")
                continue
        
        return text_content, html_content
    
    body['text'], body['html'] = parse_parts(payload['parts'])
    return body

def lambda_handler(event, context):
    """
    AWS Lambda handler for Gmail operations
    
    Expects:
    - Authorization header: Bearer <access_token>
    - Body: {"query": "from:someone", "maxResults": 3}
    
    Returns:
    - List of email summaries
    """
    
    # CORS headers for Chrome Extension
    cors_headers = {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type,Authorization',
        'Access-Control-Allow-Methods': 'POST,OPTIONS'
    }
    
    # Handle OPTIONS preflight request
    if event.get('httpMethod') == 'OPTIONS':
        return {
            'statusCode': 200,
            'headers': cors_headers,
            'body': ''
        }
    
    try:
        # Extract access token from Authorization header
        auth_header = event.get('headers', {}).get('Authorization', '') or \
                     event.get('headers', {}).get('authorization', '')
        
        if not auth_header or not auth_header.startswith('Bearer '):
            return {
                'statusCode': 401,
                'headers': cors_headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Missing or invalid Authorization header. Expected: Bearer <token>'
                })
            }
        
        access_token = auth_header.replace('Bearer ', '').strip()
        
        # Parse request body
        body = json.loads(event.get('body', '{}'))
        query = body.get('query', '')
        max_results = int(body.get('maxResults', 3))
        
        # Create credentials from access token
        credentials = Credentials(token=access_token)
        
        # Build Gmail API service
        service = build('gmail', 'v1', credentials=credentials)

        filter_query = '-in:sent -in:spam -in:trash -in:draft'

        if query:
            full_query = f'{query} {filter_query}'
        else:
            full_query = f"in:inbox {filter_query}" 

        print(f"📧 Gmail search query: '{full_query}', maxResults: {max_results}")
    
        # Search for messages
        results = service.users().messages().list(
            userId='me',
            q=full_query, # use the filtered query
            maxResults=max_results
        ).execute()
        
        messages = results.get('messages', [])
        
        if not messages:
            return {
                'statusCode': 200,
                'headers': cors_headers,
                'body': json.dumps({
                    'success': True,
                    'emails': [],
                    'count': 0,
                    'message': 'No emails found matching query'
                })
            }
        
        # Fetch full message details
        summaries = []
        for msg in messages:
            try:
                message = service.users().messages().get(
                    userId='me',
                    id=msg['id'],
                    format='full'
                ).execute()
                
                # Extract headers
                headers_list = message.get('payload', {}).get('headers', [])
                subject = next((h['value'] for h in headers_list if h['name'].lower() == 'subject'), 'No Subject')
                sender = next((h['value'] for h in headers_list if h['name'].lower() == 'from'), 'Unknown')
                date = next((h['value'] for h in headers_list if h['name'].lower() == 'date'), 'Unknown')
                
                # Extract full body content
                try:
                    payload = message.get('payload', {})
                    email_body = extract_email_body(payload)
                    body_content = email_body['text'] if email_body['text'] else email_body['html']
                except Exception as e:
                    print(f"Error extracting body for message {msg['id']}: {str(e)}")
                    body_content = message.get('snippet', '')  # Fallback to snippet
                    email_body = {'text': '', 'html': ''}
                
                # Truncate very long bodies (optional, for performance)
                MAX_BODY_LENGTH = 5000  # characters
                if len(body_content) > MAX_BODY_LENGTH:
                    body_content = body_content[:MAX_BODY_LENGTH] + "...\n[truncated]"
                
                summaries.append({
                    'id': msg['id'],
                    'subject': subject,
                    'from': sender,
                    'date': date,
                    'snippet': message.get('snippet', ''),  # Keep snippet for quick preview
                    'body': body_content,  # Full body content
                    'has_html': bool(email_body['html']),  # Flag if HTML version exists
                    'body_preview': body_content[:200] + '...' if len(body_content) > 200 else body_content  # Short preview
                })
            except HttpError as e:
                print(f"Error fetching message {msg['id']}: {str(e)}")
                continue
        
        return {
            'statusCode': 200,
            'headers': cors_headers,
            'body': json.dumps({
                'success': True,
                'emails': summaries,
                'count': len(summaries)
            })
        }
        
    except HttpError as e:
        error_message = str(e)
        if 'invalid_grant' in error_message or '401' in error_message:
            return {
                'statusCode': 401,
                'headers': cors_headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Invalid or expired access token'
                })
            }
        
        print(f"Gmail API Error: {error_message}")
        return {
            'statusCode': 500,
            'headers': cors_headers,
            'body': json.dumps({
                'success': False,
                'error': f'Gmail API error: {error_message}'
            })
        }
        
    except Exception as e:
        print(f"Unexpected error: {str(e)}")
        return {
            'statusCode': 500,
            'headers': cors_headers,
            'body': json.dumps({
                'success': False,
                'error': f'Internal server error: {str(e)}'
            })
        }
