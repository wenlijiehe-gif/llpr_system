Page({
  data: {
    types: ['GOLD (金卡)', 'PLATINUM (白金)', 'SILVER (银卡)', '普通车辆'],
    typeValues: ['GOLD', 'PLATINUM', 'SILVER', '普通车辆'],
    typeIndex: 0,
    plateNumber: '',
    ownerName: ''
  },

  bindPlateInput(e) { this.setData({ plateNumber: e.detail.value }) },
  bindNameInput(e) { this.setData({ ownerName: e.detail.value }) },
  bindTypeChange(e) { this.setData({ typeIndex: e.detail.value }) },

  submitMember() {
    if (!this.data.plateNumber) {
      wx.showToast({ title: '请输入车牌', icon: 'none' });
      return;
    }

    wx.request({
      url: 'http://127.0.0.1:5000/api/register_member', // 确保后端已启动
      method: 'POST',
      data: {
        plate_number: this.data.plateNumber,
        vehicle_type: this.data.typeValues[this.data.typeIndex],
        owner_name: this.data.ownerName
      },
      success: (res) => {
        if (res.data.success) {
          wx.showModal({ title: '成功', content: '会员权益已生效！', showCancel: false });
        } else {
          wx.showToast({ title: '失败: ' + res.data.msg, icon: 'none' });
        }
      },
      fail: () => {
        wx.showToast({ title: '连接服务器失败', icon: 'none' });
      }
    })
  }
})