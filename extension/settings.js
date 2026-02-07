
document.getElementById("toggle-btn").onclick = async () => {
    document.getElementById("toggle-btn").classList.toggle("toggle-btn-active");
    await chrome.runtime.sendMessage({ type: "TOGGLE_STREAM" });
};
