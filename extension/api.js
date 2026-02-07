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
                console.error(response)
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

async function fetchDocsSummary(docs) {
    const data = await fetchWithRetry(CONFIG.API_BASE + CONFIG.ENDPOINTS.DOCS_SUMMARIZE, {
        method: 'POST',
        body: JSON.stringify({
            mode: 'digest',
            docs: docs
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

async function fetchCalendarSummary(events) {
    const data = await fetchWithRetry(CONFIG.API_BASE + CONFIG.ENDPOINTS.CALENDAR_SUMMARIZE, {
        method: 'POST',
        body: JSON.stringify({
            mode: 'digest',
            events: events
        })
    });
    return data.digest;
}

async function fetchCalendarEventSummary(event) {
    const data = await fetchWithRetry(CONFIG.API_BASE + CONFIG.ENDPOINTS.CALENDAR_SUMMARIZE, {
        method: 'POST',
        body: JSON.stringify({
            mode: 'individual',
            event: event
        })
    });
    return data.summary;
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

async function sendSystemMessage(message) {
    if (!message) {
        return;
    }

    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
        if (!tabs[0]) return;
        chrome.tabs.sendMessage(tabs[0].id, { type: "SYSTEM_MESSAGE", message });
    });
}

function isValidEmail(value) {
    if (!value) {
        return false;
    }

    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
}

/* GMAIL TOOLS */
async function executeGmailSearch(parameters) {
    const query = parameters.query || '';
    const maxResults = parameters.maxResults || CONFIG.DEFAULT_EMAIL_COUNT;

    console.log(`📧 Fetching emails: query="${query}", maxResults=${maxResults}`);

    const emails = await fetchEmails(query, maxResults);
    const summary = await fetchEmailSummary(emails);

    console.log(summary);

    await sendSystemMessage(summary.overall_summary);
}

async function executeGmailSend(parameters) {
    let to = parameters.to || '';
    const subject = parameters.subject || '';
    const body = parameters.body || '';

    if (!isValidEmail(to)) {
        const contacts = await fetchContacts(to, 5);
        const resolved = contacts && contacts.length > 0 ? contacts[0].email : '';
        if (!resolved) {
            await sendSystemMessage(`I couldn't find a contact for "${to}".`);
            return;
        }
        to = resolved;
    }

    const data = await fetchWithRetry(CONFIG.API_BASE + CONFIG.ENDPOINTS.GMAIL_SEND, {
        method: 'POST',
        body: JSON.stringify({
            to,
            subject,
            body
        })
    });

    const message = data.message || (to ? `Email sent to ${to}.` : 'Email sent.');
    await sendSystemMessage(message);
}

async function executeCalendarCreate(parameters) {
    const summary = parameters.summary || '';
    const start = parameters.start || '';
    const end = parameters.end || '';
    const description = parameters.description || '';
    const attendees = parameters.attendees || [];
    const location = parameters.location || '';

    const data = await fetchWithRetry(CONFIG.API_BASE + CONFIG.ENDPOINTS.CALENDAR_CREATE, {
        method: 'POST',
        body: JSON.stringify({
            summary,
            start,
            end,
            description,
            attendees,
            location
        })
    });

    const message = data.message || (summary ? `Event "${summary}" created.` : 'Event created.');
    await sendSystemMessage(message);
}

async function executeCalendarList(parameters) {
    const timeMin = parameters.timeMin;
    const timeMax = parameters.timeMax;
    const maxResults = parameters.maxResults || 10;

    const events = await fetchCalendarEvents(timeMin, timeMax, maxResults);
    if (!events || events.length === 0) {
        await sendSystemMessage('No events found for that range.');
        return;
    }

    if (events.length === 1) {
        const summary = await fetchCalendarEventSummary(events[0]);
        await sendSystemMessage(summary?.summary_text || 'Here is your event summary.');
        return;
    }

    const summary = await fetchCalendarSummary(events);
    await sendSystemMessage(summary?.overview || 'Here is your schedule overview.');
}

async function executeDocsCreate(parameters) {
    const title = parameters.title || '';
    const content = parameters.content || '';

    const data = await fetchWithRetry(CONFIG.API_BASE + CONFIG.ENDPOINTS.DOCS_CREATE, {
        method: 'POST',
        body: JSON.stringify({
            title,
            content
        })
    });

    const message = data.message || (title ? `Document "${title}" created.` : 'Document created.');
    await sendSystemMessage(message);
}

async function executeDocsList(parameters) {
    const maxResults = parameters.maxResults || 10;
    const orderBy = parameters.orderBy || 'modifiedTime desc';

    const docs = await fetchDocuments(maxResults, orderBy);
    if (!docs || docs.length === 0) {
        await sendSystemMessage('No documents found.');
        return;
    }

    const summary = await fetchDocsSummary(docs);
    await sendSystemMessage(summary.overview || 'Here is your document overview.');
}

async function executeContactsSearch(parameters) {
    const name = parameters.name || '';
    const maxResults = parameters.maxResults || 5;

    const contacts = await fetchContacts(name, maxResults);
    if (!contacts || contacts.length === 0) {
        await sendSystemMessage('No contacts found.');
        return;
    }

    const preview = contacts.slice(0, 3).map((contact) => `${contact.name}: ${contact.email}`).join('; ');
    await sendSystemMessage(`Found ${contacts.length} contact(s). ${preview}`);
}

async function executePlan(plan) {
    if (plan.confidence < 0.5) {
        await sendSystemMessage("I'm not confident enough to execute that command. Can you please retry?");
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

        case 'contacts_search':
            await executeContactsSearch(plan.parameters);
            break;

        case 'unknown':
            const reasoningText = plan.reasoning ? `: ${plan.reasoning}` : '';
            await sendSystemMessage("I didn't understand that command. Can you please retry?");
            break;

        default:
            await sendSystemMessage("I didn't understand that command. Can you please retry?");
    }
}

export { loadGoogleInformation, executePlan, fetchPlan };
