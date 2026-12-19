console.log("Aviator Collector Background Started");

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.action !== "SYNC_SNAPSHOT") {
        return;
    }

    syncSnapshot(message.data)
        .then(result => sendResponse(result))
        .catch(error => {
            console.error("Snapshot sync error:", error);
            sendResponse({
                ok: false,
                error: error.message
            });
        });

    return true;
});

async function syncSnapshot(data) {
    const settings = await chrome.storage.local.get([
        "apiUrl",
        "apiKey",
        "autoSend"
    ]);

    if (!settings.autoSend) {
        return { ok: false, error: "Auto Send is disabled" };
    }

    if (!settings.apiUrl || !settings.apiKey) {
        throw new Error("Backend URL or API Key is missing");
    }

    const baseUrl = settings.apiUrl.trim().replace(/\/+$/, "");
    const endpoint = `${baseUrl}/api/extension/snapshot`;

    const response = await fetch(endpoint, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "x-extension-key": settings.apiKey
        },
        body: JSON.stringify({
            values: data.values,
            captured_at: data.capturedAt
        })
    });

    const result = await response.json();

    if (!response.ok) {
        throw new Error(result.detail || `HTTP ${response.status}`);
    }

    await chrome.storage.local.set({
        lastSync: {
            ok: true,
            at: new Date().toISOString(),
            accepted: result.accepted
        }
    });

    console.log("Backend sync successful:", result);

    return { ok: true, result };
}