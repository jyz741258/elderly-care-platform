// 首页控制器
const IndexPage = {
    currentBannerIndex: 0,
    bannerTimer: null,
    
    async init() {
        this.initBanner();
        await this.loadCategories();
        await this.loadHotServices();
        await this.loadRecommendServices();
        this.bindEvents();
    },
    
    initBanner() {
        const banners = [
            { image: '../static/images/banner1.jpg', link: '#' },
            { image: '../static/images/banner2.jpg', link: '#' },
            { image: '../static/images/banner3.jpg', link: '#' }
        ];
        
        const wrapper = document.getElementById('bannerWrapper');
        const pagination = document.getElementById('bannerPagination');
        
        wrapper.innerHTML = banners.map(banner => `
            <div class="banner-slide">
                <img src="${banner.image}" alt="banner">
            </div>
        `).join('');
        
        // 创建分页点
        pagination.innerHTML = banners.map((_, i) => `
            <span class="pagination-dot ${i === 0 ? 'active' : ''}" data-index="${i}"></span>
        `).join('');
        
        this.startBannerAutoPlay();
    },
    
    startBannerAutoPlay() {
        this.bannerTimer = setInterval(() => {
            this.nextBanner();
        }, 3000);
    },
    
    nextBanner() {
        const dots = document.querySelectorAll('.pagination-dot');
        const wrapper = document.getElementById('bannerWrapper');
        
        this.currentBannerIndex = (this.currentBannerIndex + 1) % dots.length;
        
        wrapper.style.transform = `translateX(-${this.currentBannerIndex * 100}%)`;
        
        dots.forEach((dot, i) => {
            dot.classList.toggle('active', i === this.currentBannerIndex);
        });
    },
    
    async loadCategories() {
        try {
            const res = await API.services.getCategories();
            if (res.code === 200) {
                this.renderCategories(res.data);
            }
        } catch (error) {
            console.error('Load categories failed:', error);
        }
    },
    
    renderCategories(categories) {
        const grid = document.getElementById('categoryGrid');
        const icons = ['fa-hand-holding-heart', 'fa-heartbeat', 'fa-wheelchair', 
                       'fa-user-md', 'fa-pills', 'fa-phone-alt', 'fa-clinic-medical', 'fa-ambulance'];
        
        grid.innerHTML = categories.slice(0, 8).map((cat, i) => `
            <div class="category-item" data-id="${cat.id}">
                <div class="category-icon">
                    <i class="fas ${icons[i % icons.length]}"></i>
                </div>
                <span>${cat.name}</span>
            </div>
        `).join('');
    },
    
    async loadHotServices() {
        try {
            const res = await API.services.getHot(6);
            if (res.code === 200) {
                this.renderHotServices(res.data);
            }
        } catch (error) {
            console.error('Load hot services failed:', error);
        }
    },
    
    renderHotServices(services) {
        const container = document.getElementById('hotServices');
        
        container.innerHTML = services.map(service => `
            <div class="service-card" data-id="${service.id}">
                <img src="${service.cover_image || '../static/images/default-service.jpg'}" alt="${service.name}">
                <div class="info">
                    <div class="name">${service.name}</div>
                    <div class="price">${Formatter.price(service.price)}<small>/${service.unit}</small></div>
                </div>
            </div>
        `).join('');
    },
    
    async loadRecommendServices() {
        try {
            const res = await API.services.getRecommend(5);
            if (res.code === 200) {
                this.renderRecommendServices(res.data);
            }
        } catch (error) {
            console.error('Load recommend services failed:', error);
        }
    },
    
    renderRecommendServices(services) {
        const container = document.getElementById('recommendServices');
        
        container.innerHTML = services.map(service => `
            <div class="service-item" data-id="${service.id}">
                <img class="service-item-img" src="${service.cover_image || '../static/images/default-service.jpg'}" alt="${service.name}">
                <div class="service-item-info">
                    <div>
                        <div class="service-item-name">${service.name}</div>
                        <div class="service-item-desc">${service.description || '专业护理服务'}</div>
                    </div>
                    <div class="service-item-footer">
                        <span class="service-item-price">${Formatter.price(service.price)}<small>/${service.unit}</small></span>
                        <div class="service-item-tags">
                            ${(service.tags || []).slice(0, 2).map(tag => `<span class="tag">${tag}</span>`).join('')}
                        </div>
                    </div>
                </div>
            </div>
        `).join('');
    },
    
    bindEvents() {
        // 搜索框
        document.getElementById('searchBox').addEventListener('click', () => {
            window.location.href = './services.html';
        });
        
        // 快捷入口
        document.querySelectorAll('.entry-item').forEach(item => {
            item.addEventListener('click', (e) => {
                const type = item.dataset.type;
                window.location.href = `./services.html?type=${type}`;
            });
        });
        
        // 服务卡片点击
        document.addEventListener('click', (e) => {
            const card = e.target.closest('[data-id]');
            if (card) {
                const id = card.dataset.id;
                window.location.href = `./service-detail.html?id=${id}`;
            }
        });
        
        // 登录弹窗
        this.initLoginModal();
    },
    
    initLoginModal() {
        const modal = document.getElementById('loginModal');
        const tabs = modal.querySelectorAll('.tab');
        const loginForm = document.getElementById('loginForm');
        const registerForm = document.getElementById('registerForm');
        const sendCodeBtn = document.getElementById('sendCodeBtn');
        const closeBtn = modal.querySelector('.close-modal');
        
        // 标签切换
        tabs.forEach(tab => {
            tab.addEventListener('click', () => {
                const tabName = tab.dataset.tab;
                tabs.forEach(t => t.classList.remove('active'));
                tab.classList.add('active');
                
                if (tabName === 'login') {
                    loginForm.style.display = 'flex';
                    registerForm.style.display = 'none';
                } else {
                    loginForm.style.display = 'none';
                    registerForm.style.display = 'flex';
                }
            });
        });
        
        // 关闭弹窗
        closeBtn.addEventListener('click', () => {
            modal.style.display = 'none';
        });
        
        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                modal.style.display = 'none';
            }
        });
        
        // 登录提交
        loginForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const formData = new FormData(loginForm);
            const data = Object.fromEntries(formData.entries());
            
            try {
                Loading.show();
                const res = await API.auth.login(data);
                
                if (res.code === 200) {
                    AppState.token = res.data.access_token;
                    AppState.userInfo = res.data.user_info;
                    localStorage.setItem('access_token', res.data.access_token);
                    localStorage.setItem('user_info', JSON.stringify(res.data.user_info));
                    
                    Toast.success('登录成功');
                    modal.style.display = 'none';
                    setTimeout(() => location.reload(), 500);
                } else {
                    Toast.error(res.message);
                }
            } catch (error) {
                Toast.error('登录失败');
            } finally {
                Loading.hide();
            }
        });
        
        // 注册提交
        registerForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const formData = new FormData(registerForm);
            const data = Object.fromEntries(formData.entries());
            
            try {
                Loading.show();
                const res = await API.auth.register(data);
                
                if (res.code === 200) {
                    Toast.success('注册成功，请登录');
                    modal.querySelector('[data-tab="login"]').click();
                    registerForm.reset();
                } else {
                    Toast.error(res.message);
                }
            } catch (error) {
                Toast.error('注册失败');
            } finally {
                Loading.hide();
            }
        });
        
        // 发送验证码
        let countdown = 0;
        sendCodeBtn.addEventListener('click', async () => {
            const phoneInput = registerForm.querySelector('input[name="phone"]');
            const phone = phoneInput.value;
            
            if (!phone || !/^1[3-9]\d{9}$/.test(phone)) {
                Toast.error('请输入正确的手机号');
                return;
            }
            
            if (countdown > 0) return;
            
            try {
                await API.auth.sendSms({ phone, scene: 'register' });
                Toast.success('验证码已发送');
                
                countdown = 60;
                sendCodeBtn.disabled = true;
                
                const timer = setInterval(() => {
                    countdown--;
                    sendCodeBtn.textContent = `${countdown}秒后重试`;
                    
                    if (countdown <= 0) {
                        clearInterval(timer);
                        sendCodeBtn.textContent = '获取验证码';
                        sendCodeBtn.disabled = false;
                    }
                }, 1000);
            } catch (error) {
                Toast.error('发送失败，请稍后重试');
            }
        });
    }
};

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', () => {
    IndexPage.init();
});