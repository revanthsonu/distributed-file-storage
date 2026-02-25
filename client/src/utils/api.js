const API_BASE = 'http://localhost:3002/api';

// Check if we're in static mode (Vercel) or live mode (backend running)
let isStaticMode = false;

async function checkMode() {
    try {
        const res = await fetch(`${API_BASE}/health`, { signal: AbortSignal.timeout(1000) });
        if (res.ok) {
            isStaticMode = false;
            return;
        }
    } catch (e) { }
    isStaticMode = true;
}

// Initialize on load
checkMode();

async function fetchApi(endpoint, options = {}) {
    if (isStaticMode) {
        try {
            const staticPath = `/data${endpoint.replace(/\?.*$/, '')}.json`;
            const res = await fetch(staticPath);
            if (res.ok) return res.json();
        } catch (e) { }
        return { error: 'Static data not available' };
    }

    try {
        const res = await fetch(`${API_BASE}${endpoint}`, {
            headers: { 'Content-Type': 'application/json' },
            ...options,
        });
        return res.json();
    } catch (e) {
        return { error: e.message };
    }
}

// ── API Methods ──

export async function getClusterHealth() {
    return fetchApi('/cluster/health');
}

export async function getFiles() {
    return fetchApi('/files');
}

export async function getFileDetail(id) {
    return fetchApi(`/files/${id}`);
}

export async function uploadFile(data) {
    return fetchApi('/files/upload', {
        method: 'POST',
        body: JSON.stringify(data),
    });
}

export async function deleteFile(id) {
    return fetchApi(`/files/${id}`, { method: 'DELETE' });
}

export async function downloadFile(id) {
    return fetchApi(`/files/${id}/download`);
}

export async function getNodes() {
    return fetchApi('/nodes');
}

export async function killNode(id) {
    return fetchApi(`/nodes/${id}/kill`, { method: 'POST' });
}

export async function restartNode(id) {
    return fetchApi(`/nodes/${id}/restart`, { method: 'POST' });
}

export async function getRingData() {
    return fetchApi('/nodes/ring');
}

export async function getOperations(limit = 50) {
    return fetchApi(`/cluster/operations?limit=${limit}`);
}

export async function triggerRebalance() {
    return fetchApi('/cluster/rebalance', { method: 'POST' });
}

export async function getLeaderInfo() {
    return fetchApi('/cluster/leader');
}
