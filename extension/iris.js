let shadow;
let irisTimeout = null;
let chatWindow;
let messageHistory = [];
let nextMessageId = 0;
let clearMessagesTimeout = null;
let currentThinkingUserMessage = null;
let currentThinkingSystemMessage = null;
let CONFIG = null;
let API_BASE_URL = null;

function removeMessage(message) {
    if (message != null) {
        if (message.interval != null) {
            clearInterval(message.interval);
        }

        if (message.element != null && message.element.parentNode != null) {
            message.element.classList.add("iris-message-exit");
            const removeMessage = () => {
                message.element.removeEventListener("transitionend", removeMessage);
                message.element.remove();
            };
            message.element.addEventListener("transitionend", removeMessage, { once: true });
        }
    }
}

function removeAllMessages() {
    messageHistory.forEach((entry) => {
        const element = entry.element;
        if (!element || !element.isConnected) {
            return;
        }

        removeMessage(entry);
    });
    messageHistory = [];
}

function scheduleClearMessages() {
    if (clearMessagesTimeout) {
        clearTimeout(clearMessagesTimeout);
    }

    clearMessagesTimeout = setTimeout(removeAllMessages, 30000);
}

function initDom() {
    // shadow dom to please avoid global html
    const host = document.createElement("div");
    host.id = "iris-extension-host";
    document.body.appendChild(host);
    shadow = host.attachShadow({ mode: "open" });
    // add stylesheet
    shadow.innerHTML = `<link rel="stylesheet" href="${chrome.runtime.getURL("styles.css")}"/>`;
}

/**
 * 
 * @param {string} message 
 * @param {boolean} user TRUE = user message, FALSE = Iris message 
 */
function createMessage(message, user) {
    const existingMessages = Array.from(chatWindow.children);
    const previousPositions = new Map();
    existingMessages.forEach((element) => {
        previousPositions.set(element, element.getBoundingClientRect());
    });

    let messageElement = document.createElement("div");

    messageElement.classList.add("iris-message");

    if (user) {
        messageElement.classList.add("iris-message-right");
        if (currentThinkingUserMessage !== null) {
            removeMessage(currentThinkingUserMessage);
            currentThinkingUserMessage = null;
        }
    } else {
        messageElement.classList.add("iris-message-left");
        if (currentThinkingSystemMessage !== null) {
            removeMessage(currentThinkingSystemMessage);
            currentThinkingSystemMessage = null;
        }
    }

    if (messageHistory.length > 0 && messageHistory[messageHistory.length - 1].user != user) {
        messageElement.style.marginTop = "0.5em";
    } else {
        messageElement.style.marginTop = "0.2em";
    }

    messageElement.textContent = "";
    const words = String(message).trim().split(/\s+/).filter(Boolean);
    let resolveWordsShown;
    const wordsShownPromise = new Promise((resolve) => {
        resolveWordsShown = resolve;
    });
    if (words.length === 0) {
        messageElement.textContent = message;
        resolveWordsShown();
    } else {
        words.forEach((word, index) => {
            const wordSpan = document.createElement("span");
            wordSpan.classList.add("iris-speaking-word");
            if (index > 0) {
                messageElement.appendChild(document.createTextNode(" "));
            }
            wordSpan.textContent = word;
            wordSpan.style.animationDelay = `${index * 80}ms`;
            messageElement.appendChild(wordSpan);

            if (index === words.length - 1) {
                wordSpan.addEventListener("animationend", () => resolveWordsShown(), { once: true });
            }
        });
    }
    chatWindow.appendChild(messageElement);
    const messageId = nextMessageId;
    nextMessageId++;
    const messageObject = {
        id: messageId,
        message: message,
        user: user,
        element: messageElement,
        interval: null,
        userMessage: "",
        wordsShownPromise: wordsShownPromise
    };
    messageHistory.push(messageObject);

    requestAnimationFrame(() => {
        const deltas = new Map();

        existingMessages.forEach((element) => {
            const previous = previousPositions.get(element);
            const next = element.getBoundingClientRect();
            const deltaY = previous.top - next.top;

            if (Math.abs(deltaY) > 0.5) {
                deltas.set(element, deltaY);
                element.style.transition = "transform 0s";
                element.style.transform = `translateY(${deltaY}px)`;
            }
        });

        void chatWindow.offsetHeight;

        requestAnimationFrame(() => {
            deltas.forEach((deltaY, element) => {
                element.style.transition = "transform 320ms ease";
                element.style.transform = "";
            });

            messageElement.classList.add("iris-message-enter");
        });
    });

    scheduleClearMessages();

    return messageObject;
}

async function beginThinking(user) {
    if (user && currentThinkingUserMessage) {
        removeMessage(currentThinkingUserMessage);
    } else if (!user && currentThinkingSystemMessage) {
        removeMessage(currentThinkingSystemMessage);
    }

    const message = createMessage("...", user);
    let num = 1;

    const textContainer = document.createElement("span");
    textContainer.classList.add("iris-speaking-text");
    const dotsContainer = document.createElement("span");
    dotsContainer.classList.add("iris-thinking-dots");
    dotsContainer.textContent = "...";
    message.element.textContent = "";
    message.element.append(textContainer, dotsContainer);
    message.textContainer = textContainer;
    message.dotsContainer = dotsContainer;

    const interval = setInterval(() => {
        dotsContainer.textContent = ".".repeat(num);
        num = num >= 3 ? 1 : num + 1;
    }, 500);

    message.interval = interval;

    if (user) {
        currentThinkingUserMessage = message;
    } else {
        currentThinkingSystemMessage = message;
    }
}

function createChatWindow() {
    chatWindow = document.createElement("div");
    chatWindow.classList.add("iris-chat-window");
    shadow.appendChild(chatWindow);
}

/**
 * Creates the Iris extension on web page
 */
function createIris() {
    const IRIS_HTML = `
<div id="iris-container">
    <div id="iris-orb">
    </div>

    <img src="${chrome.runtime.getURL("icons/eye-open.svg")}" alt="Iris Icon" id="iris-open"/>
    <img src="${chrome.runtime.getURL("icons/eye-close.svg")}" alt="Iris Icon" id="iris-closed"/>
</div>

<svg xmlns="http://www.w3.org/2000/svg" width="0" height="0" style="position:absolute; overflow:hidden">
    <defs>
        <filter id="glass-distortion" x="0%" y="0%" width="100%" height="100%">
            <feTurbulence type="fractalNoise" baseFrequency="0.008 0.008" numOctaves="2" seed="92" result="noise" />
            <feGaussianBlur in="noise" stdDeviation="2" result="blurred" />
            <feDisplacementMap in="SourceGraphic" in2="blurred" scale="77" xChannelSelector="R"
                yChannelSelector="G" />
        </filter>
    </defs>
</svg>
`;
    shadow.innerHTML += IRIS_HTML;

    const container = shadow.getElementById("iris-container");
    const orb = shadow.getElementById("iris-orb");
    container.addEventListener("click", () => {
        chrome.runtime.sendMessage({ type: "WAKE_DETECTED" });

        if (irisTimeout) {
            console.log("test")
            disableIris(true);
        }
    });

    chrome.runtime.onMessage.addListener(async (msg) => {
        console.log(msg);
        if (msg.type === "WAKE_DETECTED") {
            console.log("Wake word detected in content script, activating Iris UI");
            enableIris();
        } else if (msg.type === "KILL") {
            console.log("Kill detected, deactivating Iris UI");
            disableIris();
        } else if (msg.type === "COMMAND_CHUNK") {
            if (currentThinkingUserMessage) {
                setSpeakingText(msg.txt);
            }
            chrome.runtime.sendMessage({ type: "CHUNK_RECEIVED" })
            enableIris();
            scheduleClearMessages();
        } else if (msg.type == "CMD_PROCESS") {
            processCommand(msg.txt);
        } else if (msg.type == "SYSTEM_MESSAGE") {
            /*awaitTTS(msg.message)
                .finally(() => {
                    let message = createMessage(msg.message, false);

                    enableIris();
                    scheduleClearMessages();

                    message.wordsShownPromise.then(() => {
                        setTimeout(() => {
                            chrome.runtime.sendMessage({ type: "WAKE_DETECTED" });
                            beginThinking(true);
                        }, 1000);
                    });
                })
                .catch((error) => console.error("TTS error:", error));*/
            let message = createMessage(msg.message, false);

            enableIris();
            scheduleClearMessages();

            message.wordsShownPromise.then(() => {
                setTimeout(() => {
                    chrome.runtime.sendMessage({ type: "WAKE_DETECTED" });
                    beginThinking(true);
                }, 1000);
            });
        }
    });
}

function processCommand(msg) {
    clearInterval(currentThinkingUserMessage.interval);
    currentThinkingUserMessage.textContainer.textContent = currentThinkingUserMessage.userMessage;
    currentThinkingUserMessage.dotsContainer.remove();
    currentThinkingUserMessage.interval = null;
    currentThinkingUserMessage = null;

    beginThinking(false);
    enableIris();
    scheduleClearMessages();
}

function setSpeakingText(text) {
    if (!currentThinkingUserMessage || text == null) {
        return;
    }

    const message = currentThinkingUserMessage;
    if (!message.textContainer) {
        const textContainer = document.createElement("span");
        textContainer.classList.add("iris-speaking-text");
        const dotsContainer = document.createElement("span");
        dotsContainer.classList.add("iris-thinking-dots");
        dotsContainer.textContent = "...";
        message.element.textContent = "";
        message.element.append(textContainer, dotsContainer);
        message.textContainer = textContainer;
        message.dotsContainer = dotsContainer;
    }

    message.textContainer.textContent = "";

    const words = String(text).trim().split(/\s+/).filter(Boolean);
    if (words.length === 0) {
        message.userMessage = "";
        scheduleClearMessages();
        enableIris();
        return;
    }

    words.forEach((word, index) => {
        const wordSpan = document.createElement("span");
        wordSpan.classList.add("iris-speaking-word");
        if (index > 0) {
            message.textContainer.appendChild(document.createTextNode(" "));
        }
        wordSpan.textContent = word;
        wordSpan.style.animationDelay = `${index * 80}ms`;
        message.textContainer.appendChild(wordSpan);
    });

    message.userMessage = words.join(" ");
    scheduleClearMessages();
    enableIris();
}

function disableIris(sendKillMessage = false) {
    if (irisTimeout) {
        clearTimeout(irisTimeout);
        irisTimeout = null;
    }

    const container = shadow.getElementById("iris-container");
    const orb = shadow.getElementById("iris-orb");
    orb.style.animation = "border-unpulse 0.7s ease-out forwards";
    container.classList.remove("iris-active");


    removeAllMessages();

    if (sendKillMessage) {
        chrome.runtime.sendMessage({ type: "KILL" });
    }
}

function enableIris() {
    if (!irisTimeout) {
        const container = shadow.getElementById("iris-container");
        const orb = shadow.getElementById("iris-orb");

        orb.style.animation = "border-pulse 0.3s ease-out forwards";
        container.classList.add("iris-active");
        setTimeout(() => {
            if (container.classList.contains("iris-active")) {
                orb.style.animation = "border-glow 2s linear infinite";
            }
        }, 300);
        beginThinking(true);
        irisTimeout = setTimeout(() => disableIris(true), 30000);
    } else { // Reset timeout, user is still speaking
        clearTimeout(irisTimeout);
        irisTimeout = setTimeout(() => disableIris(true), 30000);
    }
}

function base64ToBlob(base64, mimeType = "application/octet-stream") {
    const binary = atob(base64); // decode base64
    const len = binary.length;
    const bytes = new Uint8Array(len);

    for (let i = 0; i < len; i++) {
        bytes[i] = binary.charCodeAt(i);
    }

    return new Blob([bytes], { type: mimeType });
}


// TTS Example:
// awaitTTS(msg)
//     .then(() => console.log("TTS playback finished"))
//     .catch((error) => console.error("TTS error:", error));
async function awaitTTS(text) {
    try {
        const response = await fetch(API_BASE_URL + CONFIG.ENDPOINTS.TTS, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ text })
        });

        if (!response.ok) {
            const error = await response.json().catch(() => ({}));
            throw new Error(error.error || `TTS API error: ${response.status}`);
        }

        const data = await response.json();

        if (!data.success) {
            throw new Error(data.error || 'TTS failed');
        }

        /*
         * {
         *     "success": true,
         *     "audio_base64": "base64_encoded_audio...",
         *     "audio_size_bytes": 12345,
         *     "format": "mp3"
         * }
         */
        const audioBase64 = data.audio_base64;
        const audioFormat = data.format || 'mp3';
        const audioBlob = base64ToBlob(audioBase64, `audio/${audioFormat}`);
        const audioUrl = URL.createObjectURL(audioBlob);
        const audio = new Audio(audioUrl);
        audio.play();

        // Clean up the object URL after the audio has finished playing
        audio.addEventListener('ended', () => {
            URL.revokeObjectURL(audioUrl);
        });
    } catch (error) {
        console.error("Error fetching TTS:", error);
    }
}

function fetchConfig() {
    chrome.runtime.sendMessage({ type: "GET_CONFIG" }, (response) => {
        console.log("Config response:", response);
        if (response && response.success) {
            CONFIG = response.config;
            API_BASE_URL = CONFIG.API_BASE;
        } else {
            console.error("Failed to fetch config:", response?.error || "Unknown error");
        }
    });
}

initDom();
fetchConfig();
// Initialize iris thingy on the webpage B)
createIris();
createChatWindow();