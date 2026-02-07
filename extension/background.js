import { initAuth } from "./auth.js";

async function createOffscreen() {
  const existing = await chrome.offscreen.hasDocument();
  if (existing) return;

  await chrome.offscreen.createDocument({
    url: "offscreen.html",
    reasons: ["USER_MEDIA"],
    justification: "Voice command recognition"
  });
}

chrome.runtime.onInstalled.addListener(() => {
  createOffscreen();
});

chrome.runtime.onMessage.addListener(async (msg) => {
  if (msg.type === "WAKE_DETECTED") {
    // Convert back to Blob if needed
    console.log("I'm exploding everywhere");
  } else if (msg.type === "CMD_PROCESS") {
    console.log(msg.txt);
  }


  chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
    if (!tabs[0]) return;
    chrome.tabs.sendMessage(tabs[0].id, msg);
  });
});

initAuth().catch((error) => {
  console.error("Error during authentication initialization:", error);
});
