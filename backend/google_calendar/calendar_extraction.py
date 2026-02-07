import json
from datetime import datetime
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

def lambda_handler(event, context):
    """
    Lambda handler for listing/extracting calendar events
    
    Expects:
    - Authorization: Bearer <access_token>
    - Body: {
        "timeMin": "2024-01-16T00:00:00Z",
        "timeMax": "2024-01-16T23:59:59Z",
        "maxResults": 10
      }
    
    Returns:
    - List of events with complete metadata
    """
    
    print("📅 Calendar Extraction Lambda invoked")
    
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
        time_min = body.get('timeMin', '')
        time_max = body.get('timeMax', '')
        max_results = body.get('maxResults', 10)
        
        # If no time range provided, default to today
        if not time_min:
            now = datetime.utcnow()
            start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
            time_min = start_of_day.isoformat() + 'Z'
            print(f"📅 Default timeMin: {time_min}")
        
        if not time_max:
            now = datetime.utcnow()
            end_of_day = now.replace(hour=23, minute=59, second=59, microsecond=999999)
            time_max = end_of_day.isoformat() + 'Z'
            print(f"📅 Default timeMax: {time_max}")
        
        print(f"🔍 Fetching events from {time_min} to {time_max}")
        print(f"📊 Max results: {max_results}")
        
        # Create credentials from access token
        credentials = Credentials(token=access_token)
        
        # Build Calendar service
        service = build('calendar', 'v3', credentials=credentials)
        
        # List events in time range
        events_result = service.events().list(
            calendarId='primary',
            timeMin=time_min,
            timeMax=time_max,
            maxResults=max_results,
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        
        print(f"📊 Found {len(events)} events")
        
        # Format events for response
        formatted_events = []
        for event_item in events:
            start = event_item.get('start', {}).get('dateTime', event_item.get('start', {}).get('date'))
            end = event_item.get('end', {}).get('dateTime', event_item.get('end', {}).get('date'))
            
            # Extract attendees
            attendees_list = []
            for attendee in event_item.get('attendees', []):
                attendees_list.append({
                    'email': attendee.get('email'),
                    'responseStatus': attendee.get('responseStatus', 'needsAction')
                })
            
            formatted_event = {
                'id': event_item.get('id'),
                'summary': event_item.get('summary', '(No title)'),
                'start': {'dateTime': start},
                'end': {'dateTime': end},
                'description': event_item.get('description', ''),
                'attendees': attendees_list,
                'location': event_item.get('location', ''),
                'hangoutLink': event_item.get('hangoutLink', ''),
                'htmlLink': event_item.get('htmlLink')
            }
            
            formatted_events.append(formatted_event)
        
        print(f"✅ Returning {len(formatted_events)} events")
        
        return {
            'statusCode': 200,
            'headers': cors_headers,
            'body': json.dumps({
                'success': True,
                'events': formatted_events,
                'count': len(formatted_events)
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
