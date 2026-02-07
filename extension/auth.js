import { loadGoogleInformation } from "./api.js";

const state = {
    user: null,
    authToken: null,
    userName: null,  // User's full name from Google profile
    isRecording: false,
    mediaRecorder: null,
    audioChunks: [],
    recordingStartTime: null,
    currentEmails: [],
    currentDocuments: [],
    currentEvents: [],
    currentContacts: []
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

    await new Promise((resolve, reject) => { 
      loadGoogleInformation(state).then(resolve)
      .catch(() => {
        console.log("Failed to load user info with current token, attempting to refresh token...");
        // If loading user info fails, try refreshing the token and loading again
        refreshToken().then(() => {
          loadGoogleInformation(state).then(resolve).catch(reject);
        }).catch(reject);
      }); 
    }).catch((error) => {
      console.error("Error during authentication initialization:", error);
      throw new Error('Authentication failed. Please sign in again.');
    });

    console.log("User signed in with Google, token stored, and information loaded.");
}

export { initAuth, refreshToken, state };
