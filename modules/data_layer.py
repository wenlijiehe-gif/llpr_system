"""
数据层模块 - 负责数据库操作
"""
import sqlite3
import os
from datetime import datetime
from typing import Optional, List, Dict, Tuple


class DataLayer:
    """数据访问层，处理所有数据库操作"""
    
    def __init__(self, db_path: str = 'database/parking.db'):
        """
        初始化数据层
        
        Args:
            db_path: 数据库文件路径
        """
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._init_database()
    
    def _get_connection(self):
        """获取数据库连接"""
        return sqlite3.connect(self.db_path)
    
    def _init_database(self):
        """初始化数据库表结构"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # 车辆信息表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS vehicles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plate_number TEXT UNIQUE NOT NULL,
                vehicle_type TEXT DEFAULT '普通车辆',
                owner_name TEXT,
                phone TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 停车记录表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS parking_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plate_number TEXT NOT NULL,
                entry_time TEXT NOT NULL,
                exit_time TEXT,
                entry_image_path TEXT,
                exit_image_path TEXT,
                entry_plate_image_path TEXT,
                exit_plate_image_path TEXT,
                recognition_confidence REAL,
                duration_minutes INTEGER,
                fee REAL DEFAULT 0.0,
                status TEXT DEFAULT 'parking',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (plate_number) REFERENCES vehicles(plate_number)
            )
        ''')
        
        # 创建索引
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_plate_number 
            ON parking_records(plate_number)
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_status 
            ON parking_records(status)
        ''')
        
        conn.commit()
        conn.close()
    
    def register_vehicle(self, plate_number: str, vehicle_type: str = '普通车辆', 
                         owner_name: str = None, phone: str = None) -> bool:
        """
        注册车辆信息
        
        Args:
            plate_number: 车牌号
            vehicle_type: 车辆类型
            owner_name: 车主姓名
            phone: 联系电话
            
        Returns:
            是否成功
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO vehicles 
                (plate_number, vehicle_type, owner_name, phone, updated_at)
                VALUES (?, ?, ?, ?, ?)
            ''', (plate_number, vehicle_type, owner_name, phone, 
                  datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"注册车辆失败: {e}")
            return False
    
    def get_vehicle(self, plate_number: str) -> Optional[Dict]:
        """
        获取车辆信息
        
        Args:
            plate_number: 车牌号
            
        Returns:
            车辆信息字典或None
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute('''
                SELECT plate_number, vehicle_type, owner_name, phone, created_at
                FROM vehicles WHERE plate_number = ?
            ''', (plate_number,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    'plate_number': row[0],
                    'vehicle_type': row[1],
                    'owner_name': row[2],
                    'phone': row[3],
                    'created_at': row[4]
                }
            return None
        except Exception as e:
            print(f"获取车辆信息失败: {e}")
            return None
    
    def create_entry_record(self, plate_number: str, entry_time: str,
                           entry_image_path: str, entry_plate_image_path: str = None,
                           recognition_confidence: float = 0.0) -> Optional[int]:
        """
        创建入场记录
        
        Args:
            plate_number: 车牌号
            entry_time: 入场时间
            entry_image_path: 入场图片路径
            entry_plate_image_path: 车牌裁剪图片路径
            recognition_confidence: 识别置信度
            
        Returns:
            记录ID或None
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO parking_records 
                (plate_number, entry_time, entry_image_path, entry_plate_image_path, 
                 recognition_confidence, status)
                VALUES (?, ?, ?, ?, ?, 'parking')
            ''', (plate_number, entry_time, entry_image_path, 
                  entry_plate_image_path, recognition_confidence))
            record_id = cursor.lastrowid
            conn.commit()
            conn.close()
            return record_id
        except Exception as e:
            print(f"创建入场记录失败: {e}")
            return None
    
    def get_active_record(self, plate_number: str) -> Optional[Dict]:
        """
        获取车辆的当前停车记录（未出场）
        
        Args:
            plate_number: 车牌号
            
        Returns:
            停车记录字典或None
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, plate_number, entry_time, entry_image_path, 
                       entry_plate_image_path, recognition_confidence, status
                FROM parking_records
                WHERE plate_number = ? AND status = 'parking'
                ORDER BY entry_time DESC
                LIMIT 1
            ''', (plate_number,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    'id': row[0],
                    'plate_number': row[1],
                    'entry_time': row[2],
                    'entry_image_path': row[3],
                    'entry_plate_image_path': row[4],
                    'recognition_confidence': row[5],
                    'status': row[6]
                }
            return None
        except Exception as e:
            print(f"获取活动记录失败: {e}")
            return None

    def get_latest_record(self, plate_number: str) -> Optional[Dict]:
        """
        获取车辆的最新停车记录（无论是否已出场）

        Args:
            plate_number: 车牌号

        Returns:
            最新的停车记录字典或None
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, plate_number, entry_time, exit_time, entry_image_path,
                       exit_image_path, entry_plate_image_path, exit_plate_image_path,
                       duration_minutes, fee, recognition_confidence, status
                FROM parking_records
                WHERE plate_number = ?
                ORDER BY entry_time DESC
                LIMIT 1
            ''', (plate_number,))
            row = cursor.fetchone()
            conn.close()

            if row:
                return {
                    'id': row[0],
                    'plate_number': row[1],
                    'entry_time': row[2],
                    'exit_time': row[3],
                    'entry_image_path': row[4],
                    'exit_image_path': row[5],
                    'entry_plate_image_path': row[6],
                    'exit_plate_image_path': row[7],
                    'duration_minutes': row[8],
                    'fee': row[9],
                    'recognition_confidence': row[10],
                    'status': row[11]
                }
            return None
        except Exception as e:
            print(f"获取最新停车记录失败: {e}")
            return None

    def get_vehicle_status(self, plate_number: str) -> Dict:
        """
        获取车辆的当前状态

        Args:
            plate_number: 车牌号

        Returns:
            状态信息字典
            {
                'is_in_field': bool,  # 是否在场内
                'latest_record': dict or None,  # 最新记录
                'status': 'not_found' | 'parked' | 'exited'  # 状态
            }
        """
        try:
            latest_record = self.get_latest_record(plate_number)

            if not latest_record:
                return {
                    'is_in_field': False,
                    'latest_record': None,
                    'status': 'not_found',
                    'message': '该车牌从未入场'
                }

            if latest_record['status'] == 'parking':
                return {
                    'is_in_field': True,
                    'latest_record': latest_record,
                    'status': 'parked',
                    'message': f'车辆已在场内，入场时间：{latest_record["entry_time"]}'
                }
            else:
                return {
                    'is_in_field': False,
                    'latest_record': latest_record,
                    'status': 'exited',
                    'message': f'车辆已出场，出场时间：{latest_record["exit_time"]}'
                }

        except Exception as e:
            print(f"获取车辆状态失败: {e}")
            return {
                'is_in_field': False,
                'latest_record': None,
                'status': 'error',
                'message': f'查询状态失败: {str(e)}'
            }

    def update_exit_record(self, record_id: int, exit_time: str,
                          exit_image_path: str, exit_plate_image_path: str = None,
                          duration_minutes: int = 0, fee: float = 0.0) -> bool:
        """
        更新出场记录
        
        Args:
            record_id: 记录ID
            exit_time: 出场时间
            exit_image_path: 出场图片路径
            exit_plate_image_path: 车牌裁剪图片路径
            duration_minutes: 停车时长（分钟）
            fee: 费用
            
        Returns:
            是否成功
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE parking_records
                SET exit_time = ?, exit_image_path = ?, exit_plate_image_path = ?,
                    duration_minutes = ?, fee = ?, status = 'completed'
                WHERE id = ?
            ''', (exit_time, exit_image_path, exit_plate_image_path,
                  duration_minutes, fee, record_id))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"更新出场记录失败: {e}")
            return False
    
    def get_record_by_id(self, record_id: int) -> Optional[Dict]:
        """
        根据ID获取停车记录
        
        Args:
            record_id: 记录ID
            
        Returns:
            停车记录字典或None
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, plate_number, entry_time, exit_time,
                       entry_image_path, exit_image_path,
                       entry_plate_image_path, exit_plate_image_path,
                       recognition_confidence, duration_minutes, fee, status
                FROM parking_records
                WHERE id = ?
            ''', (record_id,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    'id': row[0],
                    'plate_number': row[1],
                    'entry_time': row[2],
                    'exit_time': row[3],
                    'entry_image_path': row[4],
                    'exit_image_path': row[5],
                    'entry_plate_image_path': row[6],
                    'exit_plate_image_path': row[7],
                    'recognition_confidence': row[8],
                    'duration_minutes': row[9],
                    'fee': row[10],
                    'status': row[11]
                }
            return None
        except Exception as e:
            print(f"获取记录失败: {e}")
            return None
    
    def get_all_records(self, limit: int = 100) -> List[Dict]:
        """
        获取所有停车记录 (已修复：关联查询会员类型)
        
        Args:
            limit: 限制数量
            
        Returns:
            记录列表
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            # ✨✨✨ 修改点：增加 LEFT JOIN 查询 vehicle_type ✨✨✨
            cursor.execute('''
                SELECT r.id, r.plate_number, r.entry_time, r.exit_time,
                       r.duration_minutes, r.fee, r.status, 
                       v.vehicle_type, v.owner_name
                FROM parking_records r
                LEFT JOIN vehicles v ON r.plate_number = v.plate_number
                ORDER BY r.entry_time DESC
                LIMIT ?
            ''', (limit,))
            rows = cursor.fetchall()
            conn.close()
            
            return [{
                'id': row[0],
                'plate_number': row[1],
                'entry_time': row[2],
                'exit_time': row[3],
                'duration_minutes': row[4],
                'fee': row[5],
                'status': row[6],
                # 如果没查到（比如没注册），默认为'普通车辆'
                'vehicle_type': row[7] if row[7] else '普通车辆',
                'owner_name': row[8] if row[8] else ''
            } for row in rows]
        except Exception as e:
            print(f"获取所有记录失败: {e}")
            return []

