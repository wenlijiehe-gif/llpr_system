// pages/index/index.js
Page({
  data: {
    imageSrc: '', // 存储图片路径
    result: null  // 存储后端返回的结果
  },

  // 1. 点击选择图片
  chooseImage() {
    wx.chooseMedia({
      count: 1,
      mediaType: ['image'],
      sourceType: ['album', 'camera'],
      // ✨✨✨ 核心修复：强制使用原图，禁止压缩 ✨✨✨
      sizeType: ['original'], 
      success: (res) => {
        const tempPath = res.tempFiles[0].tempFilePath;
        this.setData({
          imageSrc: tempPath,
          result: null 
        });
      }
    });
  },

  // 2. 点击按钮上传
  uploadImage(e) {
    // 如果没选图，提示用户
    if (!this.data.imageSrc) {
      wx.showToast({ title: '请先拍摄照片', icon: 'none' });
      return;
    }

    const type = e.currentTarget.dataset.type; // 获取点击的是 'entry' 还是 'exit'
    
    wx.showLoading({ title: '识别中...', mask: true });

    // --- 发送请求给 Python 后端 ---
    wx.uploadFile({
      url: 'http://127.0.0.1:5000/api/mp/detect', // 你的接口地址
      filePath: this.data.imageSrc,
      name: 'file',
      formData: {
        'action_type': type
      },
      success: (res) => {
        wx.hideLoading();
        // wx.uploadFile 返回的 data 是 JSON 字符串，必须手动解析
        try {
          const data = JSON.parse(res.data);
          
          if (data.success) {
            this.setData({ result: data });
            
            // 如果是虚拟车牌，弹个窗告知
            if (data.is_virtual) {
              wx.showModal({
                title: '提示',
                content: '未识别到车牌，已生成虚拟号：' + data.plate_number,
                showCancel: false
              });
            } else {
              wx.showToast({ title: '识别成功', icon: 'success' });
            }
          } else {
            wx.showModal({ title: '失败', content: data.msg || '未知错误', showCancel: false });
          }
        } catch (err) {
          wx.showToast({ title: '解析数据失败', icon: 'error' });
          console.error(err);
        }
      },
      fail: (err) => {
        wx.hideLoading();
        wx.showModal({ 
          title: '网络错误', 
          content: '无法连接服务器，请确保Python程序已启动', 
          showCancel: false 
        });
        console.error(err);
      }
    });
  },

  // ✨✨✨ 补上这个函数，点击才有反应！ ✨✨✨
  goToMember() {
    wx.navigateTo({
      url: '/pages/member/index',
      fail: (err) => {
        // 如果跳转失败，可能是 app.json 没注册，打印错误看一看
        console.error("跳转失败，请检查 app.json", err);
        wx.showToast({ title: '页面不存在', icon: 'none' });
      }
    });
  }
})