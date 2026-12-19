console.log("Aviator Collector Started");

let lastSnapshot = "";

async function captureMultipliers() {
    const elements = document.querySelectorAll(".payout");

    const multipliers = [...elements]
        .map(el => el.textContent.trim())
        .filter(value => /^\d+(\.\d+)?x$/i.test(value));

    if (multipliers.length === 0) return;

    const snapshot = JSON.stringify(multipliers);

    if (snapshot === lastSnapshot) return;

    lastSnapshot = snapshot;

    const capturedAt = new Date().toISOString();

    const data = {
        values: multipliers,
        count: multipliers.length,
        capturedAt
    };

    // Save locally
    await chrome.storage.local.set({
        latestCapture: data
    });

    console.log("Saved multiplier snapshot:", multipliers.length);

    // Send snapshot to background service worker
    chrome.runtime.sendMessage({
        action: "SYNC_SNAPSHOT",
        data: data
    }, response => {
        if (chrome.runtime.lastError) {
            console.error(
                "Extension communication error:",
                chrome.runtime.lastError.message
            );
            return;
        }

        console.log("Backend sync response:", response);
    });
}

let timer;

const observer = new MutationObserver(() => {
    clearTimeout(timer);
    timer = setTimeout(captureMultipliers, 500);
});

observer.observe(document.body, {
    childList: true,
    subtree: true,
    characterData: true
});

captureMultipliers();