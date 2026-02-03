// Check authentication immediately
const token = sessionStorage.getItem('access_token');
if (!token && !window.location.pathname.endsWith('login.html')) {
    window.location.href = 'login.html';
}

const role = sessionStorage.getItem('user_role');
const name = sessionStorage.getItem('user_name');

// UI Elements
const userBadge = document.getElementById('userBadge');
const userName = document.getElementById('userName');
const primaryCard = document.getElementById('primaryCard');
const primaryTitle = document.getElementById('primaryTitle');
const primaryContent = document.getElementById('primaryContent');
const chatHistory = document.getElementById('chatHistory');
const queryForm = document.getElementById('queryForm');
const queryInput = document.getElementById('queryInput');
const guestPrompts = document.getElementById('guestPrompts');
const chatbotContainer = document.querySelector('.chatbot-container');

// Navigation Elements
const navDashboard = document.getElementById('nav-dashboard');
const navExams = document.getElementById('nav-exams');
const navSupport = document.getElementById('nav-support');

// Date Filter Elements & State
const dateFilterSection = document.getElementById('dateFilterSection');
let allExamsData = []; // Store all exams for filtering
let currentDateFilter = 'all'; // Track current filter


// Initialization
document.addEventListener('DOMContentLoaded', () => {
    // Set Header Info
    userBadge.textContent = role;
    userName.textContent = name;

    // Set Avatar Initial
    const initial = name ? name.charAt(0).toUpperCase() : 'U';
    document.getElementById('avatarInitial').textContent = initial;

    // Insert Chat Suggestions Container if not exists (MUST BE BEFORE showSuggestedQueries)
    if (!document.getElementById('chatSuggestions')) {
        const suggestionsDiv = document.createElement('div');
        suggestionsDiv.id = 'chatSuggestions';
        suggestionsDiv.className = 'chat-suggestions';

        // Insert before the input area
        queryForm.parentNode.insertBefore(suggestionsDiv, queryForm);
    }

    // Role-specific init
    if (role === 'student') {
        initStudent();
        showSuggestedQueries([
            'Where is my exam today?',
            'What is my bench number?',
            'Show my full schedule'
        ]);
    } else if (role === 'faculty') {
        initFaculty();
        showSuggestedQueries([
            'Where do I invigilate today?',
            'Show student count for Room 101',
            'List my duties for this week'
        ]);
    } else if (role === 'guest') {
        initGuest();
        showSuggestedQueries([
            'Show me the empty rooms for tomorrow morning',
            'Exams on 2025-10-25?'
        ]);
    }



    // Event Listeners for Sidebar
    navDashboard.addEventListener('click', (e) => { e.preventDefault(); switchTab('dashboard'); });
    navExams.addEventListener('click', (e) => { e.preventDefault(); switchTab('exams'); });
    navSupport.addEventListener('click', (e) => { e.preventDefault(); switchTab('support'); });
});


// Navigation Logic
function switchTab(tab) {
    // Reset Active State
    document.querySelectorAll('.nav-item').forEach(el => el.classList.remove('active'));

    // Hide all main sections by default then selectively show
    primaryCard.classList.add('hidden');
    chatbotContainer.classList.add('hidden');
    if (guestPrompts) guestPrompts.classList.add('hidden');

    if (tab === 'dashboard') {
        navDashboard.classList.add('active');
        primaryCard.classList.remove('hidden');
        chatbotContainer.classList.remove('hidden');
        if (role === 'guest') guestPrompts.classList.remove('hidden');
    } else if (tab === 'exams') {
        navExams.classList.add('active');
        primaryCard.classList.remove('hidden');
        // Maybe hide chatbot here or keep it? Let's hide chat for "My Exams" focus
    } else if (tab === 'support') {
        navSupport.classList.add('active');
        chatbotContainer.classList.remove('hidden');
        // Auto-focus input
        queryInput.focus();
    }
}


function logout() {
    sessionStorage.clear();
    window.location.href = 'login.html';
}

function setQuery(text) {
    queryInput.value = text;
    queryInput.focus();
}

function showSuggestedQueries(queries) {
    const container = document.getElementById('chatSuggestions');
    if (!container) return;

    container.innerHTML = '<span>Try asking:</span>';
    queries.forEach(q => {
        const btn = document.createElement('button');
        btn.className = 'suggestion-pill';
        btn.textContent = q;
        btn.onclick = () => setQuery(q);
        container.appendChild(btn);
    });
}

// Role Logic
async function initStudent() {
    primaryCard.classList.remove('hidden');
    dateFilterSection.classList.remove('hidden'); // Show date filter for students
    primaryTitle.textContent = 'My Upcoming Exam';

    try {
        const response = await ApiService.query('student', 'Where is my exam?');

        // Store all exams data for filtering
        if (response.rows && Array.isArray(response.rows)) {
            allExamsData = response.rows;
        } else if (Array.isArray(response)) {
            allExamsData = response;
        } else {
            allExamsData = [response];
        }

        renderPrimaryContent(response);
    } catch (err) {
        primaryContent.innerHTML = `<div class="error-message">Failed to load exam details: ${err.message}</div>`;
    }
}

async function initFaculty() {
    primaryCard.classList.remove('hidden');
    primaryTitle.textContent = 'My Invigilation Duties';

    try {
        const response = await ApiService.query('faculty', 'Where do I invigilate?');
        renderPrimaryContent(response);
    } catch (err) {
        primaryContent.innerHTML = `<div class="error-message">Failed to load duties: ${err.message}</div>`;
    }
}

function initGuest() {
    // guestPrompts handled via suggestion pills now
}

// Query Handling
queryForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const query = queryInput.value.trim();
    if (!query) return;

    // Add user message
    addChatBubble(query, 'user');
    queryInput.value = '';

    // Show loading bubble
    const loadingId = addChatBubble('<div class="loading-spinner" style="width: 15px; height: 15px;"></div>', 'bot');

    try {
        const response = await ApiService.query(role, query);
        // Remove loading bubble and add response
        document.getElementById(loadingId).remove();
        addResultBubble(response);
    } catch (err) {
        document.getElementById(loadingId).remove();
        addChatBubble(`Error: ${err.message}`, 'bot');
    }
});

// UI Helpers
function addChatBubble(content, type) {
    const bubble = document.createElement('div');
    const id = 'bubble-' + Date.now();
    bubble.id = id;
    bubble.className = `chat-bubble chat-${type}`;
    bubble.innerHTML = content;
    chatHistory.appendChild(bubble);
    chatHistory.scrollTop = chatHistory.scrollHeight;
    return id;
}

function addResultBubble(data) {
    // Check for error status
    if (data.status === 'error') {
        addChatBubble(`<div class="error-message">Error: ${data.message || 'Unknown error'}</div>`, 'bot');
        return;
    }

    const bubble = document.createElement('div');
    bubble.className = 'chat-bubble chat-bot';

    // Normalize data
    let rows = [];
    if (data.rows) {
        rows = data.rows;
    } else if (Array.isArray(data)) {
        rows = data;
    } else {
        rows = [data]; // Single object
    }

    if (rows.length > 0 && typeof rows[0] === 'object') {
        bubble.appendChild(createCompactCardList(rows, true)); // Use compact mode for chat
    } else if (rows.length === 0) {
        bubble.innerHTML = '<p class="text-secondary">No results found.</p>';
    } else {
        bubble.textContent = JSON.stringify(data);
    }

    chatHistory.appendChild(bubble);
    chatHistory.scrollTop = chatHistory.scrollHeight;
}

function renderPrimaryContent(data) {
    primaryContent.innerHTML = '';

    if (data.status === 'error') {
        primaryContent.innerHTML = `<div class="error-message">Error: ${data.message}</div>`;
        return;
    }

    // Check for "rows" key which comes from NL2SQL backend
    let rows = [];
    if (data.rows) {
        rows = data.rows;
    } else if (Array.isArray(data)) {
        rows = data;
    } else if (typeof data === 'object') {
        // Fallback for single object or status messages
        if (data.status === 'success' && !data.rows) {
            rows = []; // Empty success?
        } else {
            rows = [data];
        }
    }

    if (rows.length > 0) {
        primaryContent.appendChild(createCompactCardList(rows));
    } else {
        primaryContent.innerHTML = '<p class="text-secondary">No upcoming exams or duties found.</p>';
    }
}

function createCompactCardList(data, isChat = false) {
    const container = document.createElement('div');
    container.className = isChat ? 'card-list-chat' : 'card-list-grid';

    data.forEach(item => {
        const card = document.createElement('div');
        card.className = 'info-card';

        // Icon based on context
        let icon = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="color:var(--primary-color)"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"></path><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"></path></svg>'; // Book

        let title = item.exam_name || item.course_name || 'Exam Details';
        let detail1 = item.exam_date || item.date || 'Date: N/A';
        let detail2 = item.time_slot || item.time || item.slot || 'Time: N/A';
        let detail3 = item.room_id || item.room || 'Room: N/A';

        // specific formatting
        if (item.bench_number) {
            detail3 += ` (Bench ${item.bench_number})`;
        }

        card.innerHTML = `
            <div class="card-icon">${icon}</div>
            <div class="card-details">
                <div class="card-item-title">${title}</div>
                <div class="card-item-meta">
                    <span>📅 ${detail1}</span>
                    <span>⏰ ${detail2}</span>
                </div>
                <div class="card-item-location">📍 ${detail3}</div>
            </div>
        `;

        container.appendChild(card);
    });

    return container;
}

// ============ DATE FILTERING FUNCTIONS ============

// Helper: Parse date from exam data (handles various formats)
function parseExamDate(dateStr) {
    if (!dateStr) return null;

    // Handle formats like "2026-01-05", "2026-01-05T00:00:00", etc.
    const date = new Date(dateStr);
    if (!isNaN(date.getTime())) {
        return date;
    }
    return null;
}

// Helper: Get date range for quick filters
function getDateRange(filterType) {
    const today = new Date();
    today.setHours(0, 0, 0, 0);

    let fromDate, toDate;

    switch (filterType) {
        case 'today':
            fromDate = new Date(today);
            toDate = new Date(today);
            toDate.setHours(23, 59, 59, 999);
            break;

        case 'week':
            fromDate = new Date(today);
            toDate = new Date(today);
            toDate.setDate(today.getDate() + 7);
            break;

        case 'month':
            fromDate = new Date(today);
            toDate = new Date(today.getFullYear(), today.getMonth() + 1, 0);
            break;

        case 'all':
        default:
            return { fromDate: null, toDate: null };
    }

    return { fromDate, toDate };
}

// Apply quick filter (Today, Week, Month, All)
function applyQuickFilter(filterType) {
    currentDateFilter = filterType;

    // Update button states
    document.querySelectorAll('.date-filter-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    document.querySelector(`[data-filter="${filterType}"]`).classList.add('active');

    // Clear custom date inputs
    document.getElementById('dateFrom').value = '';
    document.getElementById('dateTo').value = '';

    // Apply filter
    const { fromDate, toDate } = getDateRange(filterType);
    filterExamsByDateRange(fromDate, toDate);
}

// Apply custom date range filter
function applyCustomDateFilter() {
    const fromInput = document.getElementById('dateFrom').value;
    const toInput = document.getElementById('dateTo').value;

    if (!fromInput && !toInput) {
        applyQuickFilter('all');
        return;
    }

    // Deactivate quick filter buttons
    document.querySelectorAll('.date-filter-btn').forEach(btn => {
        btn.classList.remove('active');
    });

    const fromDate = fromInput ? new Date(fromInput) : null;
    const toDate = toInput ? new Date(toInput) : null;

    // Set to end of day for toDate
    if (toDate) {
        toDate.setHours(23, 59, 59, 999);
    }

    filterExamsByDateRange(fromDate, toDate);
}

// Clear all date filters
function clearDateFilter() {
    document.getElementById('dateFrom').value = '';
    document.getElementById('dateTo').value = '';
    applyQuickFilter('all');
}

// Core filtering logic
function filterExamsByDateRange(fromDate, toDate) {
    if (!allExamsData || allExamsData.length === 0) {
        primaryContent.innerHTML = '<p class="text-secondary">No exam data available.</p>';
        return;
    }

    let filteredExams = allExamsData;

    // Apply date filtering
    if (fromDate || toDate) {
        filteredExams = allExamsData.filter(exam => {
            const examDate = parseExamDate(exam.exam_date || exam.date);
            if (!examDate) return false;

            if (fromDate && examDate < fromDate) return false;
            if (toDate && examDate > toDate) return false;

            return true;
        });
    }

    // Sort by date (earliest first)
    filteredExams.sort((a, b) => {
        const dateA = parseExamDate(a.exam_date || a.date);
        const dateB = parseExamDate(b.exam_date || b.date);

        if (!dateA) return 1;
        if (!dateB) return -1;

        return dateA - dateB;
    });

    // Render filtered results
    primaryContent.innerHTML = '';

    if (filteredExams.length > 0) {
        primaryContent.appendChild(createCompactCardList(filteredExams));
    } else {
        const filterMsg = fromDate || toDate
            ? 'No exams found in the selected date range.'
            : 'No upcoming exams found.';
        primaryContent.innerHTML = `<p class="text-secondary">${filterMsg}</p>`;
    }
}
