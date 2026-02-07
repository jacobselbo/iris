
document.getElementById("toggle-btn").onclick = async () => {
    await chrome.runtime.sendMessage({ type: "TOGGLE_STREAM" });
};
