const API_BASE_URL = 'http://127.0.0.1:8000';

class ApiService {
    static getAuthHeaders() {
        const token = sessionStorage.getItem('access_token');
        return token ? { 'Authorization': `Bearer ${token}` } : {};
    }

    static async request(endpoint, method = 'GET', body = null) {
        const headers = {
            'Content-Type': 'application/json',
            ...this.getAuthHeaders()
        };

        const config = {
            method,
            headers,
        };

        if (body) {
            config.body = JSON.stringify(body);
        }

        try {
            const response = await fetch(`${API_BASE_URL}${endpoint}`, config);

            if (response.status === 401) {
                // Unauthorized - clear token and redirect to login
                sessionStorage.removeItem('access_token');
                sessionStorage.removeItem('user_role');
                sessionStorage.removeItem('user_name');
                if (!window.location.pathname.endsWith('login.html')) {
                    window.location.href = 'login.html';
                }
                throw new Error('Unauthorized');
            }

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || 'API Request Failed');
            }

            return data;
        } catch (error) {
            console.error('API Error:', error);
            throw error;
        }
    }

    // Auth Methods
    static async login(role, credentials) {
        // endpoint structure: /student/login, /faculty/login, /guest/login
        return this.request(`/${role}/login`, 'POST', credentials);
    }

    // Query Methods
    static async query(role, queryText) {
        // endpoint: /student/query, /faculty/query, etc.
        return this.request(`/${role}/query`, 'POST', { query: queryText });
    }

    // Admin Methods
    static async adminUpdateTimetable(data) {
        return this.request('/admin/update-timetable', 'POST', data);
    }

    static async adminChangeFaculty(data) {
        return this.request('/admin/change-faculty', 'POST', data);
    }

    static async adminChangeRoom(data) {
        return this.request('/admin/room-seating-change', 'POST', data);
    }

    static async getAdminStats(date, slot) {
        const params = new URLSearchParams();
        if (date) params.append('date', date);
        if (slot) params.append('slot', slot);
        return this.request(`/admin/stats?${params.toString()}`, 'GET');
    }
}

// Export for usage in other files
window.ApiService = ApiService;
