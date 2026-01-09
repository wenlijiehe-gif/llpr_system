"""
手动注册模块 - 用于手动注册车辆信息
"""
from typing import Dict, Optional
from .data_layer import DataLayer


class ManualRegister:
    """手动注册类"""
    
    def __init__(self, data_layer: DataLayer = None):
        """
        初始化手动注册
        
        Args:
            data_layer: 数据层实例
        """
        self.data_layer = data_layer or DataLayer()
    
    def register_vehicle(self, plate_number: str, vehicle_type: str = '普通车辆',
                        owner_name: str = None, phone: str = None) -> Dict:
        """
        手动注册车辆
        
        Args:
            plate_number: 车牌号
            vehicle_type: 车辆类型
            owner_name: 车主姓名
            phone: 联系电话
            
        Returns:
            注册结果字典
        """
        # 验证车牌号
        if not plate_number or len(plate_number.strip()) == 0:
            return {
                'success': False,
                'error': '车牌号不能为空'
            }
        
        plate_number = plate_number.strip()
        
        # 检查车辆是否已存在
        existing = self.data_layer.get_vehicle(plate_number)
        if existing:
            # 更新车辆信息
            success = self.data_layer.register_vehicle(
                plate_number, vehicle_type, owner_name, phone
            )
            return {
                'success': success,
                'message': '车辆信息已更新',
                'vehicle': existing
            }
        else:
            # 注册新车辆
            success = self.data_layer.register_vehicle(
                plate_number, vehicle_type, owner_name, phone
            )
            if success:
                vehicle = self.data_layer.get_vehicle(plate_number)
                return {
                    'success': True,
                    'message': '车辆注册成功',
                    'vehicle': vehicle
                }
            else:
                return {
                    'success': False,
                    'error': '车辆注册失败'
                }
    
    def get_vehicle_info(self, plate_number: str) -> Optional[Dict]:
        """
        获取车辆信息
        
        Args:
            plate_number: 车牌号
            
        Returns:
            车辆信息字典或None
        """
        return self.data_layer.get_vehicle(plate_number)
    
    def update_vehicle_info(self, plate_number: str, vehicle_type: str = None,
                           owner_name: str = None, phone: str = None) -> Dict:
        """
        更新车辆信息
        
        Args:
            plate_number: 车牌号
            vehicle_type: 车辆类型
            owner_name: 车主姓名
            phone: 联系电话
            
        Returns:
            更新结果字典
        """
        # 获取现有信息
        existing = self.data_layer.get_vehicle(plate_number)
        if not existing:
            return {
                'success': False,
                'error': '车辆不存在'
            }
        
        # 使用新值或保留旧值
        new_type = vehicle_type if vehicle_type else existing['vehicle_type']
        new_owner = owner_name if owner_name else existing['owner_name']
        new_phone = phone if phone else existing['phone']
        
        success = self.data_layer.register_vehicle(
            plate_number, new_type, new_owner, new_phone
        )
        
        if success:
            updated = self.data_layer.get_vehicle(plate_number)
            return {
                'success': True,
                'message': '车辆信息更新成功',
                'vehicle': updated
            }
        else:
            return {
                'success': False,
                'error': '更新失败'
            }

