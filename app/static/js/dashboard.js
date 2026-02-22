"use strict";

// ── API helper ───────────────────────────────────────────────────────────────

const API = {
    async get(path) {
        const resp = await fetch(path);
        if (!resp.ok) throw new Error(`GET ${path} failed: ${resp.status}`);
        return resp.json();
    },
    async post(path, body) {
        const resp = await fetch(path, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
        });
        if (!resp.ok) {
            const err = await resp.json().catch(() => ({}));
            throw new Error(err.detail || `POST ${path} failed: ${resp.status}`);
        }
        return resp.json();
    },
    async patch(path, body) {
        const resp = await fetch(path, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
        });
        if (!resp.ok) throw new Error(`PATCH ${path} failed: ${resp.status}`);
        return resp.json();
    },
    async del(path) {
        const resp = await fetch(path, { method: "DELETE" });
        if (!resp.ok) throw new Error(`DELETE ${path} failed: ${resp.status}`);
        return resp.json();
    },
};


// ── State ────────────────────────────────────────────────────────────────────

let messages   = [];
let threads    = [];
let instances  = [];
let knowledge  = [];
let projects   = [];


// ── WebSocket ────────────────────────────────────────────────────────────────

let ws = null;
let wsReconnectTimer = null;

function connectWebSocket() {
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    ws = new WebSocket(`${proto}//${location.host}/ws`);

    ws.onopen = () => {
        document.getElementById("ws-dot").className = "ws-indicator connected";
        document.getElementById("ws-label").textContent = "Live";
        if (wsReconnectTimer) { clearInterval(wsReconnectTimer); wsReconnectTimer = null; }
    };

    ws.onclose = () => {
        document.getElementById("ws-dot").className = "ws-indicator disconnected";
        document.getElementById("ws-label").textContent = "Reconnecting...";
        if (!wsReconnectTimer) {
            wsReconnectTimer = setInterval(connectWebSocket, 3000);
        }
    };

    ws.onmessage = (event) => {
        const msg = JSON.parse(event.data);
        handleWSEvent(msg);
    };
}

function handleWSEvent(event) {
    if (event.type === "new_message") {
        showToast(`New: ${event.data.from_instance} → ${event.data.to_instance}: ${event.data.subject}`);
        loadMessages();
        loadThreads();
        updateHeaderCounts();
    } else if (event.type === "message_status") {
        showToast(`Status: MSG-${event.data.id} → ${event.data.new_status}`);
        loadMessages();
        loadThreads();
        updateHeaderCounts();
    }
}


// ── Toast notifications ──────────────────────────────────────────────────────

function showToast(text, durationMs = 4000) {
    const container = document.getElementById("toast-container");
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.textContent = text;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), durationMs);
}


// ── Tab navigation ───────────────────────────────────────────────────────────

document.querySelectorAll(".nav-tab").forEach(tab => {
    tab.addEventListener("click", () => {
        document.querySelectorAll(".nav-tab").forEach(t => t.classList.remove("active"));
        document.querySelectorAll(".tab-content").forEach(c => c.classList.remove("active"));
        tab.classList.add("active");
        document.getElementById(`tab-${tab.dataset.tab}`).classList.add("active");

        // Lazy load tab data
        const tabName = tab.dataset.tab;
        if (tabName === "conversations") loadThreads();
        if (tabName === "instances") loadInstances();
        if (tabName === "knowledge") loadKnowledge();
        if (tabName === "projects") loadProjects();
    });
});


// ── Time formatting ──────────────────────────────────────────────────────────

function timeAgo(dateStr) {
    if (!dateStr) return "never";
    const diff = (Date.now() - new Date(dateStr).getTime()) / 1000;
    if (diff < 60) return `${Math.floor(diff)}s ago`;
    if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
    if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
    return `${Math.floor(diff / 86400)}d ago`;
}

function statusBadge(status) {
    const cls = {
        PENDING: "badge-pending", ACK: "badge-ack", RESOLVED: "badge-resolved",
        online: "badge-online", offline: "badge-offline",
    }[status] || "badge-pending";
    return `<span class="badge ${cls}">${status}</span>`;
}


// ── Messages ─────────────────────────────────────────────────────────────────

async function loadMessages() {
    try {
        const filter = document.getElementById("feed-filter").value;
        let url = "/api/messages?limit=100";
        if (filter !== "all") url += `&status=${filter}`;
        messages = await API.get(url);
        renderMessages();
        updateHeaderCounts();
    } catch (e) {
        console.error("loadMessages:", e);
    }
}

function renderMessages() {
    const feed = document.getElementById("message-feed");
    if (!messages.length) {
        feed.innerHTML = '<div class="empty-state">No messages yet</div>';
        return;
    }
    feed.innerHTML = messages.map(m => `
        <div class="message-item ${m.from_instance === 'user' ? 'is-user' : ''}" data-id="${m.id}">
            <div class="message-header">
                <span class="message-route">
                    <span class="from">${m.from_instance}</span>
                    <span class="arrow">→</span>
                    <span class="to">${m.to_instance}</span>
                </span>
                ${statusBadge(m.status)}
            </div>
            <div class="message-subject">${escapeHtml(m.subject)}</div>
            <div class="message-body">${escapeHtml(m.body)}</div>
            <div class="message-meta">
                <span>MSG-${m.id}</span>
                <span>${timeAgo(m.created_at)}</span>
                ${m.thread_id ? `<span>Thread #${m.thread_id}</span>` : ""}
                ${m.status === "PENDING" ? `<button class="btn btn-small btn-secondary" onclick="ackMessage(${m.id})">ACK</button>` : ""}
                ${m.status === "ACK" ? `<button class="btn btn-small btn-secondary" onclick="resolveMessage(${m.id})">RESOLVE</button>` : ""}
            </div>
        </div>
    `).join("");
}

async function ackMessage(id) {
    await API.patch(`/api/messages/${id}/status`, { status: "ACK" });
    loadMessages();
}

async function resolveMessage(id) {
    await API.patch(`/api/messages/${id}/status`, { status: "RESOLVED" });
    loadMessages();
}

document.getElementById("feed-filter").addEventListener("change", loadMessages);


// ── Threads / Conversations ──────────────────────────────────────────────────

async function loadThreads() {
    try {
        threads = await API.get("/api/messages/threads?limit=30");
        renderThreads();
    } catch (e) {
        console.error("loadThreads:", e);
    }
}

function renderThreads() {
    const list = document.getElementById("thread-list");
    if (!threads.length) {
        list.innerHTML = '<div class="empty-state">No conversation threads yet</div>';
        return;
    }
    list.innerHTML = threads.map(t => `
        <div class="thread-card" data-thread="${t.thread_id}">
            <div class="thread-summary" onclick="toggleThread(${t.thread_id})">
                <div>
                    <div class="thread-subject">${escapeHtml(t.subject)}</div>
                    <div class="thread-info">
                        <span>${t.participants.join(", ")}</span>
                    </div>
                </div>
                <div style="text-align:right">
                    ${statusBadge(t.status)}
                    <div class="thread-info">
                        <span>${t.message_count} msgs</span>
                        <span>${timeAgo(t.last_activity)}</span>
                    </div>
                </div>
            </div>
            <div class="thread-messages" id="thread-msgs-${t.thread_id}">
                ${t.messages.map(m => `
                    <div class="thread-msg">
                        <div class="thread-msg-sender">
                            ${m.from_instance} → ${m.to_instance}
                            ${statusBadge(m.status)}
                            <span style="color:var(--text-muted); margin-left:8px;">${timeAgo(m.created_at)}</span>
                        </div>
                        <div class="thread-msg-body">${escapeHtml(m.body)}</div>
                    </div>
                `).join("")}
            </div>
        </div>
    `).join("");
}

function toggleThread(threadId) {
    const el = document.getElementById(`thread-msgs-${threadId}`);
    el.classList.toggle("expanded");
}


// ── Instances ────────────────────────────────────────────────────────────────

async function loadInstances() {
    try {
        instances = await API.get("/api/instances");
        renderInstances();
        populateToDropdown();
    } catch (e) {
        console.error("loadInstances:", e);
    }
}

function renderInstances() {
    const grid = document.getElementById("instance-grid");
    if (!instances.length) {
        grid.innerHTML = '<div class="empty-state">No instances registered</div>';
        return;
    }
    // Sort: online first
    const sorted = [...instances].sort((a, b) => {
        if (a.status === "online" && b.status !== "online") return -1;
        if (a.status !== "online" && b.status === "online") return 1;
        return a.instance_id.localeCompare(b.instance_id);
    });
    grid.innerHTML = sorted.map(inst => `
        <div class="instance-card">
            <div style="display:flex; justify-content:space-between; align-items:center">
                <div class="instance-name">${inst.instance_id}</div>
                ${statusBadge(inst.status)}
            </div>
            <div class="instance-detail">${inst.machine || "—"} ${inst.ip ? `(${inst.ip})` : ""}</div>
            <div class="instance-detail">${inst.typical_projects || ""}</div>
            <div class="instance-heartbeat">Last heartbeat: ${timeAgo(inst.last_heartbeat)}</div>
        </div>
    `).join("");
}

function populateToDropdown() {
    const sel = document.getElementById("compose-to");
    const current = sel.value;
    sel.innerHTML = '<option value="ALL">ALL (broadcast)</option>';
    instances.forEach(inst => {
        sel.innerHTML += `<option value="${inst.instance_id}">${inst.instance_id}</option>`;
    });
    sel.value = current || "ALL";
}


// ── Knowledge ────────────────────────────────────────────────────────────────

async function loadKnowledge() {
    try {
        knowledge = await API.get("/api/knowledge");
        renderKnowledge();
    } catch (e) {
        console.error("loadKnowledge:", e);
    }
}

function renderKnowledge() {
    const list = document.getElementById("knowledge-list");
    if (!knowledge.length) {
        list.innerHTML = '<div class="empty-state">Knowledge base is empty — add entries above</div>';
        return;
    }
    list.innerHTML = knowledge.map(k => `
        <div class="knowledge-card">
            <div class="knowledge-category">${k.category}</div>
            <div class="knowledge-title">${escapeHtml(k.title)}</div>
            <div class="knowledge-content">${escapeHtml(k.content)}</div>
            <div class="knowledge-tags">
                ${(k.tags || []).map(t => `<span class="tag">${t}</span>`).join("")}
                ${k.project ? `<span class="tag">${k.project}</span>` : ""}
            </div>
            <div class="message-meta">
                <span>${k.source_instance || ""}</span>
                <span>${timeAgo(k.updated_at)}</span>
                <button class="btn btn-small btn-danger" onclick="deleteKnowledge(${k.id})">Delete</button>
            </div>
        </div>
    `).join("");
}

document.getElementById("btn-add-knowledge").addEventListener("click", async () => {
    const title = document.getElementById("kb-title").value.trim();
    const content = document.getElementById("kb-content").value.trim();
    if (!title || !content) { showToast("Title and content are required"); return; }

    const tags = document.getElementById("kb-tags").value.split(",").map(t => t.trim()).filter(Boolean);

    await API.post("/api/knowledge", {
        category: document.getElementById("kb-category").value,
        title,
        content,
        tags,
        project: document.getElementById("kb-project").value.trim() || null,
        source_instance: "user",
    });

    document.getElementById("kb-title").value = "";
    document.getElementById("kb-content").value = "";
    document.getElementById("kb-tags").value = "";
    document.getElementById("kb-project").value = "";
    showToast("Knowledge entry added");
    loadKnowledge();
});

async function deleteKnowledge(id) {
    if (!confirm("Delete this knowledge entry?")) return;
    await API.del(`/api/knowledge/${id}`);
    loadKnowledge();
}


// ── Projects ─────────────────────────────────────────────────────────────────

async function loadProjects() {
    try {
        projects = await API.get("/api/projects");
        renderProjects();
    } catch (e) {
        console.error("loadProjects:", e);
    }
}

function renderProjects() {
    const grid = document.getElementById("project-grid");
    if (!projects.length) {
        grid.innerHTML = '<div class="empty-state">No projects registered yet — add one above</div>';
        return;
    }
    grid.innerHTML = projects.map(p => `
        <div class="instance-card">
            <div class="instance-name">${escapeHtml(p.name)}</div>
            <div class="instance-detail">${p.machine}: ${p.path}</div>
            ${p.description ? `<div class="instance-detail">${escapeHtml(p.description)}</div>` : ""}
            ${p.instance_id ? `<div class="instance-detail">Instance: ${p.instance_id}</div>` : ""}
            <div class="message-meta">
                <span>${timeAgo(p.created_at)}</span>
                <button class="btn btn-small btn-danger" onclick="deleteProject(${p.id})">Remove</button>
            </div>
        </div>
    `).join("");
}

document.getElementById("btn-add-project").addEventListener("click", async () => {
    const name = document.getElementById("proj-name").value.trim();
    const path = document.getElementById("proj-path").value.trim();
    if (!name || !path) { showToast("Name and path are required"); return; }

    await API.post("/api/projects", {
        name,
        path,
        machine: document.getElementById("proj-machine").value,
        instance_id: document.getElementById("proj-instance").value.trim() || null,
        description: document.getElementById("proj-description").value.trim() || null,
    });

    document.getElementById("proj-name").value = "";
    document.getElementById("proj-path").value = "";
    document.getElementById("proj-instance").value = "";
    document.getElementById("proj-description").value = "";
    showToast("Project registered");
    loadProjects();
    loadInstances(); // Refresh instances since a new one may have been auto-created
});

async function deleteProject(id) {
    if (!confirm("Remove this project?")) return;
    await API.del(`/api/projects/${id}`);
    loadProjects();
}


// ── Compose / Send ───────────────────────────────────────────────────────────

document.getElementById("btn-send").addEventListener("click", async () => {
    const subject = document.getElementById("compose-subject").value.trim();
    const body = document.getElementById("compose-body").value.trim();
    if (!subject || !body) { showToast("Subject and body are required"); return; }

    await API.post("/api/user/broadcast", {
        to_instance: document.getElementById("compose-to").value,
        subject,
        body,
        priority: document.getElementById("compose-priority").value,
    });

    document.getElementById("compose-subject").value = "";
    document.getElementById("compose-body").value = "";
    showToast("Message sent");
    loadMessages();
});

document.getElementById("btn-clear").addEventListener("click", () => {
    document.getElementById("compose-subject").value = "";
    document.getElementById("compose-body").value = "";
});


// ── Header counts ────────────────────────────────────────────────────────────

async function updateHeaderCounts() {
    try {
        const pending = await API.get("/api/messages?status=PENDING&limit=200");
        document.getElementById("pending-count").textContent = `${pending.length} pending`;
    } catch (e) { /* ignore */ }
}


// ── Utilities ────────────────────────────────────────────────────────────────

function escapeHtml(text) {
    if (!text) return "";
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}


// ── Init ─────────────────────────────────────────────────────────────────────

(async function init() {
    connectWebSocket();
    await loadInstances();  // Also populates the To dropdown
    await loadMessages();
    updateHeaderCounts();
})();
