const OrdersPage = {
    currentStatus: '',
    currentPage: 1,
    pageSize: 10,
    hasMore: true,
    isLoading: false,
    
    async init() {
        if (!checkAuth()) return;
        
        this.bindEvents();
        await this.loadOrders();
    },
    
    bindEvents() {
        // 返回按钮
        document.querySelector('.back-btn')?.addEventListener('click', () => {
            window.history.back();
        });
        
        // Tab切换
        document.querySelectorAll('.tab-item').forEach(tab => {
            tab.addEventListener('click', () => {
                document.querySelectorAll('.tab-item').forEach(t => t.classList.remove('active'));
                tab.classList.add('active');
                
                this.currentStatus = tab.dataset.status;
                this.currentPage = 1;
                this.hasMore = true;
                this.loadOrders(true);
            });
        });
        
        // 滚动加载更多
        window.addEventListener('scroll', () => {
            if (this.isLoading || !this.hasMore) return;
            
            const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
            const windowHeight = window.innerHeight;
            const documentHeight = document.documentElement.scrollHeight;
            
            if (scrollTop + windowHeight >= documentHeight - 100) {
                this.loadOrders();
            }
        });
        
        // 评价弹窗
        this.initReviewModal();
        
        // 投诉弹窗
        this.initComplaintModal();
    },
    
    async loadOrders(reset = false) {
        if (this.isLoading) return;
        this.isLoading = true;
        
        try {
            const params = {
                page: this.currentPage,
                page_size: this.pageSize
            };
            
            if (this.currentStatus) {
                params.status = this.currentStatus;
            }
            
            const res = await API.orders.getList(params);
            
            if (res.code === 200) {
                if (reset) {
                    this.renderOrders(res.data.items);
                } else {
                    this.appendOrders(res.data.items);
                }
                
                this.hasMore = res.data.page < res.data.pages;
                
                if (res.data.total === 0) {
                    document.getElementById('emptyState').style.display = 'flex';
                    document.getElementById('orderList').style.display = 'none';
                } else {
                    document.getElementById('emptyState').style.display = 'none';
                    document.getElementById('orderList').style.display = 'block';
                }
            }
        } catch (error) {
            Toast.error('加载订单失败');
        } finally {
            this.isLoading = false;
            Loading.hide();
        }
    },
    
    renderOrders(orders) {
        const container = document.getElementById('orderList');
        container.innerHTML = '';
        
        orders.forEach(order => {
            container.appendChild(this.createOrderCard(order));
        });
        
        this.currentPage = 1;
    },
    
    appendOrders(orders) {
        const container = document.getElementById('orderList');
        
        orders.forEach(order => {
            container.appendChild(this.createOrderCard(order));
        });
        
        this.currentPage++;
    },
    
    createOrderCard(order) {
        const card = document.createElement('div');
        card.className = 'order-card';
        card.dataset.id = order.id;
        
        const statusInfo = Formatter.orderStatus(order.status);
        
        card.innerHTML = `
            <div class="order-header">
                <span class="order-no">订单号：${order.order_no}</span>
                <span class="order-status" style="color: ${statusInfo.color}">${statusInfo.text}</span>
            </div>
            
            <div class="order-content">
                <img src="${order.service?.cover_image || '../static/images/default-service.jpg'}" alt="${order.service?.name}" class="service-img">
                <div class="order-info">
                    <div class="service-name">${order.service?.name || '服务已删除'}</div>
                    <div class="order-spec">
                        <span>数量：${order.quantity}</span>
                        <span class="order-price">${Formatter.price(order.total_amount)}</span>
                    </div>
                </div>
            </div>
            
            <div class="order-footer">
                <div class="appointment-time">
                    <i class="far fa-clock"></i>
                    ${order.appointment_date} ${order.appointment_time}
                </div>
                <div class="order-actions">
                    ${this.getActionButtons(order)}
                </div>
            </div>
        `;
        
        // 绑定按钮事件
        this.bindCardEvents(card, order);
        
        return card;
    },
    
    getActionButtons(order) {
        const buttons = [];
        
        switch (order.status) {
            case 1: // 待支付
                buttons.push(`<button class="btn-pay" data-action="pay">立即支付</button>`);
                buttons.push(`<button class="btn-cancel" data-action="cancel">取消订单</button>`);
                break;
            case 2: // 已支付
                buttons.push(`<button class="btn-contact" data-action="contact">联系客服</button>`);
                buttons.push(`<button class="btn-cancel" data-action="cancel">取消订单</button>`);
                break;
            case 3: // 服务中
                buttons.push(`<button class="btn-contact" data-action="contact">联系护理师</button>`);
                break;
            case 4: // 已完成
                buttons.push(`<button class="btn-review" data-action="review">评价</button>`);
                buttons.push(`<button class="btn-complaint" data-action="complaint">投诉</button>`);
                break;
            case 5: // 已评价
                buttons.push(`<button class="btn-view-review" data-action="viewReview">查看评价</button>`);
                break;
        }
        
        buttons.push(`<button class="btn-detail" data-action="detail">详情</button>`);
        
        return buttons.join('');
    },
    
    bindCardEvents(card, order) {
        // 点击卡片查看详情
        card.addEventListener('click', (e) => {
            if (e.target.tagName === 'BUTTON') return;
            window.location.href = `./order-detail.html?id=${order.id}`;
        });
        
        // 按钮事件
        card.querySelectorAll('button').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                const action = btn.dataset.action;
                this.handleAction(action, order);
            });
        });
    },
    
    async handleAction(action, order) {
        switch (action) {
            case 'pay':
                Toast.show('跳转到支付页面...');
                window.location.href = `./payment.html?order_id=${order.id}`;
                break;
                
            case 'cancel':
                const reason = prompt('请输入取消原因（选填）：');
                if (reason !== null) {
                    try {
                        Loading.show();
                        const res = await API.orders.cancel(order.id, reason);
                        if (res.code === 200) {
                            Toast.success('订单已取消');
                            this.loadOrders(true);
                        } else {
                            Toast.error(res.message);
                        }
                    } catch (error) {
                        Toast.error('取消失败');
                    } finally {
                        Loading.hide();
                    }
                }
                break;
                
            case 'contact':
                Toast.show('正在联系客服...');
                break;
                
            case 'review':
                this.showReviewModal(order.id);
                break;
                
            case 'complaint':
                this.showComplaintModal(order.id);
                break;
                
            case 'detail':
                window.location.href = `./order-detail.html?id=${order.id}`;
                break;
        }
    },
    
    showReviewModal(orderId) {
        document.getElementById('reviewOrderId').value = orderId;
        document.getElementById('reviewModal').style.display = 'flex';
    },
    
    showComplaintModal(orderId) {
        document.getElementById('complaintOrderId').value = orderId;
        document.getElementById('complaintModal').style.display = 'flex';
    },
    
    initReviewModal() {
        const modal = document.getElementById('reviewModal');
        const stars = document.getElementById('ratingStars');
        const ratingInput = document.getElementById('ratingInput');
        
        // 星级评分
        stars.querySelectorAll('.fa-star').forEach((star, index) => {
            star.addEventListener('click', () => {
                const rating = index + 1;
                ratingInput.value = rating;
                
                stars.querySelectorAll('.fa-star').forEach((s, i) => {
                    if (i < rating) {
                        s.className = 'fas fa-star active';
                    } else {
                        s.className = 'far fa-star';
                    }
                });
            });
            
            star.addEventListener('mouseenter', () => {
                const rating = index + 1;
                stars.querySelectorAll('.fa-star').forEach((s, i) => {
                    if (i < rating) {
                        s.className = 'fas fa-star hover';
                    } else {
                        s.className = 'far fa-star';
                    }
                });
            });
        });
        
        stars.addEventListener('mouseleave', () => {
            const rating = parseInt(ratingInput.value);
            stars.querySelectorAll('.fa-star').forEach((s, i) => {
                if (i < rating) {
                    s.className = 'fas fa-star active';
                } else {
                    s.className = 'far fa-star';
                }
            });
        });
        
        // 关闭弹窗
        modal.querySelectorAll('.close-modal').forEach(btn => {
            btn.addEventListener('click', () => {
                modal.style.display = 'none';
            });
        });
        
        // 提交评价
        document.getElementById('reviewForm').addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const orderId = document.getElementById('reviewOrderId').value;
            const rating = parseInt(ratingInput.value);
            const content = e.target.content.value;
            const isAnonymous = e.target.is_anonymous.checked;
            
            try {
                Loading.show();
                const res = await API.orders.submitReview(orderId, {
                    rating,
                    content,
                    is_anonymous: isAnonymous
                });
                
                if (res.code === 200) {
                    Toast.success('评价成功');
                    modal.style.display = 'none';
                    this.loadOrders(true);
                } else {
                    Toast.error(res.message);
                }
            } catch (error) {
                Toast.error('评价失败');
            } finally {
                Loading.hide();
            }
        });
    },
    
    initComplaintModal() {
        const modal = document.getElementById('complaintModal');
        
        modal.querySelectorAll('.close-modal').forEach(btn => {
            btn.addEventListener('click', () => {
                modal.style.display = 'none';
            });
        });
        
        document.getElementById('complaintForm').addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const formData = new FormData(e.target);
            const data = Object.fromEntries(formData.entries());
            
            try {
                Loading.show();
                const res = await API.orders.submitComplaint(data);
                
                if (res.code === 200) {
                    Toast.success('投诉已提交，我们会尽快处理');
                    modal.style.display = 'none';
                    e.target.reset();
                } else {
                    Toast.error(res.message);
                }
            } catch (error) {
                Toast.error('提交失败');
            } finally {
                Loading.hide();
            }
        });
    }
};

document.addEventListener('DOMContentLoaded', () => {
    OrdersPage.init();
});