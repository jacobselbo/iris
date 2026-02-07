import json
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

def extract_document_text(service, document_id):
    """
    Extract plain text content from a Google Doc
    
    Args:
        service: Google Docs API service
        document_id: Document ID
        
    Returns:
        Plain text content as string
    """
    try:
        document = service.documents().get(documentId=document_id).execute()
        
        content = document.get('body', {}).get('content', [])
        text_parts = []
        
        for element in content:
            if 'paragraph' in element:
                paragraph = element['paragraph']
                for text_element in paragraph.get('elements', []):
                    if 'textRun' in text_element:
                        text_parts.append(text_element['textRun'].get('content', ''))
            elif 'table' in element:
                # Extract text from tables
                table = element['table']
                for row in table.get('tableRows', []):
                    for cell in row.get('tableCells', []):
                        for cell_content in cell.get('content', []):
                            if 'paragraph' in cell_content:
                                paragraph = cell_content['paragraph']
                                for text_element in paragraph.get('elements', []):
                                    if 'textRun' in text_element:
                                        text_parts.append(text_element['textRun'].get('content', ''))
        
        return ''.join(text_parts)
    
    except Exception as e:
        print(f"⚠️ Failed to extract text from document {document_id}: {e}")
        return ""


def lambda_handler(event, context):
    """
    Lambda handler for listing/extracting Google Docs
    
    Expects:
    - Authorization: Bearer <access_token>
    - Body: {"maxResults": 10, "orderBy": "modifiedTime desc"}
    
    Returns:
    - List of documents with full text content
    """
    
    print("📄 Docs Extraction Lambda invoked")
    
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
        
        # Extract parameters with defaults
        max_results = body.get('maxResults', 10)
        order_by = body.get('orderBy', 'modifiedTime desc')
        
        print(f"📊 Max results: {max_results}")
        print(f"🔀 Order by: {order_by}")
        
        # Create credentials from access token
        credentials = Credentials(token=access_token)
        
        # Build Drive and Docs API services
        drive_service = build('drive', 'v3', credentials=credentials)
        docs_service = build('docs', 'v1', credentials=credentials)
        
        # List documents from Drive (mimeType filter for Google Docs)
        results = drive_service.files().list(
            q="mimeType='application/vnd.google-apps.document' and trashed=false",
            pageSize=max_results,
            orderBy=order_by,
            fields="files(id, name, createdTime, modifiedTime, webViewLink, owners)"
        ).execute()
        
        files = results.get('files', [])
        
        print(f"📊 Found {len(files)} documents")
        
        # Format documents with extracted content
        docs_list = []
        for file in files:
            owners = file.get('owners', [])
            owner_email = owners[0].get('emailAddress', '') if owners else ''
            
            # Extract document content
            content = extract_document_text(docs_service, file.get('id'))
            
            doc_data = {
                'id': file.get('id'),
                'name': file.get('name', '(Untitled)'),
                'webViewLink': file.get('webViewLink', ''),
                'modifiedTime': file.get('modifiedTime', ''),
                'createdTime': file.get('createdTime', ''),
                'content': content,
                'owner': owner_email
            }
            
            docs_list.append(doc_data)
        
        print(f"✅ Returning {len(docs_list)} documents with content")
        
        return {
            'statusCode': 200,
            'headers': cors_headers,
            'body': json.dumps({
                'success': True,
                'documents': docs_list,
                'count': len(docs_list)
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
