import json
import os
import boto3
from openai import OpenAI

# Initialize AWS clients
secrets_client = boto3.client('secretsmanager')

# Global OpenAI client (initialized on cold start)
openai_client = None

def get_openai_client():
    """Get or create OpenAI client with API key."""
    global openai_client
    
    if openai_client is not None:
        return openai_client
    
    # For local testing, use environment variable
    api_key = os.environ.get('OPENAI_API_KEY')
    
    # For Lambda, use Secrets Manager
    if not api_key:
        try:
            print("🔐 Fetching OpenAI API key from Secrets Manager...")
            secret_response = secrets_client.get_secret_value(
                SecretId=os.environ.get('SECRET_NAME', 'iris-openai-key')
            )
            secret_data = json.loads(secret_response['SecretString'])
            api_key = secret_data['openai_api_key']
            print("✅ API key retrieved successfully")
        except Exception as e:
            print(f"❌ Failed to get API key from Secrets Manager: {str(e)}")
            raise ValueError("OPENAI_API_KEY not found in environment or Secrets Manager")
    
    openai_client = OpenAI(api_key=api_key)
    return openai_client


def generate_conversational_response(action_type, action_result, user_query, user_name=None):
    """
    Generate a natural, conversational response based on action results
    
    Args:
        action_type: Type of action (gmail_search, calendar_list, etc.)
        action_result: The result from executing the action
        user_query: Original user query
        user_name: User's name for personalization
        
    Returns:
        Dict with conversational_text and context
    """
    
    client = get_openai_client()
    
    # Create context-aware prompt
    system_prompt = f"""You are Iris, a friendly and helpful voice assistant.

Your job is to generate natural, conversational spoken responses based on actions you've completed.

Guidelines:
1. **Be conversational and natural** - Speak like a helpful human assistant
2. **Be concise but informative** - Provide key details without overwhelming
3. **Acknowledge the action** - Confirm what you did
4. **Highlight important information** - Surface key insights
5. **Use natural speech patterns** - Contractions, casual language
6. **Be proactive** - Suggest next steps when appropriate
7. **Personalize when possible** - Use the user's name if provided
{f"8. **User's name is {user_name}** - Use it naturally in conversation" if user_name else ""}

Response Style:
- ✅ "I found 5 emails from today. The most recent is from John about the quarterly review."
- ✅ "You have 3 meetings tomorrow. Your first one is at 9am with the design team."
- ✅ "I've created a meeting for tomorrow at 2pm and sent invites to Sarah and Mike."
- ❌ "Action: gmail_search. Result: 5 emails returned. Status: success." (too robotic)
- ❌ "The system has successfully executed the requested operation." (too formal)

Keep responses under 3 sentences for quick listening.
Focus on what matters most to the user.
"""

    # Build the prompt based on action type
    user_prompt = generate_prompt_for_action(action_type, action_result, user_query)
    
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.7,  # Higher for more natural, conversational responses
        max_tokens=150
    )
        
    conversational_text = response.choices[0].message.content.strip()
        
    print(f"✅ Generated response: {conversational_text[:100]}...")
        
    return {
        'conversational_text': conversational_text,
        'action_type': action_type,
        'success': True
    }
        



def generate_prompt_for_action(action_type, action_result, user_query):
    """
    Generate appropriate prompt based on action type
    
    Args:
        action_type: Type of action executed
        action_result: Result data from the action
        user_query: Original user query
        
    Returns:
        Formatted prompt string
    """
    
    if action_type == 'gmail_search':
        emails = action_result.get('emails', [])
        count = len(emails)
        
        email_summaries = []
        for i, email in enumerate(emails[:3]):  # Top 3 emails
            summary = f"- From {email.get('from', 'Unknown')}: {email.get('subject', 'No subject')}"
            if email.get('summary'):
                summary += f"\n  Summary: {email['summary']}"
            email_summaries.append(summary)
        
        emails_text = "\n".join(email_summaries)
        
        return f"""User asked: "{user_query}"

I searched their Gmail and found {count} email(s).

Top emails:
{emails_text}

Generate a natural, spoken response that:
- Confirms how many emails were found
- Highlights the most important or recent ones
- Mentions key details (sender, subject, or summary)
- Suggests an action if appropriate (e.g., "Would you like me to read the first one?")

Speak as if talking to the user directly."""

    elif action_type == 'calendar_list':
        events = action_result.get('events', [])
        count = len(events)
        
        event_summaries = []
        for event in events[:3]:  # Top 3 events
            title = event.get('summary', 'Untitled')
            start = event.get('start', {}).get('dateTime', 'Unknown time')
            event_summaries.append(f"- {title} at {start}")
        
        events_text = "\n".join(event_summaries)
        
        return f"""User asked: "{user_query}"

I checked their calendar and found {count} event(s).

Upcoming events:
{events_text}

Generate a natural, spoken response that:
- Confirms how many events are scheduled
- Mentions the first or most important events
- Provides time details naturally (e.g., "at 2pm" not "14:00:00")
- Offers to provide more details if needed

Speak conversationally."""

    elif action_type == 'gmail_send':
        recipient = action_result.get('recipient', 'the recipient')
        subject = action_result.get('subject', 'your message')
        
        return f"""User asked: "{user_query}"

I sent an email to {recipient} with subject "{subject}".

Generate a natural, spoken confirmation that:
- Confirms the email was sent
- Mentions the recipient
- Optionally mentions the subject
- Sounds friendly and reassuring

Keep it brief and natural."""

    elif action_type == 'calendar_create':
        event = action_result.get('event', {})
        title = event.get('summary', 'the event')
        start = event.get('start', 'the scheduled time')
        
        return f"""User asked: "{user_query}"

I created a calendar event "{title}" scheduled for {start}.

Generate a natural, spoken confirmation that:
- Confirms the event was created
- Mentions the event name
- States the time naturally
- Mentions if invites were sent (if applicable)

Sound helpful and efficient."""

    elif action_type == 'docs_list':
        docs = action_result.get('docs', [])
        count = len(docs)
        
        doc_summaries = []
        for doc in docs[:3]:
            doc_summaries.append(f"- {doc.get('name', 'Untitled')}")
        
        docs_text = "\n".join(doc_summaries)
        
        return f"""User asked: "{user_query}"

I found {count} document(s) in their Google Drive.

Recent documents:
{docs_text}

Generate a natural, spoken response that:
- Confirms how many documents were found
- Mentions the most recent ones
- Offers to open or summarize them
- Sounds helpful

Keep it conversational."""

    elif action_type == 'docs_create':
        doc = action_result.get('doc', {})
        title = doc.get('name', 'the document')
        
        return f"""User asked: "{user_query}"

I created a new Google Doc called "{title}".

Generate a natural, spoken confirmation that:
- Confirms the document was created
- Mentions the title
- Offers to open it or add content
- Sounds productive

Be brief and friendly."""

    else:
        # Generic fallback
        return f"""User asked: "{user_query}"

I completed the action: {action_type}

Result: {json.dumps(action_result, indent=2)[:500]}

Generate a natural, spoken response that:
- Confirms the action was completed
- Provides key information from the result
- Sounds helpful and conversational

Keep it simple and natural."""



def lambda_handler(event, context):
    """
    Lambda handler for response generation
    
    Expects:
    {
      "action_type": "gmail_search",
      "action_result": {...},
      "user_query": "show my emails",
      "user_name": "Alex"
    }
    
    Returns:
    {
      "success": true,
      "conversational_text": "I found 5 emails from today...",
      "action_type": "gmail_search"
    }
    """
    
    print("🗣️ Response Generator Lambda invoked")
    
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
        
        action_type = body.get('action_type')
        action_result = body.get('action_result', {})
        user_query = body.get('user_query', '')
        user_name = body.get('user_name', '')
        
        if not action_type:
            return {
                'statusCode': 400,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'action_type is required'
                })
            }
        
        print(f"📊 Generating response for action: {action_type}")
        
        # Generate conversational response
        result = generate_conversational_response(
            action_type=action_type,
            action_result=action_result,
            user_query=user_query,
            user_name=user_name
        )
        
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