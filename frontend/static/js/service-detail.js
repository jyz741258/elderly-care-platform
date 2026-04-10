const ServiceDetailPage = {
    serviceId: null,
    serviceData: null,
    selectedAddress: null,
    selectedTimeSlot: null,
    
    async init() {
        // 获取URL参数
        const params = new URLSearchParams(window.location.search);
        this.serviceId = params.get('id');
        
        if (!this.serviceId) {
            Toast.error('服务不存在');
            setTimeout(() => window.history.back(), 1500);
            return;
        }
        
        await this.loadServiceDetail();
        this.bindEvents();
    },
    
    async loadServiceDetail() {
        try {
            const res = await API.services.getDetail(this.serviceId);
            
            if (res.code === 200) {
                this.serviceData = res.data;
                this.renderDetail();
                document.getElementById('bottomAction').style.display = 'flex';
            } else {
                Toast.error(res.message);
            }
        } catch (error) {
            Toast.error('加载服务详情失败');
        }
    },
    
    renderDetail() {
        const container = document.getElementById('detailContent');
        const data = this.serviceData;
        
        container.innerHTML = `
            <div class="service-gallery">
                <img src="${data.cover_image || '../static/images/default-service.jpg'}" alt="${data.name}">
            </div>
            
            <div class="service-basic-info">
                <h2 class="service-name">${data.name}</h2>
                <div class="service-price-box">
                    <span class="current-price">${Formatter.price(data.price)}</span>
                    <span class="price-unit">/${data.unit}</span>
                </div>
                <div class="service-meta">
                    <span><i class="far fa-clock"></i> 约${data.duration}分钟</span>
                    <span><i class="far fa-check-circle"></i> 已服务1000+次</span>
                </div>
            </div>
            
            <div class="service-section">
                <h3>服务说明</h3>
                <p class="service-desc">${data.description || '专业的老年护理服务，由经验丰富的护理人员提供上门服务。'}</p>
            </div>
            
            <div class="service-section">
                <h3>适用人群</h3>
                <p>${data.suitable_for || '适合需要居家护理的老年人'}</p>
            </div>
            
            <div class="service-section">
                <h3>注意事项</h3>
                <p class="precautions">${data.precautions || '1. 请提前准备好相关物品\n2. 保持通讯畅通\n3. 如有特殊情况请提前告知'}</p>
            </div>
            
            <div class="service-section">
                <h3>服务标签</h3>
                <div class="tag-list">
                    ${(data.tags || ['专业护理', '上门服务', '经验丰富']).map(tag => `
                        <span class="tag">${tag}</span>
                    `).join('')}
                </div>
            </div>
        `;
        
        // 更新底部预约按钮价格
        this.updateBookingInfo();
    },
    
    updateBookingInfo() {
        const quantity = document.getElementById('quantity')?.value || 1;
        const totalPrice = this.serviceData.price * quantity;
        document.getElementById('totalPrice').textContent = Formatter.price(totalPrice);
    },
    
    bindEvents() {
        // 返回按钮
        document.querySelector('.back-btn')?.addEventListener('click', () => {
            window.history.back();
        });
        
        // 预约按钮
        document.getElementById('bookBtn')?.addEventListener('click', () => {
            if (!checkAuth()) return;
            this.showBookingModal();
        });
        
        // 预约弹窗
        this.initBookingModal();
    },
    
    async showBookingModal() {
        const modal = document.getElementById('bookingModal');
        
        // 设置服务信息
        document.getElementById('bookingServiceInfo').innerHTML = `
            <img src="${this.serviceData.cover_image || '../static/images/default-service.jpg'}" alt="${this.serviceData.name}">
            <div class="info-text">
                <div class="name">${this.serviceData.name}</div>
                <div class="price">${Formatter.price(this.serviceData.price)}/${this.serviceData.unit}</div>
            </div>
        `;
        
        // 设置单位
        document.getElementById('unitText').textContent = this.serviceData.unit;
        
        // 设置最小日期为明天
        const tomorrow = new Date();
        tomorrow.setDate(tomorrow.getDate() + 1);
        const dateInput = document.getElementById('appointmentDate');
        dateInput.min = tomorrow.toISOString().split('T')[0];
        dateInput.value = tomorrow.toISOString().split('T')[0];
        
        // 生成时间段
        this.generateTimeSlots();
        
        // 加载地址
        await this.loadAddresses();
        
        modal.style.display = 'flex';
    },
    
    generateTimeSlots() {
        const slots = ['09:00', '10:00', '11:00', '14:00', '15:00', '16:00', '17:00'];
        const container = document.getElementById('timeSlots');
        
        container.innerHTML = slots.map(time => `
            <span class="time-slot" data-time="${time}">${time}</span>
        `).join('');
        
        // 绑定时间选择事件
        container.querySelectorAll('.time-slot').forEach(slot => {
            slot.addEventListener('click', () => {
                container.querySelectorAll('.time-slot').forEach(s => s.classList.remove('active'));
                slot.classList.add('active');
                this.selectedTimeSlot = slot.dataset.time;
                document.getElementById('appointmentTime').value = this.selectedTimeSlot;
            });
        });
    },
    
    async loadAddresses() {
        try {
            const res = await API.user.getAddresses();
            if (res.code === 200 && res.data.length > 0) {
                this.selectedAddress = res.data.find(addr => addr.is_default) || res.data[0];
                this.updateSelectedAddress();
                this.renderAddressList(res.data);
            }
        } catch (error) {
            console.error('Load addresses failed:', error);
        }
    },
    
    updateSelectedAddress() {
        if (this.selectedAddress) {
            const span = document.getElementById('selectedAddress');
            span.textContent = `${this.selectedAddress.full_address} ${this.selectedAddress.contact_name} ${this.selectedAddress.contact_phone}`;
        }
    },
    
    renderAddressList(addresses) {
        const container = document.getElementById('addressList');
        
        container.innerHTML = addresses.map(addr => `
            <div class="address-item ${addr.id === this.selectedAddress?.id ? 'active' : ''}" data-id="${addr.id}">
                <div class="address-info">
                    <div class="address-header">
                        <span class="contact">${addr.contact_name} ${Formatter.phone(addr.contact_phone)}</span>
                        ${addr.is_default ? '<span class="default-tag">默认</span>' : ''}
                    </div>
                    <div class="address-detail">${addr.full_address}</div>
                </div>
                <i class="fas fa-check-circle select-icon"></i>
            </div>
        `).join('');
        
        // 绑定选择事件
        container.querySelectorAll('.address-item').forEach(item => {
            item.addEventListener('click', () => {
                const id = parseInt(item.dataset.id);
                this.selectedAddress = addresses.find(addr => addr.id === id);
                this.updateSelectedAddress();
                
                // 关闭地址弹窗
                document.getElementById('addressModal').style.display = 'none';
            });
        });
    },
    
    initBookingModal() {
        const modal = document.getElementById('bookingModal');
        const addressModal = document.getElementById('addressModal');
        
        // 地址选择器点击
        document.getElementById('addressSelector')?.addEventListener('click', async () => {
            const res = await API.user.getAddresses();
            if (res.code === 200) {
                this.renderAddressList(res.data);
                addressModal.style.display = 'flex';
            }
        });
        
        // 数量加减
        document.getElementById('decreaseQty')?.addEventListener('click', () => {
            const input = document.getElementById('quantity');
            let val = parseInt(input.value);
            if (val > 1) {
                input.value = --val;
                this.updateBookingInfo();
            }
        });
        
        document.getElementById('increaseQty')?.addEventListener('click', () => {
            const input = document.getElementById('quantity');
            let val = parseInt(input.value);
            if (val < 10) {
                input.value = ++val;
                this.updateBookingInfo();
            }
        });
        
        // 关闭弹窗
        modal.querySelectorAll('.close-modal').forEach(btn => {
            btn.addEventListener('click', () => {
                modal.style.display = 'none';
                addressModal.style.display = 'none';
            });
        });
        
        // 提交预约
        document.getElementById('bookingForm')?.addEventListener('submit', async (e) => {
            e.preventDefault();
            
            if (!this.selectedAddress) {
                Toast.error('请选择服务地址');
                return;
            }
            
            if (!this.selectedTimeSlot) {
                Toast.error('请选择预约时间');
                return;
            }
            
            const formData = new FormData(e.target);
            const data = {
                service_id: this.serviceId,
                address_id: this.selectedAddress.id,
                appointment_date: formData.get('appointment_date'),
                appointment_time: this.selectedTimeSlot,
                quantity: parseInt(formData.get('quantity')),
                remark: formData.get('remark')
            };
            
            try {
                Loading.show();
                const res = await API.orders.create(data);
                
                if (res.code === 200) {
                    Toast.success('预约成功！');
                    modal.style.display = 'none';
                    
                    // 跳转到订单详情
                    setTimeout(() => {
                        window.location.href = `./order-detail.html?id=${res.data.order_id}`;
                    }, 1000);
                } else {
                    Toast.error(res.message);
                }
            } catch (error) {
                Toast.error('预约失败，请稍后重试');
            } finally {
                Loading.hide();
            }
        });
        
        // 新增地址
        document.getElementById('addAddressBtn')?.addEventListener('click', () => {
            window.location.href = './address-edit.html?return=booking';
        });
    }
};

document.addEventListener('DOMContentLoaded', () => {
    ServiceDetailPage.init();
});