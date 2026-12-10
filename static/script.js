// --- STATE MANAGEMENT ---
let token = localStorage.getItem('obolo_token');
let isRegisterMode = false;

// --- DOM ELEMENTS ---
const loginBtn = document.getElementById('login-btn');
const logoutBtn = document.getElementById('logout-btn');
const loginModal = document.getElementById('login-modal');
const loginModalTitle = document.getElementById('login-modal-title');
const closeBtn = document.querySelector('.close-btn');
const submitLogin = document.getElementById('submit-login');
const toggleRegister = document.getElementById('toggle-register');
const sidebar = document.getElementById('sidebar');
const historyToggle = document.getElementById('history-toggle');
const collapseHistory = document.getElementById('collapse-history');
const historyList = document.getElementById('history-list');
const authError = document.getElementById('auth-error');
const noticeModal = document.getElementById('notice-modal');
const noticeModalTitle = document.getElementById('notice-modal-title');
const noticeMessage = document.getElementById('notice-message');
const noticeIcon = document.getElementById('notice-icon');
const closeNoticeBtn = document.getElementById('close-notice-btn');
const noticeOkBtn = document.getElementById('notice-ok-btn');
const loadingOverlay = document.getElementById('loading-overlay');
const loadingMessage = document.getElementById('loading-message');

// Translation Elements
const translateBtn = document.getElementById('translate-btn');
const sourceText = document.getElementById('source-text');
const targetText = document.getElementById('target-text');
const sourceLang = document.getElementById('source-lang');
const targetLang = document.getElementById('target-lang');
const errorMessage = document.getElementById('error-message');
const sourceLabel = document.getElementById('source-label');
const targetLabel = document.getElementById('target-label');
const charCount = document.getElementById('char-count');
const swapBtn = document.getElementById('swap-btn');

function setModalVisibility(modal, isVisible) {
    modal.hidden = !isVisible;
}

function showNotice(message, type = 'info') {
    const icons = {
        success: '<i class="fa-solid fa-circle-check"></i>',
        error: '<i class="fa-solid fa-circle-exclamation"></i>',
        info: '<i class="fa-solid fa-circle-info"></i>'
    };
    noticeModalTitle.textContent = type === 'error' ? 'Something went wrong' : type === 'success' ? 'Success' : 'Notice';
    noticeMessage.textContent = message;
    noticeIcon.className = `notice-icon ${type}`;
    noticeIcon.innerHTML = icons[type] || icons.info;
    setModalVisibility(noticeModal, true);
    noticeOkBtn.focus();
}

function setLoading(isLoading, message = 'Loading...') {
    loadingMessage.textContent = message;
    loadingOverlay.hidden = !isLoading;
}

function setButtonLoading(button, isLoading, loadingText) {
    if (isLoading) {
        button.dataset.originalContent = button.innerHTML;
        button.disabled = true;
        button.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> ${loadingText}`;
    } else {
        button.disabled = false;
        button.innerHTML = button.dataset.originalContent || button.innerHTML;
        delete button.dataset.originalContent;
    }
}

function setHistoryCollapsed(isCollapsed) {
    sidebar.classList.toggle('collapsed', isCollapsed);
    historyToggle.hidden = !isCollapsed;
    historyToggle.setAttribute('aria-expanded', String(!isCollapsed));
    collapseHistory.setAttribute('aria-label', isCollapsed ? 'Show chat history' : 'Hide chat history');
    collapseHistory.title = isCollapsed ? 'Show chat history' : 'Hide chat history';
    localStorage.setItem('obolo_history_collapsed', String(isCollapsed));
}

// --- AUTHENTICATION LOGIC ---
function updateAuthState() {
    if (token) {
        loginBtn.style.display = 'none';
        logoutBtn.style.display = 'block';
        sidebar.hidden = false;
        setHistoryCollapsed(localStorage.getItem('obolo_history_collapsed') === 'true');
        loadHistory();
    } else {
        loginBtn.style.display = 'block';
        logoutBtn.style.display = 'none';
        sidebar.hidden = true;
        historyToggle.hidden = true;
    }
}

collapseHistory.addEventListener('click', () => {
    setHistoryCollapsed(!sidebar.classList.contains('collapsed'));
});

historyToggle.addEventListener('click', () => setHistoryCollapsed(false));

loginBtn.addEventListener('click', () => {
    isRegisterMode = false;
    submitLogin.textContent = "Sign In";
    loginModalTitle.textContent = "Welcome Back";
    authError.textContent = "";
    setModalVisibility(loginModal, true);
});

closeBtn.addEventListener('click', () => setModalVisibility(loginModal, false));
closeNoticeBtn.addEventListener('click', () => setModalVisibility(noticeModal, false));
noticeOkBtn.addEventListener('click', () => setModalVisibility(noticeModal, false));

[loginModal, noticeModal].forEach(modal => {
    modal.addEventListener('click', (event) => {
        if (event.target === modal) {
            setModalVisibility(modal, false);
        }
    });
});

document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
        setModalVisibility(loginModal, false);
        setModalVisibility(noticeModal, false);
    }
});

toggleRegister.addEventListener('click', (e) => {
    e.preventDefault();
    isRegisterMode = !isRegisterMode;
    submitLogin.textContent = isRegisterMode ? "Sign Up" : "Sign In";
    loginModalTitle.textContent = isRegisterMode ? "Create Account" : "Welcome Back";
    authError.textContent = "";
});

submitLogin.addEventListener('click', async () => {
    const username = document.getElementById('username').value;
    const password = document.getElementById('password').value;
    authError.textContent = "";

    if (!username || !password) {
        authError.textContent = "Please enter username and password.";
        return;
    }

    const url = isRegisterMode ? '/api/register' : '/api/login';
    
    let body, headers;
    if (isRegisterMode) {
        headers = {'Content-Type': 'application/json'};
        body = JSON.stringify({username, password});
    } else {
        headers = {'Content-Type': 'application/x-www-form-urlencoded'};
        body = new URLSearchParams({username, password});
    }

    setButtonLoading(submitLogin, true, isRegisterMode ? 'Signing Up...' : 'Signing In...');
    setLoading(true, isRegisterMode ? 'Creating your account...' : 'Signing you in...');

    try {
        const res = await fetch(url, { method: 'POST', headers, body });
        const data = await res.json();

        if (!res.ok) throw new Error(data.detail || "Authentication failed");

        if (isRegisterMode) {
            showNotice("Registration successful! Please sign in.", 'success');
            isRegisterMode = false;
            submitLogin.textContent = "Sign In";
            submitLogin.dataset.originalContent = "Sign In";
            loginModalTitle.textContent = "Welcome Back";
        } else {
            token = data.access_token;
            localStorage.setItem('obolo_token', token);
            setModalVisibility(loginModal, false);
            updateAuthState();
        }
    } catch (err) {
        authError.textContent = err.message;
    } finally {
        setButtonLoading(submitLogin, false);
        setLoading(false);
    }
});

logoutBtn.addEventListener('click', () => {
    token = null;
    localStorage.removeItem('obolo_token');
    updateAuthState();
});

// --- TRANSLATION LOGIC ---
function updateLabels() {
    const sourceTextValue = sourceLang.options[sourceLang.selectedIndex].text.toUpperCase();
    const targetTextValue = targetLang.options[targetLang.selectedIndex].text.toUpperCase();
    sourceLabel.textContent = `FROM: ${sourceTextValue}`;
    targetLabel.textContent = `TO: ${targetTextValue}`;
}

sourceLang.addEventListener('change', () => {
    if (sourceLang.value === targetLang.value) {
        targetLang.value = sourceLang.value === 'en' ? 'obolo' : 'en';
    }
    updateLabels();
});

targetLang.addEventListener('change', () => {
    if (sourceLang.value === targetLang.value) {
        sourceLang.value = targetLang.value === 'en' ? 'obolo' : 'en';
    }
    updateLabels();
});

swapBtn.addEventListener('click', () => {
    const tempLang = sourceLang.value;
    sourceLang.value = targetLang.value;
    targetLang.value = tempLang;
    updateLabels();
    
    if (targetText.value && !targetText.value.includes('[')) {
        const tempText = sourceText.value;
        sourceText.value = targetText.value;
        targetText.value = tempText;
        sourceText.dispatchEvent(new Event('input'));
    } else {
        sourceText.value = '';
        targetText.value = '';
        charCount.textContent = `0 / 300`;
    }
});

sourceText.addEventListener('input', () => {
    const length = sourceText.value.length;
    charCount.textContent = `${length} / 300`;
    errorMessage.textContent = '';
});

translateBtn.addEventListener('click', async () => {
    const text = sourceText.value.trim();
    if (!text) {
        errorMessage.textContent = "Please enter some text to translate.";
        return;
    }

    setButtonLoading(translateBtn, true, 'Translating...');
    errorMessage.textContent = "";
    targetText.value = "";

    try {
        const headers = { 'Content-Type': 'application/json' };
        if (token) {
            headers['Authorization'] = `Bearer ${token}`;
        }

        const res = await fetch('/api/translate', {
            method: 'POST',
            headers: headers,
            body: JSON.stringify({
                text: text,
                source_lang: sourceLang.value,
                target_lang: targetLang.value
            })
        });
        
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Translation failed");
        
        targetText.value = data.translation;
        
        if (token) {
            loadHistory(); 
        }

    } catch (err) {
        errorMessage.textContent = err.message;
        showNotice(err.message, 'error');
    } finally {
        setButtonLoading(translateBtn, false);
    }
});

// --- HISTORY LOGIC ---
async function loadHistory() {
    if (!token) return;
    historyList.innerHTML = '<p class="history-loading"><i class="fa-solid fa-spinner fa-spin"></i>Loading history...</p>';
    try {
        const res = await fetch('/api/history', {
            headers: { 'Authorization': `Bearer ${token}` }
        });
        if (!res.ok) throw new Error("Failed to load history");
        
        const history = await res.json();
        
        if (history.length === 0) {
            historyList.innerHTML = '<p style="text-align: center; color: #7f8c8d; font-size: 0.9rem;">No translations yet.</p>';
            return;
        }

        historyList.innerHTML = history.map(item => `
            <div class="history-item">
                <div class="source">${item.source_text}</div>
                <div class="translated">${item.translated_text}</div>
            </div>
        `).join('');
    } catch (err) {
        historyList.innerHTML = '<p class="error-message">Could not load history. Please try again.</p>';
    }
}

// --- TABS & MEDIA LOGIC ---
document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
        btn.classList.add('active');
        document.getElementById(btn.dataset.tab).classList.add('active');
    });
});

async function uploadMedia(type) {
    if (!token) {
        showNotice("Please sign in to use Voice and Video translation features.");
        return;
    }
    
    const fileInput = document.getElementById(`${type}-upload`);
    if (!fileInput.files.length) {
        showNotice("Please select a file first.", 'error');
        return;
    }
    
    const formData = new FormData();
    formData.append('file', fileInput.files[0]);
    const uploadButton = document.querySelector(`.media-upload-btn[data-media-type="${type}"]`);

    setButtonLoading(uploadButton, true, type === 'voice' ? 'Translating...' : 'Generating...');
    setLoading(true, type === 'voice' ? 'Translating your audio...' : 'Generating translated subtitles...');
    try {
        const res = await fetch(`/api/${type}`, {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${token}` },
            body: formData
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail);
        showNotice(data.message, 'success');
    } catch (err) {
        showNotice("Upload failed: " + err.message, 'error');
    } finally {
        setButtonLoading(uploadButton, false);
        setLoading(false);
    }
}

document.querySelectorAll('.media-upload-btn').forEach(button => {
    button.addEventListener('click', () => uploadMedia(button.dataset.mediaType));
});

// Initialize on load
updateAuthState();
updateLabels();