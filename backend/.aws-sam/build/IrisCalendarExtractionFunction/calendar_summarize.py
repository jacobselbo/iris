import json
import boto3
import os
from openai import OpenAI
from datetime import datetime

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


def format_event_for_prompt(event):
    """Format calendar event data for GPT prompt"""
    summary = event.get('summary', 'Untitled Event')
    start = event.get('start', {}).get('dateTime', 'Unknown time')
    end = event.get('end', {}).get('dateTime', 'Unknown time')
    description = event.get('description', 'No description')
    location = event.get('location', 'No location')
    attendees = event.get('attendees', [])
    
    attendees_list = ', '.join([a.get('email', 'Unknown') for a in attendees]) if attendees else 'No attendees'
    
    return f"""Event: {summary}
Start: {start}
End: {end}
Location: {location}
Description: {description}
Attendees: {attendees_list}
"""


def summarize_single_event(client, event):
    """
    Summarize a single calendar event with AI
    
    Args:
        client: OpenAI client
        event: Event dict with summary, start, end, description, location, attendees
        
    Returns:
        Dict with summary_text, preparation_items, importance, duration_minutes, meeting_type, key_topics
    """
    
    summary = event.get('summary', 'Untitled Event')
    
    print(f"📅 Summarizing event: {summary}")
    
    # Format event for prompt
    event_text = format_event_for_prompt(event)
    
    system_prompt = """You are an AI calendar analyst for a productivity assistant.

Your task is to analyze calendar events and provide structured insights.

For each event, provide:
1. **summary_text**: 1-2 sentence description of the event
2. **preparation_items**: Things to do or bring (list of strings, or empty list if none)
3. **importance**: One of: low, medium, high, critical
4. **duration_minutes**: Expected duration in minutes (calculate from start/end times)
5. **meeting_type**: One of: one-on-one, team-meeting, presentation, interview, social, focus-time, other
6. **key_topics**: Main discussion topics or agenda items (list of 2-5 topics)

Be practical and focus on helping the user prepare."""

    user_prompt = f"""Analyze this calendar event and provide a structured summary:

{event_text}

Return your analysis in JSON format:
{{
  "summary_text": "1-2 sentence description",
  "preparation_items": ["item1", "item2"],
  "importance": "medium",
  "duration_minutes": 60,
  "meeting_type": "team-meeting",
  "key_topics": ["topic1", "topic2"]
}}"""
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3,
            max_tokens=400
        )
        
        result_text = response.choices[0].message.content.strip()
        
        # Remove markdown code blocks if present
        if result_text.startswith('```json'):
            result_text = result_text[7:]
        if result_text.startswith('```'):
            result_text = result_text[3:]
        if result_text.endswith('```'):
            result_text = result_text[:-3]
        result_text = result_text.strip()
        
        # Parse JSON
        event_summary = json.loads(result_text)
        
        print(f"✅ Summarized: {event_summary['summary_text'][:50]}...")
        
        return event_summary
        
    except json.JSONDecodeError as e:
        print(f"⚠️ Failed to parse JSON response: {str(e)}")
        print(f"Raw response: {result_text}")
        # Fallback summary
        return {
            'summary_text': f"Event: {summary}",
            'preparation_items': [],
            'importance': 'medium',
            'duration_minutes': 60,
            'meeting_type': 'other',
            'key_topics': []
        }
    except Exception as e:
        print(f"❌ Error summarizing event: {str(e)}")
        return {
            'summary_text': f"Event: {summary}",
            'preparation_items': [],
            'importance': 'medium',
            'duration_minutes': 60,
            'meeting_type': 'other',
            'key_topics': []
        }


def create_schedule_digest(client, events):
    """
    Create a digest summary of a schedule (collection of events)
    
    Args:
        client: OpenAI client
        events: List of event dicts
        
    Returns:
        Dict with overview, priorities, concerns, recommendations, focus_time_minutes, meeting_density, preparation_needed
    """
    
    print(f"📆 Creating schedule digest for {len(events)} events")
    
    # Format events for prompt
    events_text = "\n\n".join([
        f"Event {i+1}:\n{format_event_for_prompt(event)}"
        for i, event in enumerate(events[:15])  # Limit to 15 events for digest
    ])
    
    system_prompt = """You are an AI calendar analyst for a productivity assistant.

Your task is to analyze a schedule (collection of calendar events) and provide strategic insights.

For the schedule, provide:
1. **overview**: 3-4 sentence summary of the schedule
2. **priorities**: Top 3 most important events (list of event titles)
3. **concerns**: Scheduling issues like conflicts, back-to-back meetings, etc. (string or empty)
4. **recommendations**: 3-5 suggestions to improve the schedule or prepare effectively
5. **focus_time_minutes**: Estimated available focus time between meetings (integer)
6. **meeting_density**: One of: light, moderate, heavy
7. **preparation_needed**: One of: high, medium, low

Be strategic and help the user manage their time effectively."""

    user_prompt = f"""Analyze this schedule and provide a digest:

{events_text}

Return your analysis in JSON format:
{{
  "overview": "3-4 sentence schedule overview",
  "priorities": ["Event 1", "Event 2", "Event 3"],
  "concerns": "Scheduling concerns or empty string",
  "recommendations": ["recommendation1", "recommendation2", "recommendation3"],
  "focus_time_minutes": 120,
  "meeting_density": "moderate",
  "preparation_needed": "medium"
}}"""
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3,
            max_tokens=600
        )
        
        result_text = response.choices[0].message.content.strip()
        
        # Remove markdown code blocks if present
        if result_text.startswith('```json'):
            result_text = result_text[7:]
        if result_text.startswith('```'):
            result_text = result_text[3:]
        if result_text.endswith('```'):
            result_text = result_text[:-3]
        result_text = result_text.strip()
        
        # Parse JSON
        digest = json.loads(result_text)
        
        print(f"✅ Created digest: {digest['overview'][:50]}...")
        
        return digest
        
    except Exception as e:
        print(f"❌ Error creating digest: {str(e)}")
        # Fallback digest
        return {
            'overview': f"You have {len(events)} events scheduled.",
            'priorities': [],
            'concerns': '',
            'recommendations': ["Review your schedule", "Block focus time", "Prepare for important meetings"],
            'focus_time_minutes': 0,
            'meeting_density': 'moderate',
            'preparation_needed': 'medium'
        }


def lambda_handler(event, context):
    """
    Lambda handler for calendar event summarization
    
    Two modes:
    
    1. Individual event summarization:
    {
      "mode": "individual",
      "event": {
        "summary": "Team Meeting",
        "start": {"dateTime": "2024-01-15T10:00:00Z"},
        "end": {"dateTime": "2024-01-15T11:00:00Z"},
        "description": "Discuss Q1 goals",
        "location": "Conference Room A",
        "attendees": [{"email": "john@example.com"}]
      }
    }
    
    Returns:
    {
      "success": true,
      "summary": {
        "summary_text": "1-2 sentence description",
        "preparation_items": ["item1", "item2"],
        "importance": "medium",
        "duration_minutes": 60,
        "meeting_type": "team-meeting",
        "key_topics": ["topic1", "topic2"]
      }
    }
    
    2. Schedule digest:
    {
      "mode": "digest",
      "events": [
        {"summary": "...", "start": {...}, "end": {...}, ...},
        {"summary": "...", "start": {...}, "end": {...}, ...}
      ]
    }
    
    Returns:
    {
      "success": true,
      "digest": {
        "overview": "3-4 sentence schedule summary",
        "priorities": ["Event 1", "Event 2", "Event 3"],
        "concerns": "Scheduling concerns",
        "recommendations": ["rec1", "rec2", "rec3"],
        "focus_time_minutes": 120,
        "meeting_density": "moderate",
        "preparation_needed": "medium"
      }
    }
    """
    
    print("📅 Calendar Summarize Lambda invoked")
    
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
        
        mode = body.get('mode', 'individual')
        
        # Get OpenAI client
        client = get_openai_client()
        
        if mode == 'individual':
            # Summarize single event
            event_data = body.get('event')
            
            if not event_data:
                return {
                    'statusCode': 400,
                    'headers': headers,
                    'body': json.dumps({
                        'success': False,
                        'error': 'event is required for individual mode'
                    })
                }
            
            summary = summarize_single_event(client, event_data)
            
            return {
                'statusCode': 200,
                'headers': headers,
                'body': json.dumps({
                    'success': True,
                    'summary': summary
                })
            }
            
        elif mode == 'digest':
            # Create schedule digest
            events = body.get('events', [])
            
            if not events:
                return {
                    'statusCode': 400,
                    'headers': headers,
                    'body': json.dumps({
                        'success': False,
                        'error': 'events is required for digest mode'
                    })
                }
            
            digest = create_schedule_digest(client, events)
            
            return {
                'statusCode': 200,
                'headers': headers,
                'body': json.dumps({
                    'success': True,
                    'digest': digest
                })
            }
            
        else:
            return {
                'statusCode': 400,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': f'Invalid mode: {mode}. Must be "individual" or "digest"'
                })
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
