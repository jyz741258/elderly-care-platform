const ProfilePage = {
    async init() {
        this.bindEvents();
        await this.refreshView();
    },

    bindEvents() {
        document.getElementById('userInfo')?.addEventListener('click', () => {
            if (!AppState.token) {
                window.location.href = './index.html';
            }
        });

        document.getElementById('logoutBtn')?.addEventListener('click', async () => {
            await logout();
        });

        document.querySelectorAll('.stat-item').forEach((item) => {
            item.addEventListener('click', () => {
                const status = item.dataset.status || '';
                const url = status ? `./orders.html?status=${status}` : './orders.html';
                window.location.href = url;
            });
        });

        document.querySelectorAll('.menu-item').forEach((item) => {
            item.addEventListener('click', () => this.handleMenuClick(item.dataset.page));
        });
    },

    async refreshView() {
        if (!AppState.token) {
            this.renderGuest();
            return;
        }

        try {
            const [profileRes, statsRes] = await Promise.all([
                API.user.getProfile(),
                API.user.getOrderStats(),
            ]);

            if (profileRes?.code === 200) {
                AppState.userInfo = profileRes.data;
                localStorage.setItem('user_info', JSON.stringify(profileRes.data));
                this.renderUser(profileRes.data);
            } else {
                this.renderGuest();
            }

            if (statsRes?.code === 200) {
                this.renderStats(statsRes.data);
            }
        } catch (error) {
            Toast.error('加载个人信息失败');
        }
    },

    renderGuest() {
        document.getElementById('userName').textContent = '点击首页进行登录/注册';
        document.getElementById('userPhone').textContent = '';
        document.getElementById('logoutSection').style.display = 'none';
        this.renderStats({});
    },

    renderUser(user) {
        document.getElementById('userName').textContent = user.real_name || user.username || '用户';
        document.getElementById('userPhone').textContent = user.phone ? Formatter.phone(user.phone) : '';
        document.getElementById('logoutSection').style.display = 'block';
    },

    renderStats(stats) {
        const pending = stats.pending_payment || 0;
        const paid = stats.paid || 0;
        const inService = stats.in_service || 0;
        const completed = (stats.completed || 0) + (stats.reviewed || 0);
        const all = pending + paid + inService + completed + (stats.cancelled || 0);

        document.getElementById('statAll').textContent = all;
        document.getElementById('statPending').textContent = pending;
        document.getElementById('statPaid').textContent = paid;
        document.getElementById('statInService').textContent = inService;
        document.getElementById('statCompleted').textContent = completed;
    },

    async handleMenuClick(page) {
        if (!AppState.token) {
            Toast.error('请先登录');
            setTimeout(() => {
                window.location.href = './index.html';
            }, 800);
            return;
        }

        if (page === 'address') {
            await this.manageAddresses();
            return;
        }

        Toast.show('该功能将在下一批完善');
    },

    async manageAddresses() {
        const action = window.prompt('地址管理：输入 1 查看地址，2 新增地址，3 删除地址', '1');
        if (!action) return;

        if (action === '1') {
            const res = await API.user.getAddresses();
            if (res?.code !== 200) {
                Toast.error(res?.message || '获取地址失败');
                return;
            }
            const text = res.data.length
                ? res.data.map((a) => `${a.id}. ${a.full_address}（${a.contact_name} ${a.contact_phone}）`).join('\n')
                : '暂无地址，请先新增。';
            window.alert(text);
            return;
        }

        if (action === '2') {
            const contact_name = window.prompt('联系人姓名');
            const contact_phone = window.prompt('联系人手机号（11位）');
            const city = window.prompt('城市（例：北京市）', '北京市');
            const district = window.prompt('区县（例：朝阳区）', '朝阳区');
            const detail_address = window.prompt('详细地址');

            if (!contact_name || !contact_phone || !city || !district || !detail_address) {
                Toast.error('信息不完整，已取消');
                return;
            }

            const addRes = await API.user.addAddress({
                contact_name,
                contact_phone,
                province: city,
                city,
                district,
                detail_address,
                is_default: true,
                label: '家',
            });
            if (addRes?.code === 200) {
                Toast.success('地址新增成功');
            } else {
                Toast.error(addRes?.message || '新增失败');
            }
            return;
        }

        if (action === '3') {
            const id = window.prompt('请输入要删除的地址ID');
            if (!id) return;
            const delRes = await API.user.deleteAddress(id);
            if (delRes?.code === 200) {
                Toast.success('删除成功');
            } else {
                Toast.error(delRes?.message || '删除失败');
            }
        }
    },
};

document.addEventListener('DOMContentLoaded', () => {
    ProfilePage.init();
});

