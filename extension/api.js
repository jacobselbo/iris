
async function loadGoogleInformation(state) {
    try {
        const response = await fetch('https://www.googleapis.com/oauth2/v2/userinfo', {
            headers: {
                'Authorization': `Bearer ${state.authToken}`
            }
        });

        if (!response.ok) {
            throw new Error('Failed to load user info');
        }

        state.user = await response.json();
        state.userName = state.user.name || '';
        
    } catch (error) {
        console.error('Error loading Google information:', error);
        throw new Error('Session expired. Please sign in again.');
    }
}

async function fecthEmails(query = '', maxResults = 5) {
    
}

export { loadGoogleInformation };
