import { fetchPlan, executePlan } from "./api.js";
import { initAuth } from "./auth.js";
import { CONFIG } from "./config.js";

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

chrome.runtime.onMessage.addListener(async (msg, _, responder) => {
  if (msg.type === "WAKE_DETECTED") {
    // Convert back to Blob if needed
    console.log("I'm exploding everywhere");
  } else if (msg.type === "CMD_PROCESS") {
    console.log(msg.txt);
  } else if (msg.type === "GET_CONFIG") {
    responder({ success: true, config: CONFIG });
    console.log("Sent config:", CONFIG);
    return true; // Important to return here to avoid sending multiple responses
  }

  chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
    if (!tabs[0]) return;
    chrome.tabs.sendMessage(tabs[0].id, msg);
  });

  console.log(msg);

  if (msg.type == "CMD_PROCESS") {
    const plan = await fetchPlan(msg.txt);

    console.log("📝 Generated Plan:", plan);

    await executePlan(plan)
  }
});

initAuth().catch((error) => {
  console.error("Error during authentication initialization:", error);
});
