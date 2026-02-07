import json
from datetime import datetime, timedelta
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

def lambda_handler(event, context):
    """
    Lambda handler for creating calendar events
    
    Expects:
    - Authorization: Bearer <access_token>
    - Body: {
        "summary": "Event Title",
        "start": "2024-01-16T14:00:00Z",
        "end": "2024-01-16T15:00:00Z",
        "description": "...",
        "attendees": ["email1", "email2"],
        "location": "..."
      }
    
    Returns:
    - Created event metadata with ID and link
    """
    
    print("📅 Calendar Create Lambda invoked")
    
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
        summary = body.get('summary', '').strip()
        description = body.get('description', '').strip()
        start_time = body.get('start', '').strip()
        end_time = body.get('end', '').strip()
        attendees = body.get('attendees', [])
        location = body.get('location', '').strip()
        
        # Validate required fields
        if not summary:
            return {
                'statusCode': 400,
                'headers': cors_headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Event summary (title) is required'
                })
            }
        
        if not start_time:
            return {
                'statusCode': 400,
                'headers': cors_headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Event start time is required'
                })
            }
        
        # Default end time to 1 hour after start if not provided
        if not end_time:
            try:
                start_dt = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                end_dt = start_dt + timedelta(hours=1)
                end_time = end_dt.isoformat()
                print(f"⏱️ Auto-calculated end time: {end_time}")
            except Exception as e:
                print(f"⚠️ Failed to auto-calculate end time: {e}")
                return {
                    'statusCode': 400,
                    'headers': cors_headers,
                    'body': json.dumps({
                        'success': False,
                        'error': 'Invalid start time format or missing end time'
                    })
                }
        
        print(f"📝 Creating event: {summary}")
        print(f"⏰ Time: {start_time} to {end_time}")
        print(f"👥 Attendees: {attendees}")
        
        # Create credentials from access token
        credentials = Credentials(token=access_token)
        
        # Build Calendar service
        service = build('calendar', 'v3', credentials=credentials)
        
        # Build event object
        event_body = {
            'summary': summary,
            'start': {
                'dateTime': start_time,
                'timeZone': 'UTC',
            },
            'end': {
                'dateTime': end_time,
                'timeZone': 'UTC',
            },
            'reminders': {
                'useDefault': False,
                'overrides': [
                    {'method': 'popup', 'minutes': 15},
                ],
            },
        }
        
        # Add description if provided
        if description:
            event_body['description'] = description
        
        # Add location if provided
        if location:
            event_body['location'] = location
        
        # Add attendees if provided
        if attendees and len(attendees) > 0:
            event_body['attendees'] = [{'email': email} for email in attendees]
        
        # Create event
        created_event = service.events().insert(
            calendarId='primary',
            body=event_body,
            sendUpdates='all' if attendees else 'none'
        ).execute()
        
        print(f"✅ Event created! ID: {created_event.get('id')}")
        
        return {
            'statusCode': 200,
            'headers': cors_headers,
            'body': json.dumps({
                'success': True,
                'eventId': created_event.get('id'),  # Backward compatibility
                'eventLink': created_event.get('htmlLink'),  # Backward compatibility
                'message': f'Event "{summary}" created successfully',  # Backward compatibility
                'event': {
                    'id': created_event.get('id'),
                    'summary': created_event.get('summary'),
                    'start': created_event.get('start'),
                    'end': created_event.get('end'),
                    'htmlLink': created_event.get('htmlLink'),
                    'attendees': created_event.get('attendees', []),
                    'hangoutLink': created_event.get('hangoutLink', '')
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
