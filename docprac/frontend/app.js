// Mini-LLM Studio Frontend Logic
const API_BASE = window.location.origin;

let token = localStorage.getItem("token") || null;
let username = localStorage.getItem("username") || null;
let currentConversationId = null;
let activeTab = "chat-panel";
let isRegistering = false;
let trainingPollInterval = null;
let monitoringInterval = null;
let activeJobId = null;

// DOM Elements
const authOverlay = document.getElementById("auth-overlay");
const authTitle = document.getElementById("auth-title");
const authSubtitle = document.getElementById("auth-subtitle");
const authSubmitBtn = document.getElementById("auth-submit-btn");
const authToggleLink = document.getElementById("auth-toggle");
const usernameInput = document.getElementById("username");
const passwordInput = document.getElementById("password");
const userDisplay = document.getElementById("user-display");
const chatBox = document.getElementById("chat-box");
const chatInput = document.getElementById("chat-input-field");
const typingIndicator = document.getElementById("typing-indicator");
const convList = document.getElementById("conv-list");
const modelSelect = document.getElementById("model-select");

// Event Listeners on Load
document.addEventListener("DOMContentLoaded", () => {
    // Setup login events
    authSubmitBtn.addEventListener("click", handleAuth);
    authToggleLink.addEventListener("click", toggleAuthMode);
    
    // Check if token exists
    if (token) {
        completeLoginFlow();
    } else {
        showAuthOverlay(true);
    }
});

// --- Auth Section ---

function showAuthOverlay(show) {
    if (show) {
        authOverlay.style.display = "flex";
        authOverlay.style.opacity = "1";
    } else {
        authOverlay.style.opacity = "0";
        setTimeout(() => {
            authOverlay.style.display = "none";
        }, 500);
    }
}

function toggleAuthMode() {
    isRegistering = !isRegistering;
    if (isRegistering) {
        authTitle.innerText = "Create Account";
        authSubtitle.innerText = "Sign up to start fine-tuning and running your own mini models";
        authSubmitBtn.innerText = "Register";
        authToggleLink.innerText = "Already have an account? Sign in here";
    } else {
        authTitle.innerText = "Welcome to Mini-LLM";
        authSubtitle.innerText = "Sign in to start chatting and monitoring metrics";
        authSubmitBtn.innerText = "Sign In";
        authToggleLink.innerText = "Need an account? Register here";
    }
}

async function handleAuth() {
    const userVal = usernameInput.value.trim();
    const passVal = passwordInput.value;
    
    if (!userVal || !passVal) {
        showToast("Please fill in all fields.");
        return;
    }
    
    const endpoint = isRegistering ? "/api/auth/register" : "/api/auth/login";
    
    try {
        const res = await fetch(`${API_BASE}${endpoint}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username: userVal, password: passVal })
        });
        
        const data = await res.json();
        
        if (!res.ok) {
            showToast(data.detail || "Authentication failed");
            return;
        }
        
        if (isRegistering) {
            showToast("Registration successful! Logging you in...");
            isRegistering = false;
            // Proceed to login
            const loginRes = await fetch(`${API_BASE}/api/auth/login`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ username: userVal, password: passVal })
            });
            const loginData = await loginRes.json();
            token = loginData.access_token;
            username = loginData.username;
        } else {
            token = data.access_token;
            username = data.username;
        }
        
        // Save to Storage
        localStorage.setItem("token", token);
        localStorage.setItem("username", username);
        
        showToast("Access Granted");
        completeLoginFlow();
        
    } catch (err) {
        console.error(err);
        showToast("Server connection error.");
    }
}

function completeLoginFlow() {
    showAuthOverlay(false);
    userDisplay.innerText = username;
    
    // Clear forms
    usernameInput.value = "";
    passwordInput.value = "";
    
    // Load dashboard elements
    listConversations();
    listModels();
    startMonitoring();
    updateTokenizationDisplay();
}

function logout() {
    localStorage.removeItem("token");
    localStorage.removeItem("username");
    token = null;
    username = null;
    currentConversationId = null;
    
    // Stop intervals
    if (monitoringInterval) clearInterval(monitoringInterval);
    if (trainingPollInterval) clearInterval(trainingPollInterval);
    
    userDisplay.innerText = "Not Logged In";
    convList.innerHTML = "";
    chatBox.innerHTML = `
        <div class="message assistant">
            Welcome! Select or create a conversation, configure your model parameters on the right, and start chatting.
        </div>
    `;
    
    showAuthOverlay(true);
}

// --- Navigation Section ---

function switchTab(tabId) {
    activeTab = tabId;
    
    // Update Tab buttons
    document.querySelectorAll(".nav-tabs .tab-btn").forEach(btn => {
        btn.classList.remove("active");
    });
    
    // Find matching button
    const tabIndex = tabId === "chat-panel" ? 0 : tabId === "training-panel" ? 1 : 2;
    document.querySelectorAll(".nav-tabs .tab-btn")[tabIndex].classList.add("active");
    
    // Update display panel
    document.querySelectorAll(".panel-content .tab-panel").forEach(panel => {
        panel.classList.remove("active");
    });
    document.getElementById(tabId).classList.add("active");
}

// --- Chat Playground Section ---

async function listConversations() {
    try {
        const res = await fetch(`${API_BASE}/api/conversations`, {
            headers: { "Authorization": `Bearer ${token}` }
        });
        const data = await res.json();
        
        convList.innerHTML = "";
        
        data.forEach(c => {
            const activeClass = c.id === currentConversationId ? "active" : "";
            const item = document.createElement("div");
            item.className = `conversation-item ${activeClass}`;
            item.setAttribute("onclick", `selectConversation(${c.id})`);
            item.innerHTML = `
                <span class="conv-title">💬 ${c.title}</span>
                <button class="delete-conv-btn" onclick="deleteConversation(${c.id}, event)">🗑️</button>
            `;
            convList.appendChild(item);
        });
    } catch (err) {
        console.error("Failed to load conversations", err);
    }
}

async function createNewChat() {
    try {
        const dateStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        const res = await fetch(`${API_BASE}/api/conversations`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${token}`
            },
            body: JSON.stringify({ title: `Chat at ${dateStr}` })
        });
        const data = await res.json();
        currentConversationId = data.conversation_id;
        
        // Reset chat screen
        chatBox.innerHTML = `
            <div class="message assistant">
                Hello! How can I help you today?
            </div>
        `;
        
        listConversations();
    } catch (err) {
        console.error("Failed to create chat", err);
    }
}

async function selectConversation(convId) {
    currentConversationId = convId;
    listConversations(); // refresh highlight
    
    try {
        const res = await fetch(`${API_BASE}/api/conversations/${convId}/messages`, {
            headers: { "Authorization": `Bearer ${token}` }
        });
        const data = await res.json();
        
        chatBox.innerHTML = "";
        
        if (data.length === 0) {
            chatBox.innerHTML = `
                <div class="message assistant">
                    Conversation loaded. Type a prompt below to begin.
                </div>
            `;
        } else {
            data.forEach(m => {
                printMessage(m.role, m.content);
            });
        }
        
        scrollToBottom();
    } catch (err) {
        console.error("Failed to load messages", err);
    }
}

async function deleteConversation(convId, event) {
    event.stopPropagation(); // Prevent choosing this chat when deleting it
    if (!confirm("Are you sure you want to delete this chat session?")) return;
    
    try {
        const res = await fetch(`${API_BASE}/api/conversations/${convId}`, {
            method: "DELETE",
            headers: { "Authorization": `Bearer ${token}` }
        });
        
        if (res.ok) {
            if (currentConversationId === convId) {
                currentConversationId = null;
                chatBox.innerHTML = `
                    <div class="message assistant">
                        Conversation deleted. Select another or create a new session.
                    </div>
                `;
            }
            listConversations();
        }
    } catch (err) {
        console.error("Failed to delete", err);
    }
}

function printMessage(sender, content) {
    const bubble = document.createElement("div");
    bubble.className = `message ${sender}`;
    bubble.innerHTML = formatMessageMarkdown(content);
    chatBox.appendChild(bubble);
    scrollToBottom();
    return bubble;
}

function formatMessageMarkdown(text) {
    // Simple markdown format converter (for ticks, code tags, newlines)
    let formatted = text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
        
    // Format `code` tags
    formatted = formatted.replace(/`([^`]+)`/g, "<code>$1</code>");
    
    // Format paragraphs/newlines
    formatted = formatted.replace(/\n/g, "<br>");
    
    return formatted;
}

async function handleChatSubmit(event) {
    event.preventDefault();
    const prompt = chatInput.value.trim();
    if (!prompt) return;
    
    if (!currentConversationId) {
        showToast("Please select or create a conversation first!");
        return;
    }
    
    // Clear field
    chatInput.value = "";
    
    // Print User Prompt
    printMessage("user", prompt);
    
    // Show typing bubble
    typingIndicator.style.display = "flex";
    scrollToBottom();
    
    // Read parameters
    const temperature = parseFloat(document.getElementById("param-temp").value);
    const max_tokens = parseInt(document.getElementById("param-max").value);
    const top_k = parseInt(document.getElementById("param-k").value);
    const top_p = parseFloat(document.getElementById("param-p").value);
    const use_lora = document.getElementById("use-lora-checkbox").checked;
    const stream = document.getElementById("stream-checkbox").checked;
    
    const requestPayload = {
        prompt: prompt,
        conversation_id: currentConversationId,
        temperature: temperature,
        max_tokens: max_tokens,
        top_k: top_k,
        top_p: top_p,
        use_lora: use_lora,
        stream: stream
    };
    
    try {
        if (stream) {
            // Streaming mode: use Fetch ReadableStream
            const response = await fetch(`${API_BASE}/api/chat`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Authorization": `Bearer ${token}`
                },
                body: JSON.stringify(requestPayload)
            });
            
            if (!response.ok) {
                typingIndicator.style.display = "none";
                printMessage("assistant", "Error: Failed to fetch model response.");
                return;
            }
            
            // Hide typing bubble as stream begins
            typingIndicator.style.display = "none";
            
            // Create an empty message container for streaming
            const messageBubble = printMessage("assistant", "");
            let fullText = "";
            
            const reader = response.body.getReader();
            const decoder = new TextDecoder("utf-8");
            let buffer = "";
            
            while (true) {
                const { value, done } = await reader.read();
                if (done) break;
                
                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split("\n");
                
                // Save last incomplete line back into buffer
                buffer = lines.pop();
                
                for (const line of lines) {
                    const cleanedLine = line.trim();
                    if (!cleanedLine) continue;
                    
                    if (cleanedLine === "data: [DONE]") {
                        break;
                    }
                    
                    if (cleanedLine.startsWith("data: ")) {
                        try {
                            const parsed = JSON.parse(cleanedLine.substring(6));
                            if (parsed.token) {
                                fullText += parsed.token;
                                messageBubble.innerHTML = formatMessageMarkdown(fullText);
                                scrollToBottom();
                            } else if (parsed.error) {
                                fullText += ` [Error: ${parsed.error}]`;
                                messageBubble.innerHTML = formatMessageMarkdown(fullText);
                            }
                        } catch (e) {
                            console.error("JSON parse error on stream", e);
                        }
                    }
                }
            }
            
        } else {
            // Sync mode
            const res = await fetch(`${API_BASE}/api/chat`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Authorization": `Bearer ${token}`
                },
                body: JSON.stringify(requestPayload)
            });
            const data = await res.json();
            
            typingIndicator.style.display = "none";
            
            if (!res.ok) {
                printMessage("assistant", `Error: ${data.detail || "Server error"}`);
                return;
            }
            
            printMessage("assistant", data.response);
        }
    } catch (err) {
        typingIndicator.style.display = "none";
        printMessage("assistant", `Connection failure: ${err.message}`);
    }
}

// --- Training / Fine-tuning Studio ---

function triggerFileInput() {
    document.getElementById("dataset-file-input").click();
}

async function handleDatasetUpload(event) {
    const file = event.target.files[0];
    if (!file) return;
    
    document.getElementById("upload-status").innerText = `Uploading ${file.name}...`;
    
    const formData = new FormData();
    formData.append("file", file);
    
    try {
        const res = await fetch(`${API_BASE}/api/upload`, {
            method: "POST",
            headers: { "Authorization": `Bearer ${token}` },
            body: formData
        });
        const data = await res.json();
        
        if (res.ok) {
            document.getElementById("upload-status").innerText = `✓ Uploaded: ${file.name} (${Math.round(data.size_bytes/1024)} KB)`;
            showToast("Dataset registered successfully!");
        } else {
            document.getElementById("upload-status").innerText = `✗ Failed: ${data.detail}`;
            showToast("Upload failed.");
        }
    } catch (err) {
        document.getElementById("upload-status").innerText = "✗ Upload error.";
        console.error(err);
    }
}

async function startTrainingJob() {
    const mode = document.getElementById("train-mode").value;
    const epochs = parseInt(document.getElementById("train-epochs").value);
    const batch = parseInt(document.getElementById("train-batch").value);
    const lr = parseFloat(document.getElementById("train-lr").value);
    const r = parseInt(document.getElementById("train-lora-r").value);
    const alpha = parseInt(document.getElementById("train-lora-alpha").value);
    
    const payload = {
        mode: mode,
        epochs: epochs,
        lr: lr,
        batch_size: batch,
        lora_r: r,
        lora_alpha: alpha
    };
    
    document.getElementById("start-train-btn").disabled = true;
    document.getElementById("start-train-btn").innerText = "Initializing Job...";
    document.getElementById("train-terminal-logs").innerText = "Contacting orchestration controller...\n";
    
    try {
        const res = await fetch(`${API_BASE}/api/train`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${token}`
            },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        
        if (res.ok) {
            activeJobId = data.job_id;
            document.getElementById("job-status-lbl").innerText = "Running";
            document.getElementById("train-terminal-logs").innerText += `✓ Job successfully started. ID: ${activeJobId}\n`;
            
            // Poll for progress updates
            if (trainingPollInterval) clearInterval(trainingPollInterval);
            trainingPollInterval = setInterval(pollTrainingJob, 2000);
        } else {
            showToast(data.detail || "Failed to start training.");
            resetTrainingForm();
        }
    } catch (err) {
        console.error(err);
        showToast("Network failure.");
        resetTrainingForm();
    }
}

async function pollTrainingJob() {
    if (!activeJobId) return;
    
    try {
        const res = await fetch(`${API_BASE}/api/train/jobs/${activeJobId}`, {
            headers: { "Authorization": `Bearer ${token}` }
        });
        const data = await res.json();
        
        if (!res.ok) return;
        
        // Update bar
        const progress = data.progress || 0;
        document.getElementById("job-progress-lbl").innerText = `${progress}%`;
        document.getElementById("job-progress-bar").style.width = `${progress}%`;
        document.getElementById("job-status-lbl").innerText = data.status.toUpperCase();
        
        // Update terminal log
        const terminal = document.getElementById("train-terminal-logs");
        terminal.innerText = data.logs || "Waiting for logs...";
        terminal.scrollTop = terminal.scrollHeight; // Scroll to bottom
        
        if (data.status === "completed") {
            clearInterval(trainingPollInterval);
            showToast("Training Completed successfully!");
            resetTrainingForm();
            listModels(); // Refresh available models
        } else if (data.status === "failed") {
            clearInterval(trainingPollInterval);
            showToast("Training Job Failed.");
            resetTrainingForm();
        }
    } catch (err) {
        console.error("Polling error", err);
    }
}

function resetTrainingForm() {
    const btn = document.getElementById("start-train-btn");
    btn.disabled = false;
    btn.innerText = "🚀 Start Training Job";
}

// --- Monitoring & Diagnostics Section ---

function startMonitoring() {
    // Poll metrics instantly on start
    pollMetrics();
    
    if (monitoringInterval) clearInterval(monitoringInterval);
    monitoringInterval = setInterval(pollMetrics, 3000);
}

async function pollMetrics() {
    try {
        // 1. Health metrics (CPU/RAM)
        const healthRes = await fetch(`${API_BASE}/api/health`);
        const health = await healthRes.json();
        
        document.getElementById("monitor-cpu").innerText = `${health.cpu_usage_percent}%`;
        document.getElementById("monitor-memory").innerText = `${health.memory_usage_percent}%`;
        
        // 2. Generation stats (Latency / Speed)
        const metricsRes = await fetch(`${API_BASE}/api/metrics`);
        const metrics = await metricsRes.json();
        
        document.getElementById("monitor-latency").innerText = `${metrics.api_latency_sec}s`;
        document.getElementById("monitor-speed").innerText = `${metrics.token_generation_speed_tps} t/s`;
        
    } catch (err) {
        console.error("Failed to fetch monitoring parameters", err);
    }
}

async function listModels() {
    try {
        const res = await fetch(`${API_BASE}/api/models`, {
            headers: { "Authorization": `Bearer ${token}` }
        });
        const data = await res.json();
        
        modelSelect.innerHTML = "";
        data.forEach(m => {
            const opt = document.createElement("option");
            opt.value = m.id;
            opt.innerText = m.name;
            modelSelect.appendChild(opt);
        });
    } catch (err) {
        console.error("Failed to load models list", err);
    }
}

async function updateTokenizationDisplay() {
    const textVal = document.getElementById("token-test-input").value;
    if (!textVal) return;
    
    try {
        const res = await fetch(`${API_BASE}/api/tokenize`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text: textVal })
        });
        const data = await res.json();
        
        const tagsContainer = document.getElementById("tokens-visual-container");
        tagsContainer.innerHTML = "";
        
        if (data.error) {
            tagsContainer.innerHTML = `<span style="color:var(--neon-pink); font-size:12px;">Error: ${data.error}</span>`;
            return;
        }
        
        // Render individual tokens as visual tags
        data.tokens.forEach(tok => {
            const span = document.createElement("span");
            span.className = "token-tag";
            // Make spaces visible inside tokens
            const displayTok = tok.replace("</w>", " ↵");
            span.innerText = displayTok;
            tagsContainer.appendChild(span);
        });
        
        // Display raw ID array and attention mask
        const idBox = document.getElementById("token-ids-container");
        idBox.innerHTML = `
            IDs: [${data.ids.join(", ")}] <br>
            Attention Mask: [${data.mask.join(", ")}]
        `;
    } catch (err) {
        console.error("Tokenization diagnostic endpoint error", err);
    }
}

// --- Utilities ---

function scrollToBottom() {
    chatBox.scrollTop = chatBox.scrollHeight;
}

function showToast(msg) {
    const toast = document.getElementById("toast");
    toast.innerText = msg;
    toast.style.display = "block";
    
    setTimeout(() => {
        toast.style.display = "none";
    }, 3000);
}
