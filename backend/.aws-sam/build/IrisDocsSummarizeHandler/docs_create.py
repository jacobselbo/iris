import json
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

def lambda_handler(event, context):
    """
    Lambda handler for creating Google Docs
    
    Expects:
    - Authorization: Bearer <access_token>
    - Body: {"title": "Doc Title", "content": "Optional content"}
    
    Returns:
    - Document metadata with ID and web link
    """
    
    print("📄 Docs Create Lambda invoked")
    
    # CORS headers
    cors_headers = {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type,Authorization',
        'Access-Control-Allow-Methods': 'POST,OPTIONS'
    }
    
    # Handle OPTIONS request for CORS
    if event.get('httpMethod') == 'OPTIONS':
        return {
            'statusCode': 200,
            'headers': cors_headers,
            'body': json.dumps({'message': 'CORS preflight'})
        }
    
    try:
        # Extract access token from Authorization header
        auth_header = event.get('headers', {}).get('Authorization') or event.get('headers', {}).get('authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            print("❌ Missing or invalid Authorization header")
            return {
                'statusCode': 401,
                'headers': cors_headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Missing or invalid Authorization header'
                })
            }
        
        access_token = auth_header.replace('Bearer ', '').strip()
        
        # Parse request body
        body = json.loads(event.get('body', '{}'))
        
        # Extract parameters
        title = body.get('title', '').strip()
        content = body.get('content', '').strip()
        
        # Validate required fields
        if not title:
            return {
                'statusCode': 400,
                'headers': cors_headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Document title is required'
                })
            }
        
        print(f"📝 Creating document: {title}")
        if content:
            print(f"📄 Content length: {len(content)} characters")
        
        # Create credentials from access token
        credentials = Credentials(token=access_token)
        
        # Build Docs service
        docs_service = build('docs', 'v1', credentials=credentials)
        
        # Create empty document
        document = docs_service.documents().create(body={'title': title}).execute()
        
        document_id = document.get('documentId')
        
        print(f"✅ Document created! ID: {document_id}")
        
        # Add initial content if provided
        if content:
            try:
                requests = [
                    {
                        'insertText': {
                            'location': {
                                'index': 1,
                            },
                            'text': content
                        }
                    }
                ]
                
                docs_service.documents().batchUpdate(
                    documentId=document_id,
                    body={'requests': requests}
                ).execute()
                
                print(f"✅ Content added to document")
            except HttpError as content_error:
                print(f"⚠️ Failed to add content: {content_error}")
                # Continue even if content fails - document was created
        
        # Get full document details including webViewLink
        # We need to use Drive API to get the webViewLink
        drive_service = build('drive', 'v3', credentials=credentials)
        file_metadata = drive_service.files().get(
            fileId=document_id,
            fields='id,name,webViewLink,createdTime'
        ).execute()
        
        return {
            'statusCode': 200,
            'headers': cors_headers,
            'body': json.dumps({
                'success': True,
                'documentId': file_metadata.get('id'),  # Backward compatibility
                'documentUrl': file_metadata.get('webViewLink'),  # Backward compatibility
                'message': f'Document "{title}" created successfully',  # Backward compatibility
                'doc': {
                    'id': file_metadata.get('id'),
                    'name': file_metadata.get('name'),
                    'webViewLink': file_metadata.get('webViewLink'),
                    'createdTime': file_metadata.get('createdTime')
                },
                'document': {  # Backward compatibility
                    'id': file_metadata.get('id'),
                    'title': file_metadata.get('name'),
                    'url': file_metadata.get('webViewLink')
                }
            })
        }
        
    except HttpError as error:
        print(f"❌ API error: {error}")
        
        # Handle specific errors
        if '401' in str(error) or 'invalid_grant' in str(error):
            return {
                'statusCode': 401,
                'headers': cors_headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Invalid or expired access token'
                })
            }
        else:
            return {
                'statusCode': 500,
                'headers': cors_headers,
                'body': json.dumps({
                    'success': False,
                    'error': f'API error: {str(error)}'
                })
            }
    
    except json.JSONDecodeError:
        print("❌ Invalid JSON in request body")
        return {
            'statusCode': 400,
            'headers': cors_headers,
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
            'headers': cors_headers,
            'body': json.dumps({
                'success': False,
                'error': f'Internal server error: {str(e)}'
            })
        }
