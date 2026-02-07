let shadow;
let chatWindow;
let messageHistory = [];
let nextMessageId = 0;
let clearMessagesTimeout = null;
let currentThinkingUserMessage = null;
let currentThinkingSystemMessage = null;

function removeMessage(message) {
    if (message.interval != null) {
        clearInterval(message.interval);
    }

    message.element.classList.add("iris-message-exit");
    const removeMessage = () => {
        message.element.removeEventListener("transitionend", removeMessage);
        message.element.remove();
    };
    message.element.addEventListener("transitionend", removeMessage, { once: true });
}

function scheduleClearMessages() {
    if (clearMessagesTimeout) {
        clearTimeout(clearMessagesTimeout);
    }

    clearMessagesTimeout = setTimeout(() => {
        const messagesToRemove = messageHistory.slice();
        messageHistory = [];

        messagesToRemove.forEach((entry) => {
            const element = entry.element;
            if (!element || !element.isConnected) {
                return;
            }

            removeMessage(entry);
        });
    }, 5000);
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
        messageElement.classList.add("iris-message-left");
        if (currentThinkingUserMessage !== null) {
            const message = messageHistory[currentThinkingUserMessage];
            removeMessage(message);
            currentThinkingUserMessage = null;
        }
    } else {
        messageElement.classList.add("iris-message-right");
        if (currentThinkingSystemMessage !== null) {
            const message = messageHistory[currentThinkingSystemMessage];
            removeMessage(message);
            currentThinkingSystemMessage = null;
        }
    }

    if (messageHistory.length > 0 && messageHistory[messageHistory.length - 1].user != user) {
        messageElement.style.marginTop = "0.5em";
    } else {
        messageElement.style.marginTop = "0.2em";
    }

    messageElement.textContent = message;
    chatWindow.appendChild(messageElement);
    const messageId = nextMessageId;
    nextMessageId++;
    messageHistory.push({ message, user, element: messageElement, interval: null });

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

    return messageId;
}

async function beginThinking(user) {
    const messageId = createMessage("", user);
    const messageEntry = messageHistory[messageId];

    const interval = setInterval(() => {
        messageEntry.element.textContent += ".";
        if (messageEntry.element.textContent.length > 3) {
            messageEntry.element.textContent = "";
        }
    }, 500);

    messageEntry.interval = interval;

    if (user) {
        currentThinkingUserMessage = messageId;
    } else {
        currentThinkingSystemMessage = messageId;
    }
}

function createChatWindow() {
    chatWindow = document.createElement("div");
    chatWindow.classList.add("iris-chat-window");
    shadow.appendChild(chatWindow);
    
    chrome.runtime.onMessage.addListener(async (msg) => {
        if (msg.type === "USER_MESSAGE") {
            createMessage(msg.message, true);
        } else if (msg.type === "IRIS_MESSAGE") {
            createMessage(msg.message, false);
        } else if (msg.type === "IRIS_THINKING") {
            beginThinking(false);
        }
    });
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
    });

    // const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

    // if (!SpeechRecognition) {
    //     console.error("Your browser does not support the Web Speech API");
    // } else {
    //     const recognition = new SpeechRecognition();
    //     recognition.continuous = true; // Listen continuously
    //     recognition.interimResults = false; // Only return final results

    //     recognition.onstart = () => {
    //         console.log("Listening for keywords...");
    //     };

    //     recognition.onresult = (event) => {
    //         const last = event.results.length - 1;
    //         // Get the latest transcribed text
    //         const command = event.results[last][0].transcript.toLowerCase().trim();

    //         console.log('Heard:', command);

    //         // Check for specific keywords
    //         if (command.includes("hello")) {
    //             console.log("Keyword 'hello' detected! Executing command.");
    //             // Add your action here
    //         }
    //     };

    //     recognition.onerror = (event) => {
    //         console.error("Speech recognition error:", event.error);
    //     };

    //     recognition.onend = () => {
    //         console.log("Listening stopped. Restarting...");
    //         // Optional: automatically restart listening
    //         recognition.start();
    //     };

    //     // Start the speech recognition
    //     recognition.start();
    // }

    chrome.runtime.onMessage.addListener(async (msg) => {
        if (msg.type === "WAKE_DETECTED") {
            console.log("Wake word detected in content script, activating Iris UI");
            await onAwake();
        }
    });
}

async function onAwake() {
    const container = shadow.getElementById("iris-container");
    const orb = shadow.getElementById("iris-orb");
    const active = container.classList.toggle("iris-active");
    if (active) {
        orb.style.animation = "border-pulse 0.3s ease-out forwards";
        setTimeout(() => {
            if (container.classList.contains("iris-active")) {
                orb.style.animation = "border-glow 2s ease-out infinite";
            }
        }, 500);
    } else {
        orb.style.animation = "border-unpulse 0.7s ease-out forwards";
    }

    beginThinking(true);
}

initDom();
// Initialize iris thingy on the webpage B)
createIris();
createChatWindow();