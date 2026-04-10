// API配置
const API_BASE_URL = '/api';
const API_V1_URL = `${API_BASE_URL}/v1`;

// 全局状态管理
const AppState = {
    token: localStorage.getItem('access_token') || null,
    userInfo: JSON.parse(localStorage.getItem('user_info') || 'null'),
    location: {
        province: '北京市',
        city: '北京市',
        district: '朝阳区',
        address: '朝阳区建国门外大街'
    }
};

// HTTP请求封装
class HttpClient {
    static async request(url, options = {}) {
        const defaultHeaders = {
            'Content-Type': 'application/json'
        };
        
        if (AppState.token) {
            defaultHeaders['Authorization'] = `Bearer ${AppState.token}`;
        }
        
        const config = {
            ...options,
            headers: {
                ...defaultHeaders,
                ...options.headers
            }
        };
        
        try {
            const response = await fetch(url, config);
            const data = await response.json();
            
            if (data.code === 401) {
                // Token过期，跳转登录
                AppState.token = null;
                AppState.userInfo = null;
                localStorage.clear();
                window.location.href = '/pages/index.html';
                return null;
            }
            
            return data;
        } catch (error) {
            console.error('Request failed:', error);
            throw error;
        }
    }
    
    static get(url) {
        return this.request(url, { method: 'GET' });
    }
    
    static post(url, data) {
        return this.request(url, {
            method: 'POST',
            body: JSON.stringify(data)
        });
    }
    
    static put(url, data) {
        return this.request(url, {
            method: 'PUT',
            body: JSON.stringify(data)
        });
    }
    
    static delete(url) {
        return this.request(url, { method: 'DELETE' });
    }
}

// API接口封装
const API = {
    // 认证相关
    auth: {
        login: (data) => HttpClient.post(`${API_BASE_URL}/auth/login`, data),
        register: (data) => HttpClient.post(`${API_BASE_URL}/auth/register`, data),
        sendSms: (data) => HttpClient.post(`${API_BASE_URL}/auth/send_sms`, data),
        logout: () => HttpClient.post(`${API_BASE_URL}/auth/logout`),
        refreshToken: () => HttpClient.post(`${API_BASE_URL}/auth/refresh`)
    },
    
    // 服务相关
    services: {
        getCategories: () => HttpClient.get(`${API_V1_URL}/services/categories`),
        getList: (params) => {
            const query = new URLSearchParams(params).toString();
            return HttpClient.get(`${API_V1_URL}/services/list?${query}`);
        },
        getDetail: (id) => HttpClient.get(`${API_V1_URL}/services/detail/${id}`),
        getHot: (limit = 10) => HttpClient.get(`${API_V1_URL}/services/hot?limit=${limit}`),
        getRecommend: (limit = 10) => HttpClient.get(`${API_V1_URL}/services/recommend?limit=${limit}`)
    },
    
    // 订单相关
    orders: {
        create: (data) => HttpClient.post(`${API_V1_URL}/orders/create`, data),
        getList: (params) => {
            const query = new URLSearchParams(params).toString();
            return HttpClient.get(`${API_V1_URL}/orders/list?${query}`);
        },
        getNurseList: (params) => {
            const query = new URLSearchParams(params).toString();
            return HttpClient.get(`${API_V1_URL}/orders/nurse/my-orders?${query}`);
        },
        getAdminList: (params) => {
            const query = new URLSearchParams(params).toString();
            return HttpClient.get(`${API_V1_URL}/orders/admin/list?${query}`);
        },
        adminUpdate: (id, data) => HttpClient.put(`${API_V1_URL}/orders/admin/${id}`, data),
        adminDelete: (id) => HttpClient.delete(`${API_V1_URL}/orders/admin/${id}`),
        getDetail: (id) => HttpClient.get(`${API_V1_URL}/orders/detail/${id}`),
        cancel: (id, reason) => HttpClient.post(`${API_V1_URL}/orders/cancel/${id}`, { reason }),
        submitReview: (orderId, data) => HttpClient.post(`${API_V1_URL}/orders/review/${orderId}`, data),
        submitComplaint: (data) => HttpClient.post(`${API_V1_URL}/orders/complaint`, data)
    },
    
    // 用户相关
    user: {
        getProfile: () => HttpClient.get(`${API_V1_URL}/users/profile`),
        updateProfile: (data) => HttpClient.put(`${API_V1_URL}/users/profile`, data),
        getAddresses: () => HttpClient.get(`${API_V1_URL}/users/addresses`),
        addAddress: (data) => HttpClient.post(`${API_V1_URL}/users/addresses`, data),
        updateAddress: (id, data) => HttpClient.put(`${API_V1_URL}/users/addresses/${id}`, data),
        deleteAddress: (id) => HttpClient.delete(`${API_V1_URL}/users/addresses/${id}`),
        setDefaultAddress: (id) => HttpClient.put(`${API_V1_URL}/users/addresses/${id}/default`),
        getOrderStats: () => HttpClient.get(`${API_V1_URL}/users/order-stats`),
        getCaregivers: () => HttpClient.get(`${API_V1_URL}/users/caregivers`)
    }
};

// Toast提示
class Toast {
    static show(message, duration = 2000) {
        const toast = document.createElement('div');
        toast.className = 'toast';
        toast.textContent = message;
        document.body.appendChild(toast);
        
        setTimeout(() => {
            toast.remove();
        }, duration);
    }
    
    static success(message) {
        this.show(`✓ ${message}`);
    }
    
    static error(message) {
        this.show(`✗ ${message}`);
    }
}

// 加载状态
class Loading {
    static show(container = document.body) {
        const loading = document.createElement('div');
        loading.className = 'loading';
        loading.id = 'globalLoading';
        loading.innerHTML = '<div class="loading-spinner"></div>';
        container.appendChild(loading);
    }
    
    static hide() {
        const loading = document.getElementById('globalLoading');
        if (loading) {
            loading.remove();
        }
    }
}

// 格式化工具
const Formatter = {
    price: (value) => `¥${parseFloat(value).toFixed(2)}`,
    
    date: (dateStr, format = 'YYYY-MM-DD') => {
        const date = new Date(dateStr);
        const year = date.getFullYear();
        const month = String(date.getMonth() + 1).padStart(2, '0');
        const day = String(date.getDate()).padStart(2, '0');
        const hours = String(date.getHours()).padStart(2, '0');
        const minutes = String(date.getMinutes()).padStart(2, '0');
        
        return format
            .replace('YYYY', year)
            .replace('MM', month)
            .replace('DD', day)
            .replace('HH', hours)
            .replace('mm', minutes);
    },
    
    orderStatus: (status) => {
        const statusMap = {
            0: { text: '已取消', color: '#999' },
            1: { text: '待支付', color: '#FF9A56' },
            2: { text: '已支付', color: '#4A90E2' },
            3: { text: '服务中', color: '#50C878' },
            4: { text: '已完成', color: '#50C878' },
            5: { text: '已评价', color: '#9B59B6' }
        };
        return statusMap[status] || { text: '未知', color: '#999' };
    },
    
    phone: (phone) => phone.replace(/(\d{3})\d{4}(\d{4})/, '$1****$2')
};

// 检查登录状态
function checkAuth() {
    if (!AppState.token) {
        showLoginModal();
        return false;
    }
    return true;
}

// 显示登录弹窗
function showLoginModal() {
    const modal = document.getElementById('loginModal');
    if (modal) {
        modal.style.display = 'flex';
    }
}

// 退出登录
async function logout() {
    try {
        await API.auth.logout();
    } catch (e) {
        console.error('Logout error:', e);
    } finally {
        AppState.token = null;
        AppState.userInfo = null;
        localStorage.clear();
        window.location.reload();
    }
}