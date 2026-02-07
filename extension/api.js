import { refreshToken } from './auth.js';
import CONFIG from './configImport.js';
import { state } from './auth.js';

async function fetchWithRetry(url, options = {}, retries = CONFIG.RETRY_ATTEMPTS, delay = CONFIG.RETRY_DELAY) {
    options.headers = options.headers || {
        'Authorization': `Bearer ${state.authToken}`,
        'Content-Type': 'application/json'
    };

    for (let attempt = 0; attempt <= retries; attempt++) {
        try {
            const response = await fetch(url, options);
            if (!response.ok) {
                if (response.status === 401) {
                    await refreshToken();
                }
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            return await response.json();
        } catch (error) {
            if (attempt < retries) {
                console.warn(`Fetch attempt ${attempt + 1} failed. Retrying in ${delay}ms...`);
                await new Promise(res => setTimeout(res, delay));
            } else {
                console.error('All fetch attempts failed.');
                throw error;
            }
        }
    }
}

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

/* GMAIL */

async function fetchEmails(query = '', maxResults = 5) {
    const data = await fetchWithRetry(CONFIG.API_BASE + CONFIG.ENDPOINTS.GMAIL_SEARCH, {
        method: 'POST',
        body: JSON.stringify({
            query: query,
            maxResults: maxResults
        })
    });
    state.currentEmails = data.emails;
    return data.emails;
}

async function fetchEmailSummary(emails) {
    const data = await fetchWithRetry(CONFIG.API_BASE + CONFIG.ENDPOINTS.GMAIL_SUMMARIZE, {
        method: 'POST',
        body: JSON.stringify({
            mode: 'digest',
            emails: emails
        })
    });
    return data.digest;
}


/* DOCUMENTS */

async function fetchDocuments(maxResults = 10, orderBy = 'modifiedTime desc') {
    const data = await fetchWithRetry(CONFIG.API_BASE + CONFIG.ENDPOINTS.DOCS_LIST, {
        method: 'POST',
        body: JSON.stringify({
            maxResults,
            orderBy
        })
    });
    state.currentDocuments = data.documents;
    return data.documents;
}

/* CALENDAR EVENTS */

async function fetchCalendarEvents(timeMin, timeMax, maxResults = 10) {
    const data = await fetchWithRetry(CONFIG.API_BASE + CONFIG.ENDPOINTS.CALENDAR_LIST, {
        method: 'POST',
        body: JSON.stringify({
            timeMin,
            timeMax,
            maxResults
        })
    });
    state.currentEvents = data.events;
    return data.events;
}

/* CONTACTS */

async function fetchContacts(name, maxResults = 10) {
    const data = await fetchWithRetry(CONFIG.API_BASE + CONFIG.ENDPOINTS.CONTACTS_SEARCH, {
        method: 'POST',
        body: JSON.stringify({
            name,
            maxResults
        })
    });
    state.currentContacts = data.contacts;
    return data.contacts;
}

/* PLANNING */

async function fetchPlan(prompt) {
    const data = await fetchWithRetry(CONFIG.API_BASE + CONFIG.ENDPOINTS.PLAN, {
        method: 'POST',
        body: JSON.stringify({
            transcript: prompt,
            userName: state.userName
        })
    });
    return data.plan;
}

/* GMAIL TOOLS */
async function executeGmailSearch(parameters) {
    const query = parameters.query || '';
    const maxResults = parameters.maxResults || CONFIG.DEFAULT_EMAIL_COUNT;

    console.log(`📧 Fetching emails: query="${query}", maxResults=${maxResults}`);

    const emails = await fetchEmails(query, maxResults);
    const summary = await fetchEmailSummary(emails);

    console.log(summary);

    chrome.runtime.sendMessage({ type: "SYSTEM_MESSAGE", message: summary.overall_summary });
}

async function executePlan(plan) {
    if (plan.confidence < 0.5) {
        chrome.runtime.sendMessage({ type: "SYSTEM_MESSAGE", message: "I'm not confident enough to execute that command. Can you please retry?" });
        return;
    }

    switch (plan.tool) {
        case 'gmail_search':
            await executeGmailSearch(plan.parameters);
            break;

        case 'gmail_send':
            await executeGmailSend(plan.parameters);
            break;

        case 'calendar_create':
            await executeCalendarCreate(plan.parameters);
            break;

        case 'calendar_list':
            await executeCalendarList(plan.parameters);
            break;

        case 'docs_create':
            await executeDocsCreate(plan.parameters);
            break;

        case 'docs_list':
            await executeDocsList(plan.parameters);
            break;

        case 'unknown':
            const reasoningText = plan.reasoning ? `: ${plan.reasoning}` : '';
            chrome.runtime.sendMessage({ type: "SYSTEM_MESSAGE", message: "I didn't understand that command. Can you please retry?" });
            break;

        default:
            chrome.runtime.sendMessage({ type: "SYSTEM_MESSAGE", message: "I didn't understand that command. Can you please retry?" });
    }
}

export { loadGoogleInformation, executePlan, fetchPlan };
