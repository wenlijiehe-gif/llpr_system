"""
车辆控制器模块 - 处理车辆入场/出场业务逻辑
"""
from datetime import datetime
import re
from typing import Dict, Optional, Tuple
from .data_layer import DataLayer
from .billing_service import BillingService
from .ai_service import AIService
from .image_utils import ImageUtils


class VehicleController:
    """车辆控制器类"""
    
    def __init__(self, data_layer: DataLayer = None, 
                 billing_service: BillingService = None,
                 ai_service: AIService = None,
                 image_utils: ImageUtils = None):
        """
        初始化车辆控制器
        
        Args:
            data_layer: 数据层实例
            billing_service: 计费服务实例
            ai_service: AI服务实例
            image_utils: 图片工具实例
        """
        self.data_layer = data_layer or DataLayer()
        self.billing_service = billing_service or BillingService()
        self.ai_service = ai_service
        self.image_utils = image_utils or ImageUtils()

    def _is_valid_plate_number(self, plate_number: str) -> bool:
        if not plate_number:
            return False
        plate_number = str(plate_number).strip().upper()
        return re.match(r'^[\u4e00-\u9fa5][A-Z][A-Z0-9]{5,6}$', plate_number) is not None
        
    
    def process_entry(self, image_path: str, image_filename: str) -> Dict:
        """
        处理车辆入场
        
        Args:
            image_path: 图片完整路径
            image_filename: 图片文件名
            
        Returns:
            处理结果字典
        """
        try:
            # 1. 识别车牌
            if not self.ai_service:
                return {
                    'success': False,
                    'error': 'AI服务未初始化',
                    'plate_number': None,
                    'confidence': 0.0
                }
            
            plate_number, confidence, plate_img = self.ai_service.recognize_plate(image_path)
            
            if (
                not plate_number
                or plate_number in ["未检测到车牌", "图片读取失败", "模型未加载"]
                or not self._is_valid_plate_number(plate_number)
            ):
                return {
                    'success': False,
                    'error': '车牌识别失败',
                    'plate_number': plate_number,
                    'confidence': confidence
                }
            
            # 2. 保存车牌裁剪图片
            entry_plate_image_path = None
            if plate_img is not None:
                crop_filename = self.image_utils.save_plate_crop(plate_img, image_filename)
                if crop_filename:
                    entry_plate_image_path = crop_filename
            
            # 3. 检查是否已有未出场的记录
            active_record = self.data_layer.get_active_record(plate_number)
            if active_record:
                return {
                    'success': False,
                    'error': '该车辆已在场内，请先出场',
                    'plate_number': plate_number,
                    'confidence': confidence,
                    'existing_record': active_record
                }
            
            # 4. 注册车辆（✨✨✨ 核心修复：如果车辆已存在，不要重新注册，防止覆盖会员信息 ✨✨✨）
            entry_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            # 先查询是否存在
            existing_vehicle = self.data_layer.get_vehicle(plate_number)
            if not existing_vehicle:
                # 不存在才注册为新车（默认为普通车辆）
                self.data_layer.register_vehicle(plate_number)
                print(f"🆕 新车注册: {plate_number}")
            else:
                print(f"ℹ️ 已知车辆入场: {plate_number} (类型: {existing_vehicle.get('vehicle_type')})")
            
            # 5. 创建入场记录
            record_id = self.data_layer.create_entry_record(
                plate_number=plate_number,
                entry_time=entry_time,
                entry_image_path=image_filename,
                entry_plate_image_path=entry_plate_image_path,
                recognition_confidence=confidence
            )
            
            if not record_id:
                return {
                    'success': False,
                    'error': '创建入场记录失败',
                    'plate_number': plate_number,
                    'confidence': confidence
                }
            
            # 6. 计算当前费用（入场时费用为0）
            fee_info = self.billing_service.get_fee_info(entry_time, plate_number=plate_number)
            
            return {
                'success': True,
                'plate_number': plate_number,
                'confidence': confidence,
                'entry_time': entry_time,
                'entry_image_path': image_filename,
                'entry_plate_image_path': entry_plate_image_path,
                'record_id': record_id,
                'fee': fee_info['fee'],
                'duration_minutes': fee_info['duration_minutes'],
                'status': fee_info['status'],
                'fee_display': fee_info['fee_display']
            }
        except Exception as e:
            print(f"处理入场失败: {e}")
            return {
                'success': False,
                'error': f'处理失败: {str(e)}',
                'plate_number': None,
                'confidence': 0.0
            }
    
    def process_exit(self, image_path: str, image_filename: str) -> Dict:
        """
        处理车辆出场
        
        Args:
            image_path: 图片完整路径
            image_filename: 图片文件名
            
        Returns:
            处理结果字典
        """
        try:
            # 1. 识别车牌
            if not self.ai_service:
                return {
                    'success': False,
                    'error': 'AI服务未初始化',
                    'plate_number': None,
                    'confidence': 0.0
                }
            
            plate_number, confidence, plate_img = self.ai_service.recognize_plate(image_path)
            
            if (
                not plate_number
                or plate_number in ["未检测到车牌", "图片读取失败", "模型未加载"]
                or not self._is_valid_plate_number(plate_number)
            ):
                return {
                    'success': False,
                    'error': '车牌识别失败',
                    'plate_number': plate_number,
                    'confidence': confidence
                }
            
            # 2. 保存车牌裁剪图片
            exit_plate_image_path = None
            if plate_img is not None:
                crop_filename = self.image_utils.save_plate_crop(plate_img, image_filename)
                if crop_filename:
                    exit_plate_image_path = crop_filename
            
            # 3. 查找未出场的记录
            active_record = self.data_layer.get_active_record(plate_number)
            if not active_record:
                return {
                    'success': False,
                    'error': '未找到该车辆的入场记录',
                    'plate_number': plate_number,
                    'confidence': confidence
                }
            
            # 4. 计算费用
            exit_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            # 传入车牌号，确保计费时能查到会员信息
            fee_info = self.billing_service.get_fee_info(
                active_record['entry_time'], 
                exit_time,
                plate_number=plate_number
            )
            
            # 5. 更新出场记录
            success = self.data_layer.update_exit_record(
                record_id=active_record['id'],
                exit_time=exit_time,
                exit_image_path=image_filename,
                exit_plate_image_path=exit_plate_image_path,
                duration_minutes=fee_info['duration_minutes'],
                fee=fee_info['fee']
            )
            
            if not success:
                return {
                    'success': False,
                    'error': '更新出场记录失败',
                    'plate_number': plate_number,
                    'confidence': confidence
                }
            
            return {
                'success': True,
                'plate_number': plate_number,
                'confidence': confidence,
                'entry_time': active_record['entry_time'],
                'exit_time': exit_time,
                'entry_image_path': active_record['entry_image_path'],
                'exit_image_path': image_filename,
                'entry_plate_image_path': active_record['entry_plate_image_path'],
                'exit_plate_image_path': exit_plate_image_path,
                'fee': fee_info['fee'],
                'duration_minutes': fee_info['duration_minutes'],
                'status': fee_info['status'],
                'fee_display': fee_info['fee_display']
            }
        except Exception as e:
            print(f"处理出场失败: {e}")
            return {
                'success': False,
                'error': f'处理失败: {str(e)}',
                'plate_number': None,
                'confidence': 0.0
            }
    
    def get_record_info(self, record_id: int) -> Optional[Dict]:
        """
        获取记录信息
        
        Args:
            record_id: 记录ID
            
        Returns:
            记录信息字典或None
        """
        return self.data_layer.get_record_by_id(record_id)
