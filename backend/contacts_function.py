import json
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

def lambda_handler(event, context):
    """
    Lambda function to search Google Contacts.
    
    Features:
    - Case-insensitive matching
    - Partial name support
    - First name / last name matching
    - Smart scoring and ranking
    """
    
    print("👥 Contacts Lambda invoked")
    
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
        # Get access token
        auth_header = event.get('headers', {}).get('Authorization') or event.get('headers', {}).get('authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return {
                'statusCode': 401,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Missing or invalid Authorization header'
                })
            }
        
        access_token = auth_header.replace('Bearer ', '')
        credentials = Credentials(token=access_token)
        
        # Parse request body
        body = json.loads(event.get('body', '{}'))
        search_name = body.get('name', '').strip()
        
        if not search_name:
            return {
                'statusCode': 400,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': 'Name parameter is required'
                })
            }
        
        print(f"🔍 Searching for contact: '{search_name}'")
        
        # Build People API service
        service = build('people', 'v1', credentials=credentials)
        
        # Search in contacts - get more results for better matching
        results = service.people().connections().list(
            resourceName='people/me',
            pageSize=100,  # Fetch 100 contacts for better matching (vs. searchContacts default of 10)
            personFields='names,emailAddresses,photos'
        ).execute()
        
        connections = results.get('connections', [])
        print(f"📊 Found {len(connections)} total contacts")
        
        # Normalize search term (lowercase for case-insensitive comparison)
        search_lower = search_name.lower()
        
        # Filter and score matches
        matches = []
        
        for person in connections:
            names = person.get('names', [])
            emails = person.get('emailAddresses', [])
            
            if not names or not emails:
                continue
            
            # Get primary name components
            primary_name = names[0]
            display_name = primary_name.get('displayName', '')
            given_name = primary_name.get('givenName', '')
            family_name = primary_name.get('familyName', '')
            
            # Get primary email
            primary_email = emails[0].get('value', '')
            
            # Get photo URL (optional)
            photos = person.get('photos', [])
            photo_url = photos[0].get('url', '') if photos else ''
            
            # Score the match (higher = better match)
            score = 0
            match_type = None
            
            # Match type 1: Exact full name match (case-insensitive)
            # "brooke van dyke" finds "Brooke Van Dyke"
            if display_name.lower() == search_lower:
                score = 100
                match_type = "exact_full"
            
            # Match type 2: Display name contains search term
            # "van dyke" finds "Brooke Van Dyke"
            elif search_lower in display_name.lower():
                score = 90
                match_type = "display_contains"
            
            # Match type 3: First name exact match (case-insensitive)
            # "brooke" finds "Brooke Van Dyke"
            elif given_name and given_name.lower() == search_lower:
                score = 80
                match_type = "first_exact"
            
            # Match type 4: Last name exact match (case-insensitive)
            # "van dyke" or "dyke" finds "Brooke Van Dyke"
            elif family_name and family_name.lower() == search_lower:
                score = 75
                match_type = "last_exact"
            
            # Match type 5: First name starts with search
            # "bro" finds "Brooke Van Dyke"
            elif given_name and given_name.lower().startswith(search_lower):
                score = 70
                match_type = "first_starts"
            
            # Match type 6: Last name starts with search
            # "van" finds "Brooke Van Dyke"
            elif family_name and family_name.lower().startswith(search_lower):
                score = 65
                match_type = "last_starts"
            
            # Match type 7: First name contains search
            # "rook" finds "Brooke Van Dyke"
            elif given_name and search_lower in given_name.lower():
                score = 60
                match_type = "first_contains"
            
            # Match type 8: Last name contains search
            # "dyk" finds "Brooke Van Dyke"
            elif family_name and search_lower in family_name.lower():
                score = 55
                match_type = "last_contains"
            
            # If any match found, add to results
            if score > 0:
                matches.append({
                    'name': display_name,
                    'email': primary_email,
                    'photoUrl': photo_url,
                    'score': score,
                    'match_type': match_type
                })
                print(f"  ✓ Match: {display_name} ({primary_email}) - score={score}, type={match_type}")
        
        # Sort by score (highest/best matches first)
        matches.sort(key=lambda x: x['score'], reverse=True)
        
        # Remove internal scoring data from response
        contacts = [{'name': m['name'], 'email': m['email'], 'photoUrl': m['photoUrl']} for m in matches]
        
        print(f"✅ Returning {len(contacts)} matches")
        
        return {
            'statusCode': 200,
            'headers': headers,
            'body': json.dumps({
                'success': True,
                'contacts': contacts,
                'count': len(contacts)
            })
        }
        
    except HttpError as error:
        print(f"❌ People API error: {error}")
        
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
                    'error': 'Insufficient permissions. Contacts scope required.'
                })
            }
        else:
            return {
                'statusCode': 500,
                'headers': headers,
                'body': json.dumps({
                    'success': False,
                    'error': f'People API error: {str(error)}'
                })
            }
    except json.JSONDecodeError:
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
