const CONFIG = {
    API_BASE: 'https://e6xo591ys4.execute-api.us-east-2.amazonaws.com/prod',
    ENDPOINTS: {
        GMAIL_SEARCH: '/gmail/search',
        GMAIL_SEND: '/gmail/send',
        GMAIL_SUMMARIZE: '/summarize',
        CONTACTS_SEARCH: '/contacts/search',
        CALENDAR_CREATE: '/calendar/create',
        CALENDAR_LIST: '/calendar/list',
        CALENDAR_SUMMARIZE: '/calendar/summarize',
        DOCS_CREATE: '/docs/create',
        DOCS_LIST: '/docs/list',
        DOCS_SUMMARIZE: '/docs/summarize',
        STT_TRANSCRIBE: '/stt/transcribe',
        TTS: '/tts',
        PLAN: '/plan'
    },

    // OAuth
    SCOPES: [
        'https://www.googleapis.com/auth/gmail.readonly',
        'https://www.googleapis.com/auth/gmail.send',
        'https://www.googleapis.com/auth/contacts.readonly',
        'https://www.googleapis.com/auth/calendar',
        'https://www.googleapis.com/auth/documents',
        'https://www.googleapis.com/auth/drive.readonly',
        'https://www.googleapis.com/auth/userinfo.email'
    ],

    // Retry settings
    RETRY_ATTEMPTS: 3,
    RETRY_DELAY: 1000,

    MAX_RECORDING_TIME_MS: 60000,  // 1 minute
    DEFAULT_EMAIL_COUNT: 5
}

export default CONFIG;