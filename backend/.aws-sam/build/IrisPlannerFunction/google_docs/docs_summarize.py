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


def format_doc_for_prompt(doc):
    """Format document data for GPT prompt"""
    doc_id = doc.get('id', 'Unknown')
    title = doc.get('name', 'Untitled')
    content = doc.get('content', '')[:2000]  # Limit content for prompt
    modified_time = doc.get('modifiedTime', 'Unknown')
    
    return f"""Document ID: {doc_id}
Title: {title}
Modified: {modified_time}
Content Preview:
{content}
"""


def summarize_single_doc(client, doc):
    """
    Summarize a single document with AI
    
    Args:
        client: OpenAI client
        doc: Document dict with id, name, content, modifiedTime
        
    Returns:
        Dict with summary, key_topics, document_type, action_items, completeness, purpose
    """
    
    doc_id = doc.get('id', 'Unknown')
    title = doc.get('name', 'Untitled')
    
    print(f"📄 Summarizing document: {title}")
    
    # Format document for prompt
    doc_text = format_doc_for_prompt(doc)
    
    system_prompt = """You are an AI document analyst for a productivity assistant.

Your task is to analyze Google Docs and provide structured summaries.

For each document, provide:
1. **summary_text**: 2-3 sentence overview of the document's content
2. **key_topics**: Main topics covered (2-5 topics as a list)
3. **document_type**: One of: meeting-notes, report, proposal, brainstorm, documentation, letter, other
4. **action_items**: Any TODOs or action items mentioned (list of strings, or empty list if none)
5. **completeness**: One of: draft, in-progress, complete, needs-review
6. **purpose**: One sentence explaining why this document was created

Be concise and focus on what matters most."""

    user_prompt = f"""Analyze this document and provide a structured summary:

{doc_text}

Return your analysis in JSON format:
{{
  "summary_text": "2-3 sentence overview",
  "key_topics": ["topic1", "topic2", "topic3"],
  "document_type": "meeting-notes",
  "action_items": ["action1", "action2"],
  "completeness": "draft",
  "purpose": "One sentence purpose"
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
        summary = json.loads(result_text)
        
        # Add document metadata
        summary['document_id'] = doc_id
        summary['title'] = title
        
        print(f"✅ Summarized: {summary['summary_text'][:50]}...")
        
        return summary
        
    except json.JSONDecodeError as e:
        print(f"⚠️ Failed to parse JSON response: {str(e)}")
        print(f"Raw response: {result_text}")
        return create_fallback_summary(doc_id, title, doc.get('content', ''))
    except Exception as e:
        print(f"❌ Error summarizing document: {str(e)}")
        return create_fallback_summary(doc_id, title, doc.get('content', ''))


def create_fallback_summary(doc_id, title, content):
    """Create a basic fallback summary when AI fails"""
    
    content_preview = content[:200] if content else "No content available"
    
    return {
        'document_id': doc_id,
        'title': title,
        'summary_text': f"Document titled '{title}'. {content_preview}...",
        'key_topics': ['Document content'],
        'document_type': 'other',
        'action_items': [],
        'completeness': 'unknown',
        'purpose': 'Purpose not determined'
    }


def create_docs_digest(client, docs):
    """
    Create a digest summary of a collection of documents
    
    Args:
        client: OpenAI client
        docs: List of document dicts
        
    Returns:
        Dict with overview, categories, recent_activity, recommendations, needs_attention
    """
    
    print(f"📚 Creating digest for {len(docs)} documents")
    
    # Format documents for prompt
    docs_text = "\n\n".join([
        f"Document {i+1}:\n{format_doc_for_prompt(doc)}"
        for i, doc in enumerate(docs[:10])  # Limit to 10 docs for digest
    ])
    
    system_prompt = """You are an AI document analyst for a productivity assistant.

Your task is to analyze a collection of Google Docs and provide a high-level digest.

For the collection, provide:
1. **overview**: 3-4 sentence summary of the document collection
2. **categories**: Breakdown by document type (e.g., {"meeting-notes": 5, "reports": 3})
3. **recent_activity**: Summary of recent changes or activity
4. **recommendations**: 3-5 suggested actions the user should take
5. **needs_attention**: Documents that require immediate attention (list of titles)

Focus on insights and actionable information."""

    user_prompt = f"""Analyze this collection of documents and provide a digest:

{docs_text}

Return your analysis in JSON format:
{{
  "overview": "3-4 sentence collection overview",
  "categories": {{"meeting-notes": 2, "reports": 1}},
  "recent_activity": "Summary of recent changes",
  "recommendations": ["action1", "action2", "action3"],
  "needs_attention": ["doc title 1", "doc title 2"]
}}"""
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3,
            max_tokens=700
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
            'overview': f"You have {len(docs)} documents in your collection.",
            'categories': {'other': len(docs)},
            'recent_activity': "Unable to analyze recent activity",
            'recommendations': ["Review your documents", "Organize by category", "Archive old documents"],
            'needs_attention': []
        }


def lambda_handler(event, context):
    """
    Lambda handler for Google Docs summarization
    
    Two modes:
    
    1. Individual document summarization:
    {
      "mode": "individual",
      "doc": {
        "id": "doc_id",
        "name": "Document Title",
        "content": "Document content...",
        "modifiedTime": "2024-01-15T10:30:00Z"
      }
    }
    
    Returns:
    {
      "success": true,
      "summary": {
        "document_id": "doc_id",
        "title": "Document Title",
        "summary_text": "2-3 sentence overview",
        "key_topics": ["topic1", "topic2"],
        "document_type": "meeting-notes",
        "action_items": ["action1"],
        "completeness": "draft",
        "purpose": "Purpose explanation"
      }
    }
    
    2. Collection digest:
    {
      "mode": "digest",
      "docs": [
        {"id": "1", "name": "Doc 1", "content": "...", "modifiedTime": "..."},
        {"id": "2", "name": "Doc 2", "content": "...", "modifiedTime": "..."}
      ]
    }
    
    Returns:
    {
      "success": true,
      "digest": {
        "overview": "3-4 sentence collection summary",
        "categories": {"meeting-notes": 5, "reports": 3},
        "recent_activity": "Summary of recent changes",
        "recommendations": ["action1", "action2", "action3"],
        "needs_attention": ["doc title 1", "doc title 2"]
      }
    }
    """
    
    print("📄 Docs Summarize Lambda invoked")
    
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
            # Summarize single document
            doc = body.get('doc')
            
            if not doc:
                return {
                    'statusCode': 400,
                    'headers': headers,
                    'body': json.dumps({
                        'success': False,
                        'error': 'doc is required for individual mode'
                    })
                }
            
            summary = summarize_single_doc(client, doc)
            
            return {
                'statusCode': 200,
                'headers': headers,
                'body': json.dumps({
                    'success': True,
                    'summary': summary
                })
            }
            
        elif mode == 'digest':
            # Create collection digest
            docs = body.get('docs', [])
            
            if not docs:
                return {
                    'statusCode': 400,
                    'headers': headers,
                    'body': json.dumps({
                        'success': False,
                        'error': 'docs is required for digest mode'
                    })
                }
            
            digest = create_docs_digest(client, docs)
            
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
