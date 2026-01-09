"""
计费服务模块 - 负责停车费用计算 (升级版)
包含：会员权益、单日封顶、跨天计算
"""
from datetime import datetime
import math
from typing import Dict, Tuple, Optional

class BillingService:
    """计费服务类"""
    
    def __init__(self, 
                 free_duration_minutes: int = 15, 
                 hourly_rate: float = 5.0,
                 daily_cap: float = 50.0):
        """
        初始化计费服务
        
        Args:
            free_duration_minutes: 基础免费时长（分钟）
            hourly_rate: 基础每小时费率（元）
            daily_cap: 24小时内最高封顶费用（元）
        """
        self.base_free_minutes = free_duration_minutes
        self.base_hourly_rate = hourly_rate
        self.daily_cap = daily_cap

        # ==========================================
        # 模拟数据库：会员信息 (真实项目中应从数据库读取)
        # ==========================================
        self.member_db = {
            "湘A88888": {"type": "PLATINUM", "discount": 0.0, "extra_free": 0},   # 白金会员：免费 (折扣0.0表示0折)
            "湘A66666": {"type": "GOLD", "discount": 0.5, "extra_free": 30},      # 金卡会员：5折 + 额外30分钟免费
            "湘A55555": {"type": "SILVER", "discount": 0.8, "extra_free": 15},    # 银卡会员：8折 + 额外15分钟免费
        }

    def _get_member_info(self, plate_number: str) -> dict:
        """从数据库查询会员信息"""
        default_info = {"type": "REGULAR", "discount": 1.0, "extra_free": 0}
        
        if not plate_number: return default_info

        # --- 🔴 连接数据库查询 ---
        try:
            from modules import DataLayer
            dl = DataLayer() # 这里会自动连到 database/parking.db
            vehicle = dl.get_vehicle(plate_number) # 这是 data_layer 里已有的方法
            
            if vehicle:
                v_type = vehicle.get('vehicle_type', '普通车辆')
                
                # 根据数据库里的类型映射权益
                if v_type == 'PLATINUM':
                    return {"type": "PLATINUM", "discount": 0.0, "extra_free": 0}
                elif v_type == 'GOLD':
                    return {"type": "GOLD", "discount": 0.5, "extra_free": 30}
                elif v_type == 'SILVER':
                    return {"type": "SILVER", "discount": 0.8, "extra_free": 15}
                    
        except Exception as e:
            print(f"查询会员数据库失败: {e}")
            
        return default_info

    def calculate_fee(self, entry_time_str: str, exit_time_str: str = None, plate_number: str = "") -> Tuple[float, int, str]:
        """
        计算停车费用 (核心逻辑)
        
        Args:
            entry_time_str: 入场时间
            exit_time_str: 出场时间
            plate_number: 车牌号 (用于查询会员)
            
        Returns:
            (最终费用, 总停车分钟数, 状态描述)
        """
        try:
            # 1. 解析时间
            entry_time = datetime.strptime(entry_time_str, '%Y-%m-%d %H:%M:%S')
            exit_time = datetime.strptime(exit_time_str, '%Y-%m-%d %H:%M:%S') if exit_time_str else datetime.now()
            
            # 2. 计算总时长
            total_duration = exit_time - entry_time
            total_minutes = int(total_duration.total_seconds() / 60)
            
            if total_minutes <= 0:
                return 0.0, 0, "时长异常"

            # 3. 获取会员权益
            member_info = self._get_member_info(plate_number)
            member_type = member_info['type']
            discount_rate = member_info['discount'] # 折扣率 (1.0原价, 0.0免费)
            
            # 计算实际享有的免费时长 = 基础免费 + 会员赠送
            effective_free_minutes = self.base_free_minutes + member_info['extra_free']

            # 4. 判断是否在免费时长内
            if total_minutes <= effective_free_minutes:
                status = f"时长{total_minutes}分, 会员{member_type}免费期({effective_free_minutes}分)内"
                return 0.0, total_minutes, status
            
            # 如果是白金会员（折扣率为0），直接免费
            if discount_rate == 0.0:
                return 0.0, total_minutes, f"尊贵{member_type}会员, 停车免费"

            # 5. 计算计费时长 (总时长 - 免费时长)
            # 策略：超过免费时长后，是按全部时间算，还是减去免费时间？这里采用“减去免费时间”策略
            billable_minutes = total_minutes - effective_free_minutes
            
            # 6. 复杂计费逻辑：处理跨天和封顶
            # 将时长分为：几天 + 剩余小时
            days = billable_minutes // (24 * 60)
            remaining_minutes = billable_minutes % (24 * 60)
            
            # 计算剩余不足一天的部分的费用
            remaining_hours = math.ceil(remaining_minutes / 60.0) # 向上取整
            current_day_fee = remaining_hours * self.base_hourly_rate
            
            # 触发单日封顶逻辑
            if current_day_fee > self.daily_cap:
                current_day_fee = self.daily_cap
            
            # 基础总费用 = (整天数 * 每天封顶) + (剩余部分的费用)
            base_total_fee = (days * self.daily_cap) + current_day_fee
            
            # 7. 应用会员折扣
            final_fee = base_total_fee * discount_rate
            final_fee = round(final_fee, 2) # 保留两位小数

            # 8. 生成状态描述
            status_parts = [f"时长{total_minutes}分"]
            if member_type != "REGULAR":
                status_parts.append(f"[{member_type}]")
            if days > 0:
                status_parts.append(f"跨{days}天")
            
            status_parts.append(f"原价{base_total_fee:.2f}元")
            if discount_rate < 1.0:
                status_parts.append(f"折后{final_fee:.2f}元")
            else:
                status_parts.append(f"需付{final_fee:.2f}元")
                
            return final_fee, total_minutes, ", ".join(status_parts)

        except Exception as e:
            print(f"计费计算出错: {e}")
            return 0.0, 0, "系统计费错误"

    def get_fee_info(self, entry_time_str: str, exit_time_str: str = None, plate_number: str = "") -> Dict:
        """获取详细费用API返回格式"""
        fee, duration, status = self.calculate_fee(entry_time_str, exit_time_str, plate_number)
        
        member_info = self._get_member_info(plate_number)
        
        return {
            'fee': fee,
            'duration_minutes': duration,
            'status': status,
            'is_member': member_info['type'] != 'REGULAR',
            'member_type': member_info['type'],
            'hourly_rate': self.base_hourly_rate,
            'fee_display': '免费' if fee == 0 else f'¥{fee}',
            'plate_number': plate_number
        }