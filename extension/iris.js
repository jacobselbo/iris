let shadow;
let irisTimeout = null;
let chatWindow;
let messageHistory = [];
let nextMessageId = 0;
let clearMessagesTimeout = null;
let currentThinkingUserMessage = null;
let currentThinkingSystemMessage = null;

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

    messageElement.textContent = message;
    chatWindow.appendChild(messageElement);
    const messageId = nextMessageId;
    nextMessageId++;
    const messageObject = { id: messageId, message: message, user: user, element: messageElement, interval: null, userMessage: "" };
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

    // const interval = setInterval(() => {
    //     message.element.textContent += ".";
    //     if (message.element.textContent.length > 3) {
    //         message.element.textContent = ".";
    //     }
    // }, 500);

    // message.interval = interval;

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

    chrome.runtime.onMessage.addListener(async (msg) => {
        console.log(msg);
        if (msg.type === "WAKE_DETECTED") {
            console.log("Wake word detected in content script, activating Iris UI");
            if (!irisTimeout) {
                enableIris();
            } else {
                disableIris();
            }
        } else if (msg.type === "SLEEP_DETECTED") {
            console.log("Sleep word detected in content script, deactivating Iris UI");
            disableIris();
        } else if (msg.type === "COMMAND_CHUNK") {
            if (currentThinkingUserMessage)
                currentThinkingUserMessage.element.textContent = msg.txt;
        } else if (msg.type === "APPEND_SPEAKING") {
            appendSpeaking(msg.message);
        } else if (msg.type === "SPEAKING_FINISHED") {
            currentThinkingUserMessage = null;
            enableIris();
            scheduleClearMessages();
        }
    });
}

function appendSpeaking(appendMessage) {
    if (!currentThinkingUserMessage || !appendMessage) {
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

    const words = appendMessage.trim().split(/\s+/).filter(Boolean);
    if (words.length === 0) {
        return;
    }

    const needsSpace = message.userMessage.length > 0 && !message.userMessage.endsWith(" ");

    words.forEach((word, index) => {
        const wordSpan = document.createElement("span");
        wordSpan.classList.add("iris-speaking-word");
        const needsLeadingSpace = index === 0 ? needsSpace : true;
        if (needsLeadingSpace) {
            message.textContainer.appendChild(document.createTextNode(" "));
        }
        wordSpan.textContent = word;
        wordSpan.style.animationDelay = `${index * 80}ms`;
        message.textContainer.appendChild(wordSpan);
    });

    message.userMessage = `${message.userMessage}${needsSpace ? " " : ""}${words.join(" ")}`;
    scheduleClearMessages();
    enableIris();
}

function disableIris() {
    if (irisTimeout) {
        clearTimeout(irisTimeout);
        irisTimeout = null;
    }

    const container = shadow.getElementById("iris-container");
    const orb = shadow.getElementById("iris-orb");
    orb.style.animation = "border-unpulse 0.7s ease-out forwards";
    container.classList.remove("iris-active");

    if (currentThinkingUserMessage) {
        removeMessage(currentThinkingUserMessage);
        currentThinkingUserMessage = null;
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
        irisTimeout = setTimeout(disableIris, 5000);

        setInterval(() => {
            appendSpeaking(" hello im jacob selbo")
        }, 3000);
    } else { // Reset timeout, user is still speaking
        clearTimeout(irisTimeout);
        irisTimeout = setTimeout(disableIris, 5000);
    }
}

initDom();
// Initialize iris thingy on the webpage B)
createIris();
createChatWindow();