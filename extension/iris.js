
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
    // shadow dom to please avoid global html
    const host = document.createElement("div");
    host.id = "iris-extension-host";
    document.body.appendChild(host);
    const shadow = host.attachShadow({ mode: "open" });

    const IRIS_HTML = `
<link rel="stylesheet" href="${chrome.runtime.getURL("styles.css")}"/>
<div id="iris-container">
    <div id="iris-orb">
    </div>

    <img src="${chrome.runtime.getURL("icons/eye-open.svg")}" alt="Iris Icon" id="iris-open"/>
    <img src="${chrome.runtime.getURL("icons/eye-close.svg")}" alt="Iris Icon" id="iris-closed"/>
</div>
`;
    shadow.innerHTML = IRIS_HTML;
    
    const container = shadow.getElementById("iris-container");
    const orb = shadow.getElementById("iris-orb");
    container.addEventListener("click", () => {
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
    });
}

// Initialize iris thingy on the webpage B)
createIris();
