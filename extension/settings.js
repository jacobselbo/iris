
document.getElementById("start-btn").onclick = async () => {
  await chrome.runtime.sendMessage({ type: "START_LISTENING" });
};
