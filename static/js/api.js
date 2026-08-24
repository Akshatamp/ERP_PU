// API Configuration
const API_BASE_URL = window.location.origin + '/api';

const Api = {
    // Token management
    getAccessToken() {
        return localStorage.getItem('access_token');
    },
    getRefreshToken() {
        return localStorage.getItem('refresh_token');
    },
    setTokens(access, refresh) {
        localStorage.setItem('access_token', access);
        localStorage.setItem('refresh_token', refresh);
    },
    clearTokens() {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        localStorage.removeItem('user');
    },

    // Check if authenticated
    isAuthenticated() {
        return !!this.getAccessToken();
    },

    // Get stored user
    getUser() {
        const user = localStorage.getItem('user');
        return user ? JSON.parse(user) : null;
    },
    setUser(user) {
        localStorage.setItem('user', JSON.stringify(user));
    },

    // Core request method
    async request(endpoint, options = {}) {
        // Ensure endpoint starts with / for correct URL concatenation
        const normalizedEndpoint = endpoint.startsWith('/') ? endpoint : '/' + endpoint;
        const url = endpoint.startsWith('http') ? endpoint : API_BASE_URL + normalizedEndpoint;
        const token = this.getAccessToken();

        const config = {
            cache: 'no-store',
            headers: {
                'Content-Type': 'application/json',
                ...options.headers,
            },
            ...options,
        };

        if (token) {
            config.headers['Authorization'] = 'Bearer ' + token;
        }

        // Handle FormData (file uploads) — remove Content-Type to let browser set it with boundary
        if (options.body instanceof FormData) {
            delete config.headers['Content-Type'];
        }

        try {
            const response = await fetch(url, config);

            // Token expired — try refresh
            if (response.status === 401 && token && !endpoint.includes('/auth/login/') && !endpoint.includes('/auth/refresh/')) {
                const refreshed = await this.refreshToken();
                if (refreshed) {
                    config.headers['Authorization'] = 'Bearer ' + this.getAccessToken();
                    const retryResponse = await fetch(url, config);
                    if (!retryResponse.ok) {
                        const error = await retryResponse.json().catch(() => ({}));
                        throw { status: retryResponse.status, data: error };
                    }
                    return retryResponse.json();
                } else {
                    this.clearTokens();
                    window.location.href = '/login/';
                    throw { status: 401, data: { detail: 'Session expired. Please login again.' } };
                }
            }

            if (response.status === 204) { // No content
                return null;
            }

            if (!response.ok) {
                const error = await response.json().catch(() => ({}));

                // Log the error for debugging
                console.error('API Error:', {
                    status: response.status,
                    endpoint: endpoint,
                    errorData: error
                });

                // Handle 403 Forbidden - Show access denied message
                if (response.status === 403) {
                    const contentDiv = document.querySelector('.content');
                    if (contentDiv) {
                        contentDiv.innerHTML = `
                            <div class="access-denied-container">
                                <div class="access-denied-icon">🚫</div>
                                <h2>Access Denied</h2>
                                <p>You do not have permission to perform this action.</p>
                            </div>
                        `;
                    }
                    throw { status: 403, data: { detail: 'Access Denied' } };
                }

                // Handle 404 Not Found - preserve the server's error body (e.g.
                // "No super admin found for this institution") and only fall
                // back to the generic message when the body is empty.
                if (response.status === 404) {
                    console.warn('API 404:', endpoint, error);
                    if (error && (error.error || error.detail)) {
                        throw { status: 404, data: error };
                    }
                    throw { status: 404, data: { detail: 'The requested resource was not found. Please contact support if this issue persists.' } };
                }

                throw { status: response.status, data: error };
            }

            return response.json();
        } catch (error) {
            if (error instanceof TypeError && error.message.includes('fetch')) {
                throw { status: 0, data: { detail: 'Network error. Please check your connection.' } };
            }
            throw error;
        }
    },

    // Refresh token
    async refreshToken() {
        try {
            const response = await fetch(API_BASE_URL + '/auth/token/refresh/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ refresh: this.getRefreshToken() }),
            });
            if (response.ok) {
                const data = await response.json();
                this.setTokens(data.access, data.refresh || this.getRefreshToken());
                return true;
            }
            return false;
        } catch {
            return false;
        }
    },

    // Convenience methods
    get(endpoint, params = {}) {
        const queryString = new URLSearchParams(params).toString();
        const url = queryString ? endpoint + '?' + queryString : endpoint;
        return this.request(url, { method: 'GET' });
    },

    post(endpoint, data) {
        const options = { method: 'POST' };
        if (data instanceof FormData) {
            options.body = data;
        } else {
            options.body = JSON.stringify(data);
        }
        return this.request(endpoint, options);
    },

    put(endpoint, data) {
        const options = {
            method: 'PUT'
        };

        if (data instanceof FormData) {
            options.body = data;
        } else {
            options.body = JSON.stringify(data);
        }

        return this.request(endpoint, options);
    },

    patch(endpoint, data) {
        const options = {
            method: 'PATCH'
        };

        if (data instanceof FormData) {
            options.body = data;
        } else {
            options.body = JSON.stringify(data);
        }

        return this.request(endpoint, options);
    },

    delete(endpoint) {
        return this.request(endpoint, { method: 'DELETE' });
    },

    // Upload file with progress callback
    upload(endpoint, file, fieldName = 'file', additionalData = {}, onProgress = null) {
        return new Promise((resolve, reject) => {
            const formData = new FormData();
            formData.append(fieldName, file);
            Object.keys(additionalData).forEach(key => {
                formData.append(key, additionalData[key]);
            });

            const token = this.getAccessToken();
            const xhr = new XMLHttpRequest();
            xhr.open('POST', API_BASE_URL + endpoint);

            if (token) {
                xhr.setRequestHeader('Authorization', 'Bearer ' + token);
            }

            if (onProgress) {
                xhr.upload.onprogress = (e) => {
                    if (e.lengthComputable) {
                        onProgress(Math.round((e.loaded / e.total) * 100));
                    }
                };
            }

            xhr.onload = () => {
                if (xhr.status >= 200 && xhr.status < 300) {
                    resolve(JSON.parse(xhr.responseText));
                } else {
                    try {
                        reject({ status: xhr.status, data: JSON.parse(xhr.responseText) });
                    } catch {
                        reject({ status: xhr.status, data: { detail: xhr.statusText } });
                    }
                }
            };

            xhr.onerror = () => reject({ status: 0, data: { detail: 'Network error' } });
            xhr.send(formData);
        });
    }
};
