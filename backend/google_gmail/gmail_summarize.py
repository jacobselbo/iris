import json
import boto3
import os
from openai import OpenAI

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


def format_email_for_prompt(email):
    """Format email data for GPT prompt"""
    from_addr = email.get('from', 'Unknown')
    subject = email.get('subject', 'No subject')
    snippet = email.get('snippet', '')
    body = email.get('body', '')[:1500]  # Limit body for prompt
    date = email.get('date', 'Unknown')
    
    return f"""From: {from_addr}
Subject: {subject}
Date: {date}
Snippet: {snippet}
Body:
{body}
"""


def summarize_single_email(client, email):
    """
    Summarize a single email with AI
    
    Args:
        client: OpenAI client
        email: Email dict with from, subject, snippet, body, date
        
    Returns:
        Dict with summary and action_items
    """
    
    subject = email.get('subject', 'No subject')
    
    print(f"📧 Summarizing email: {subject}")
    
    # Format email for prompt
    email_text = format_email_for_prompt(email)
    
    system_prompt = """You are an AI email analyst for a productivity assistant.

Your task is to analyze emails and provide concise summaries with actionable insights.

For each email, provide:
1. **summary**: 2-3 sentence summary of the email's content and key points
2. **action_items**: List of specific tasks or actions the user should take (empty list if none)

Be concise and focus on what matters most to the user."""

    user_prompt = f"""Analyze this email and provide a structured summary:

{email_text}

Return your analysis in JSON format:
{{
  "summary": "2-3 sentence email summary",
  "action_items": ["action1", "action2"]
}}"""
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3,
            max_tokens=300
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
        summary = json.loads(result_text)
        
        print(f"✅ Summarized: {summary['summary'][:50]}...")
        
        return summary
        
    except json.JSONDecodeError as e:
        print(f"⚠️ Failed to parse JSON response: {str(e)}")
        print(f"Raw response: {result_text}")
        # Fallback summary
        return {
            'summary': f"Email from {email.get('from', 'Unknown')} about {subject}",
            'action_items': []
        }
    except Exception as e:
        print(f"❌ Error summarizing email: {str(e)}")
        return {
            'summary': f"Email from {email.get('from', 'Unknown')} about {subject}",
            'action_items': []
        }


def create_email_digest(client, emails):
    """
    Create a digest summary of a collection of emails
    
    Args:
        client: OpenAI client
        emails: List of email dicts
        
    Returns:
        Dict with overall_summary, themes, urgent_items, suggested_actions
    """
    
    print(f"📬 Creating digest for {len(emails)} emails")
    
    # Format emails for prompt
    emails_text = "\n\n".join([
        f"Email {i+1}:\n{format_email_for_prompt(email)}"
        for i, email in enumerate(emails[:10])  # Limit to 10 emails for digest
    ])
    
    system_prompt = """You are an AI email analyst for a productivity assistant.

Your task is to analyze a collection of emails and provide a high-level digest.

For the collection, provide:
1. **overall_summary**: 3-4 sentence summary of the email collection
2. **themes**: Key topics or themes across emails (2-5 themes as a list)
3. **urgent_items**: Urgent matters requiring immediate attention (list of strings)
4. **suggested_actions**: 2-5 recommended actions the user should take

Focus on insights and actionable information."""

    user_prompt = f"""Analyze this collection of emails and provide a digest:

{emails_text}

Return your analysis in JSON format:
{{
  "overall_summary": "3-4 sentence collection overview",
  "themes": ["theme1", "theme2", "theme3"],
  "urgent_items": ["urgent item 1", "urgent item 2"],
  "suggested_actions": ["action1", "action2", "action3"]
}}"""
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3,
            max_tokens=500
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
        
        print(f"✅ Created digest: {digest['overall_summary'][:50]}...")
        
        return digest
        
    except Exception as e:
        print(f"❌ Error creating digest: {str(e)}")
        # Fallback digest
        return {
            'overall_summary': f"You have {len(emails)} emails in your inbox.",
            'themes': ['General correspondence'],
            'urgent_items': [],
            'suggested_actions': ["Review your emails", "Respond to important messages", "Archive processed emails"]
        }


def lambda_handler(event, context):
    """
    Lambda handler for Gmail summarization
    
    Two modes:
    
    1. Individual email summarization:
    {
      "mode": "individual",
      "email": {
        "from": "john@example.com",
        "subject": "Meeting tomorrow",
        "snippet": "Quick reminder about...",
        "body": "Full email body...",
        "date": "2024-01-15T10:30:00Z"
      }
    }
    
    Returns:
    {
      "success": true,
      "summary": {
        "summary": "2-3 sentence email summary",
        "action_items": ["action1", "action2"]
      }
    }
    
    2. Email digest:
    {
      "mode": "digest",
      "emails": [
        {"from": "...", "subject": "...", "snippet": "...", "body": "...", "date": "..."},
        {"from": "...", "subject": "...", "snippet": "...", "body": "...", "date": "..."}
      ]
    }
    
    Returns:
    {
      "success": true,
      "digest": {
        "overall_summary": "3-4 sentence collection summary",
        "themes": ["theme1", "theme2"],
        "urgent_items": ["urgent item 1"],
        "suggested_actions": ["action1", "action2"]
      }
    }
    """
    
    print("📧 Gmail Summarize Lambda invoked")
    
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
            # Summarize single email
            email = body.get('email')
            
            if not email:
                return {
                    'statusCode': 400,
                    'headers': headers,
                    'body': json.dumps({
                        'success': False,
                        'error': 'email is required for individual mode'
                    })
                }
            
            summary = summarize_single_email(client, email)
            
            return {
                'statusCode': 200,
                'headers': headers,
                'body': json.dumps({
                    'success': True,
                    'summary': summary
                })
            }
            
        elif mode == 'digest':
            # Create email digest
            emails = body.get('emails', [])
            
            if not emails:
                return {
                    'statusCode': 400,
                    'headers': headers,
                    'body': json.dumps({
                        'success': False,
                        'error': 'emails is required for digest mode'
                    })
                }
            
            digest = create_email_digest(client, emails)
            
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
