const el = id => document.getElementById(id);

async function load() {
    const d = await chrome.storage.local.get([
        "latestCapture",
        "apiUrl",
        "apiKey",
        "autoSend",
        "lastSync"
    ]);

    el("apiUrl").value = d.apiUrl || "";
    el("apiKey").value = d.apiKey || "";
    el("autoSend").checked = !!d.autoSend;

    const c = d.latestCapture;

    el("status").textContent = c
        ? `Captured ${c.count} visible candidates`
        : "Waiting for game data";

    el("count").textContent = c ? c.count : 0;

    el("sync").textContent = d.lastSync
        ? (d.lastSync.ok
            ? `Last sync: OK (${d.lastSync.at})`
            : `Last sync failed: ${d.lastSync.error || "HTTP error"}`)
        : "Not synced yet";
}

el("save").addEventListener("click", async () => {
    await chrome.storage.local.set({
        apiUrl: el("apiUrl").value.trim(),
        apiKey: el("apiKey").value.trim(),
        autoSend: el("autoSend").checked
    });

    el("sync").textContent = "Settings saved";
});

el("refresh").addEventListener("click", load);

load();