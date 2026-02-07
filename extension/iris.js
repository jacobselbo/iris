let shadow;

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
`;
    shadow.innerHTML += IRIS_HTML;
    
    const container = shadow.getElementById("iris-container");
    const orb = shadow.getElementById("iris-orb");
    container.addEventListener("click", () => {
        onAwake();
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
}

initDom();
// Initialize iris thingy on the webpage B)
createIris();
