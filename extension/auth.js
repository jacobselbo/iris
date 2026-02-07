const state = {
    user: null,
    authToken: null,
    userName: null,  // User's full name from Google profile
    isRecording: false,
    mediaRecorder: null,
    audioChunks: [],
    recordingStartTime: null,
    currentEmails: []
};

async function signIntoGoogle() {
    return new Promise((resolve, reject) => {
        chrome.identity.getAuthToken({ interactive: true }, (token) => {
            if (chrome.runtime.lastError || !token) {
                reject(new Error(chrome.runtime.lastError?.message || 'Failed to get auth token'));
                return;
            }
            resolve(token);
        });
    });
}

async function refreshSignInGoogle() {
    await new Promise((resolve, reject) => {
      chrome.identity.getAuthToken({ interactive: false }, (token) => {
        if (chrome.runtime.lastError || !token) {
          reject(new Error(chrome.runtime.lastError?.message || 'Failed to get auth token'));
        } else {
          resolve(token);
        }
      });
    });
}

async function refreshToken() {
    if (state.authToken) {
        await new Promise((resolve) => {
        chrome.identity.removeCachedAuthToken({ token: state.authToken }, resolve);
      });
    }

    const newToken = await refreshSignInGoogle();
    state.authToken = newToken;

    await chrome.storage.local.set({ authToken: newToken });
}

async function initAuth() {
    let token = await signIntoGoogle();
    state.authToken = token;

    await chrome.storage.local.set({ authToken: token });

    await loadGoogleInformation();
}