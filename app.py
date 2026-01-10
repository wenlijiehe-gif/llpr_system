import os
from flask import Flask, render_template, request, redirect, url_for, jsonify, send_from_directory
import warnings
import uuid
import random
import string
from datetime import datetime
import sqlite3

# 忽略 NumPy 2.0 可能产生的一些无害警告
warnings.filterwarnings("ignore")

# 导入modules
from modules import AIService, ImageUtils, VehicleController, BillingService

app = Flask(__name__)
# 配置上传文件夹
app.config['UPLOAD_FOLDER'] = 'static/uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# 配置免费停车时长（单位：分钟），默认 15 分钟
app.config['FREE_DURATION_MINUTES'] = 15

# ==========================================
# 1. 初始化服务
# ==========================================
print("🚀 正在初始化系统服务...")

# 初始化AI服务
# 确保 static/weights/best.pt 存在，否则可能会报错
yolo_path = os.path.join('static', 'weights', 'best.pt')
ai_service = AIService(yolo_model_path=yolo_path, use_ocr=True)

# 初始化图片工具
image_utils = ImageUtils(upload_folder=app.config['UPLOAD_FOLDER'])

# 初始化计费服务（使用配置的免费时长）
billing_service = BillingService(free_duration_minutes=app.config['FREE_DURATION_MINUTES'])

# 初始化车辆控制器
vehicle_controller = VehicleController(
    ai_service=ai_service,
    image_utils=image_utils,
    billing_service=billing_service
)

print("✅ 系统初始化完成")

# ==========================================
# 2. Web 页面路由 (网页端)
# ==========================================

@app.route('/')
def index():
    """首页"""
    return render_template('index.html')

# ✨✨✨ 新增：搜索页面路由 (防止点击放大镜报错) ✨✨✨
@app.route('/search')
def search_page():
    # 暂时重用 records.html，或者你可以写一个 search.html
    return render_template('records.html')

@app.route('/history')
def history_page():
    """停车记录可视化的页面"""
    return render_template('records.html')

@app.route('/detect', methods=['POST'])
def detect():
    """网页端处理识别请求"""
    if 'image' not in request.files:
        return redirect(url_for('index'))
    
    file = request.files['image']
    action_type = request.form.get('action_type', 'entry')  # entry 或 exit
    
    if file.filename == '':
        return redirect(url_for('index'))
    
    if not image_utils.validate_image(file):
        return render_template('result.html', 
                             error='无效的图片文件',
                             action_type=action_type)
    
    # 保存上传的图片
    filename, filepath = image_utils.save_uploaded_image(file)
    if not filename:
        return render_template('result.html',
                             error='图片保存失败',
                             action_type=action_type)
    
    # 根据操作类型处理
    if action_type == 'entry':
        result = vehicle_controller.process_entry(filepath, filename)
    else:  # exit
        result = vehicle_controller.process_exit(filepath, filename)
    
    # 准备模板数据
    template_data = {
        'action_type': action_type,
        'success': result.get('success', False),
        'error': result.get('error'),
        'plate_number': result.get('plate_number', ''),
        'confidence': f"{result.get('confidence', 0.0):.2f}",
        'entry_time': result.get('entry_time', ''),
        'exit_time': result.get('exit_time', ''),
        'fee': result.get('fee', 0.0),
        'fee_display': result.get('fee_display', '免费'),
        'duration_minutes': result.get('duration_minutes', 0),
        'status': result.get('status', ''),
    }
    
    # 设置图片路径用于前端显示
    if action_type == 'entry':
        template_data['image_filename'] = result.get('entry_image_path', filename)
        template_data['plate_image_filename'] = result.get('entry_plate_image_path', '')
    else:
        template_data['image_filename'] = result.get('exit_image_path', filename)
        template_data['plate_image_filename'] = result.get('exit_plate_image_path', '')
        template_data['entry_image_filename'] = result.get('entry_image_path', '')
    
    return render_template('result.html', **template_data)

@app.route('/api/records', methods=['GET'])
def get_records():
    """获取停车记录API"""
    from modules import DataLayer
    data_layer = DataLayer()
    limit = request.args.get('limit', 100, type=int)
    records = data_layer.get_all_records(limit=limit)
    return jsonify({'success': True, 'records': records})

@app.route('/camera-test')
def camera_test():
    """摄像头测试页面"""
    return send_from_directory('.', 'camera_test.html')


# ==========================================
# 3. 小程序专用 API (核心逻辑)
# ==========================================

@app.route('/api/mp/detect', methods=['POST'])
def mp_detect():
    """
    小程序上传图片识别接口
    包含：自动生成虚拟车牌、自动查询会员等级、数据库补录
    """
    if 'file' not in request.files:
        return jsonify({'success': False, 'msg': '未找到上传的文件'})
    
    file = request.files['file']
    action_type = request.form.get('action_type', 'entry') 
    
    if file.filename == '':
        return jsonify({'success': False, 'msg': '文件名为空'})

    # 1. 保存图片 (ImageUtils 已修复自动旋转问题)
    filename, filepath = image_utils.save_uploaded_image(file)
    if not filename:
        return jsonify({'success': False, 'msg': '图片保存失败'})

    # 2. 调用核心识别逻辑
    if action_type == 'entry':
        result = vehicle_controller.process_entry(filepath, filename)
    else:
        result = vehicle_controller.process_exit(filepath, filename)

    print(f"🧐 AI 原始返回结果: {result}")

    # 3. 虚拟车牌与数据库补录逻辑
    final_plate = result.get('plate_number')
    is_virtual = False
    
    # 判断是否需要生成虚拟车牌
    # 条件：没有车牌 OR 成功标志为False OR 识别结果包含"未检测/未知/失败"
    # 1. 先看看是不是因为"重复入场"导致的失败
    error_msg = result.get('error', '')
    is_duplicate_entry = '已在场内' in error_msg

    # 2. 只有当：(没车牌 OR (失败了 AND 不是重复入场)) 时，才生成虚拟号
    needs_virtual = (
        (not final_plate or '未检测' in str(final_plate) or '未知' in str(final_plate))
        or (not result.get('success') and not is_duplicate_entry)
    )

    if needs_virtual:
        # 生成虚拟号: 临 + 分秒 + 随机字母
        time_part = datetime.now().strftime('%M%S') 
        random_part = ''.join(random.choices(string.ascii_uppercase, k=2))
        virtual_plate = f"临{time_part}{random_part}"
        
        print(f"⚠️ 识别失败 (原结果: {final_plate})，已生成虚拟车牌: {virtual_plate}")
        
        result['plate_number'] = virtual_plate
        final_plate = virtual_plate
        is_virtual = True
        
        # 数据库补录虚拟号 (防止数据库中没有记录)
        try:
            # 智能查找数据库路径
            possible_paths = ['database/parking.db', 'instance/parking.db', 'parking.db', 'data.db']
            real_db_path = 'database/parking.db' # 默认
            for path in possible_paths:
                if os.path.exists(path):
                    real_db_path = path
                    break
            
            with sqlite3.connect(real_db_path, timeout=10) as conn:
                cursor = conn.cursor()
                # 尝试更新现有记录（如果有），如果没有则插入新记录
                # 这里的逻辑是：process_entry 可能已经插入了一条记录但是车牌是空的或者错误的，我们需要修正它
                # 根据图片路径匹配记录
                sql_update = "UPDATE parking_records SET plate_number = ? WHERE entry_image_path LIKE ?"
                cursor.execute(sql_update, (virtual_plate, f"%{filename}%"))
                
                if cursor.rowcount == 0:
                    # 如果没找到记录更新，说明 process_entry 可能完全失败了，手动插入一条
                    print("ℹ️ 补录新记录到数据库...")
                    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    new_image_path = f"static/uploads/{filename}" # 确保路径格式正确
                    sql_insert = '''INSERT INTO parking_records 
                                  (plate_number, entry_time, entry_image_path, status, duration_minutes, fee) 
                                  VALUES (?, ?, ?, 'parking', 0, 0)'''
                    cursor.execute(sql_insert, (virtual_plate, current_time, new_image_path))
                    conn.commit()
                else:
                    print("✅ 已更新数据库中的虚拟车牌记录")
                    conn.commit()
        except Exception as e:
            print(f"❌ 数据库补录失败: {e}")

    # ==========================================
    # 🔥 【核心修复】 查询会员身份
    # ==========================================
    member_type = '普通车辆' # 默认为普通
    try:
        if final_plate and not is_virtual:
            # 只有真实车牌才去查会员表
            from modules import DataLayer
            dl = DataLayer()
            vehicle_info = dl.get_vehicle(final_plate)
            if vehicle_info:
                member_type = vehicle_info.get('vehicle_type', '普通车辆')
                print(f"DEBUG: 查到会员信息 -> {final_plate} 是 {member_type}")
    except Exception as e:
        print(f"查询会员失败: {e}")

    # ... (生成虚拟车牌的逻辑之后) ...

    # 如果是“重复入场”错误，我们要保留 success=False，让小程序弹窗报错
    # 否则，为了显示虚拟车牌，我们强制 success=True
    
    final_success = True # 默认强制成功(为了显示结果)
    
    if not result.get('success'):
        if is_duplicate_entry:
            final_success = False # 这种情况要报错，不要强制成功
        elif not is_virtual:
            final_success = False # 其他识别失败且没生成虚拟号的情况，也报错

    # 4. 返回 JSON
    return jsonify({
        'success': final_success, 
        'msg': error_msg if not final_success else '', # 把错误信息传回去
        'plate_number': final_plate,
        'is_virtual': is_virtual,
        'member_type': member_type,
        'fee': result.get('fee', 0),
        'duration': result.get('duration_minutes', 0),
        'status': result.get('status', '等待入场'),
        'image_url': f"/static/uploads/{filename}" 
    })

# ==========================================
# 4. 会员管理 API
# ==========================================

@app.route('/api/register_member', methods=['POST'])
def register_member():
    """注册/更新会员接口"""
    try:
        data = request.json
        plate_number = data.get('plate_number')
        member_type = data.get('vehicle_type', '普通车辆') # 存入: GOLD, PLATINUM, SILVER 等
        owner_name = data.get('owner_name', '')
        phone = data.get('phone', '')

        if not plate_number:
            return jsonify({'success': False, 'msg': '车牌号不能为空'})

        # 调用 DataLayer 写入数据库
        from modules import DataLayer
        dl = DataLayer()
        
        success = dl.register_vehicle(
            plate_number=plate_number,
            vehicle_type=member_type,
            owner_name=owner_name,
            phone=phone
        )

        if success:
            return jsonify({'success': True, 'msg': f'会员 {plate_number} 注册成功'})
        else:
            return jsonify({'success': False, 'msg': '数据库写入失败'})

    except Exception as e:
        print(f"注册会员报错: {e}")
        return jsonify({'success': False, 'msg': str(e)})


@app.route('/api/manual_plate_entry', methods=['POST'])
def manual_plate_entry():
    """手动录入车牌号接口 - 智能判断入场/出场"""
    try:
        data = request.json
        plate_number = data.get('plate_number', '').strip().upper()
        manual_input = data.get('manual_input', False)
        original_plate = data.get('original_plate', '')
        from_error_page = data.get('from_error_page', False)

        if not plate_number:
            return jsonify({'success': False, 'message': '车牌号不能为空'})

        # 验证车牌号格式
        import re
        if not re.match(r'^[\u4e00-\u9fa5][A-Z][A-Z0-9]{4,5}[A-Z0-9]?$', plate_number):
            return jsonify({'success': False, 'message': '车牌号格式不正确'})

        print(f"🔧 手动录入车牌号: {plate_number} (原识别: {original_plate})")

        from modules import DataLayer
        dl = DataLayer()

        # 🚀 核心改进：根据车牌实际状态智能判断操作
        vehicle_status = dl.get_vehicle_status(plate_number)
        print(f"📊 车辆状态查询结果: {vehicle_status['status']} - {vehicle_status['message']}")

        # 注册车辆（如果不存在）
        existing_vehicle = dl.get_vehicle(plate_number)
        if not existing_vehicle:
            dl.register_vehicle(plate_number)
            print(f"🆕 注册新车辆: {plate_number}")

        from datetime import datetime
        current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # 根据车辆状态决定操作
        if vehicle_status['status'] == 'not_found' or vehicle_status['status'] == 'exited':
            # 🚗 车辆不在场内，执行入场操作
            print(f"🚗 车辆 {plate_number} 不在场内，执行入场操作")

            record_id = dl.create_entry_record(
                plate_number=plate_number,
                entry_time=current_time,
                entry_image_path='',  # 手动录入没有图片
                entry_plate_image_path='',
                recognition_confidence=1.0  # 手动录入置信度为100%
            )

            if record_id:
                message = f'✅ 车牌号 {plate_number} 入场成功'
                if vehicle_status['status'] == 'exited':
                    message += f'\n📅 上次出场时间：{vehicle_status["latest_record"]["exit_time"]}'

                print(f"✅ 手动录入入场成功: {plate_number}")
                return jsonify({
                    'success': True,
                    'message': message,
                    'record_id': record_id,
                    'action': 'entry',
                    'vehicle_status': vehicle_status['status'],
                    'previous_exit': vehicle_status['latest_record']['exit_time'] if vehicle_status['latest_record'] else None
                })
            else:
                return jsonify({'success': False, 'message': '创建入场记录失败'})

        elif vehicle_status['status'] == 'parked':
            # 🚪 车辆在场内，执行出场操作
            print(f"🚪 车辆 {plate_number} 在场内，执行出场操作")

            active_record = vehicle_status['latest_record']

            # 计算费用
            from modules import BillingService
            billing_service = BillingService()

            fee_info = billing_service.get_fee_info(
                active_record['entry_time'],
                current_time,
                plate_number=plate_number
            )

            # 更新出场记录
            success = dl.update_exit_record(
                record_id=active_record['id'],
                exit_time=current_time,
                exit_image_path='',
                exit_plate_image_path='',
                duration_minutes=fee_info['duration_minutes'],
                fee=fee_info['fee']
            )

            if success:
                message = f'✅ 车牌号 {plate_number} 出场成功\n'
                message += f'⏰ 停车时长：{fee_info["duration_minutes"]}分钟\n'
                message += f'💰 停车费用：{fee_info["fee_display"]}'

                print(f"✅ 手动录入出场成功: {plate_number}")
                return jsonify({
                    'success': True,
                    'message': message,
                    'fee': fee_info['fee'],
                    'fee_display': fee_info['fee_display'],
                    'duration': fee_info['duration_minutes'],
                    'action': 'exit',
                    'vehicle_status': vehicle_status['status'],
                    'entry_time': active_record['entry_time']
                })
            else:
                return jsonify({'success': False, 'message': '更新出场记录失败'})

        else:
            # 错误状态
            return jsonify({
                'success': False,
                'message': f'查询车辆状态失败: {vehicle_status["message"]}'
            })

    except Exception as e:
        print(f"手动录入车牌号失败: {e}")
        return jsonify({'success': False, 'message': f'操作失败: {str(e)}'})


if __name__ == '__main__':
    print("------------------------------------------------")
    print("🟢 系统启动中...")
    print("👉 请访问: https://175.178.165.140:5000")
    print("------------------------------------------------")
    # host='0.0.0.0' 允许局域网访问
    app.run(host='0.0.0.0', port=5000, debug=False,ssl_context='adhoc')