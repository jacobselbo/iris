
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
