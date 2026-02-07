const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

if (!SpeechRecognition) {
    console.error("SpeechRecognition not supported");
} else {
    const recognition = new SpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = false;

    recognition.onstart = () => {
        console.log("🎙️ Offscreen listening...");
    };

    recognition.onresult = (event) => {
        const last = event.results.length - 1;
        const command = event.results[last][0].transcript
        .toLowerCase()
        .trim();

        chrome.runtime.sendMessage({
            type: "VOICE_COMMAND",
            command
        });
    };

    recognition.onerror = (e) => {
        console.error("Speech error:", e.error);
    };

    recognition.onend = () => {
        recognition.start(); // keep alive
    };

    chrome.runtime.onMessage.addListener((msg) => {
        if (msg.type === "START_LISTENING") {
            recognition.start();
        }
    });
}
