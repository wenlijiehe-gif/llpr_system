"""
图片处理工具模块
"""
import os
import cv2
import numpy as np
from datetime import datetime
from typing import Optional, Tuple


class ImageUtils:
    """图片处理工具类"""
    
    def __init__(self, upload_folder: str = 'static/uploads'):
        """
        初始化图片工具
        
        Args:
            upload_folder: 上传文件夹路径
        """
        self.upload_folder = upload_folder
        os.makedirs(upload_folder, exist_ok=True)
    
    def save_uploaded_image(self, file, prefix: str = '') -> Tuple[str, str]:
        """
        保存上传的图片（优化速度版本）
        
        Args:
            file: Flask文件对象
            prefix: 文件名前缀
            
        Returns:
            (文件名, 完整路径)
        """
        try:
            # 生成唯一文件名
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            extension = os.path.splitext(file.filename)[1] or '.jpg'
            filename = f"{prefix}{timestamp}{extension}"
            filepath = os.path.join(self.upload_folder, filename)
            
            # 保存文件（使用二进制模式，更快）
            file.save(filepath)
            
            # 如果图片太大，可以在这里预处理resize（可选，根据需求）
            # 但为了保持原图质量，这里不resize，在识别时再resize
            
            return filename, filepath
        except Exception as e:
            print(f"保存图片失败: {e}")
            return None, None
    
    def save_plate_crop(self, plate_img: np.ndarray, original_filename: str) -> Optional[str]:
        """
        保存裁剪的车牌图片（优化速度版本）
        
        Args:
            plate_img: 车牌图片（numpy数组）
            original_filename: 原始文件名
            
        Returns:
            裁剪图片的文件名或None
        """
        if plate_img is None or plate_img.size == 0:
            return None
        
        try:
            # 生成裁剪图片文件名
            base_name = os.path.splitext(original_filename)[0]
            crop_filename = f"crop_{base_name}.jpg"
            crop_filepath = os.path.join(self.upload_folder, crop_filename)
            
            # 保存裁剪图片（使用JPEG质量参数优化速度）
            cv2.imwrite(crop_filepath, plate_img, [cv2.IMWRITE_JPEG_QUALITY, 85])
            
            return crop_filename
        except Exception as e:
            print(f"保存裁剪图片失败: {e}")
            return None
    
    def get_image_url(self, filename: str) -> str:
        """
        获取图片的URL路径
        
        Args:
            filename: 文件名
            
        Returns:
            URL路径
        """
        if filename:
            return f"uploads/{filename}"
        return ""
    
    def validate_image(self, file) -> bool:
        """
        验证图片文件
        
        Args:
            file: Flask文件对象
            
        Returns:
            是否有效
        """
        if not file or not file.filename:
            return False
        
        # 检查文件扩展名
        allowed_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp'}
        ext = os.path.splitext(file.filename)[1].lower()
        return ext in allowed_extensions
    
    def resize_image(self, image_path: str, max_width: int = 1920, 
                    max_height: int = 1080) -> bool:
        """
        调整图片大小（如果过大）
        
        Args:
            image_path: 图片路径
            max_width: 最大宽度
            max_height: 最大高度
            
        Returns:
            是否成功
        """
        try:
            img = cv2.imread(image_path)
            if img is None:
                return False
            
            h, w = img.shape[:2]
            
            # 如果图片尺寸在限制内，不需要调整
            if w <= max_width and h <= max_height:
                return True
            
            # 计算缩放比例
            scale = min(max_width / w, max_height / h)
            new_w = int(w * scale)
            new_h = int(h * scale)
            
            # 调整大小
            resized = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
            
            # 保存
            cv2.imwrite(image_path, resized)
            return True
        except Exception as e:
            print(f"调整图片大小失败: {e}")
            return False

