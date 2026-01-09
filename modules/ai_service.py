"""
AI服务模块 - 负责车牌识别
"""
import os
import cv2
import numpy as np
from typing import Tuple, Optional
from ultralytics import YOLO
from rapidocr_onnxruntime import RapidOCR


class AIService:
    """AI识别服务类"""
    
    def __init__(self, yolo_model_path: str = None, use_ocr: bool = True):
        """
        初始化AI服务
        
        Args:
            yolo_model_path: YOLO模型路径
            use_ocr: 是否使用OCR识别
        """
        self.detect_model = None
        self.ocr_engine = None
        self.use_ocr = use_ocr
        
        # 加载YOLO模型（优化：使用更快的推理模式）
        if yolo_model_path:
            try:
                self.detect_model = YOLO(yolo_model_path)
                # 预热模型（第一次推理会较慢，预热可以加快后续速度）
                # 使用一个小的测试图片进行预热
                try:
                    import numpy as np
                    dummy_img = np.zeros((416, 416, 3), dtype=np.uint8)
                    _ = self.detect_model(dummy_img, verbose=False)
                except:
                    pass  # 预热失败不影响使用
                print("✅ YOLO 检测模型加载成功（已预热）")
            except Exception as e:
                print(f"❌ YOLO 加载失败: {e}")
        
        # 加载OCR引擎
        if use_ocr:
            try:
                self.ocr_engine = RapidOCR()
                print("✅ RapidOCR 识别引擎加载成功")
            except Exception as e:
                print(f"❌ OCR 加载失败: {e}")
    
    def recognize_plate(self, image_path: str, padding: int = 5) -> Tuple[str, float, Optional[np.ndarray]]:
        """
        识别车牌（极速优化版本）
        
        Args:
            image_path: 图片路径
            padding: 裁剪时的内边距（像素）
            
        Returns:
            (车牌号, 置信度, 裁剪后的车牌图片)
        """
        if not self.detect_model:
            return "模型未加载", 0.0, None
        
        # 读取图片（使用更快的读取方式）
        img = cv2.imread(image_path, cv2.IMREAD_COLOR)
        if img is None:
            return "图片读取失败", 0.0, None
        
        # 如果图片太大，先resize以提高速度（保持宽高比）
        h, w = img.shape[:2]
        max_dim = 1280  # 最大尺寸
        if max(h, w) > max_dim:
            scale = max_dim / max(h, w)
            new_w, new_h = int(w * scale), int(h * scale)
            img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
            h, w = new_h, new_w
        
        plate_text = "未检测到车牌"
        confidence = 0.0
        plate_img = None
        
        try:
            # 1. YOLO 检测（极速优化参数）
            # 使用更小的图片尺寸和更高的置信度阈值，减少处理时间
            results = self.detect_model(
                img,  # 直接传入numpy数组，避免重复读取
                imgsz=416,  # 减小图片尺寸，加快推理速度
                conf=0.3,  # 提高置信度阈值，减少低质量检测
                iou=0.45,  # NMS阈值
                max_det=1,  # 只检测一个目标，最快
                verbose=False,
                half=False  # 如果GPU支持，可以设为True使用FP16
            )
            
            for r in results:
                boxes = r.boxes.xyxy.cpu().numpy()
                confidences = r.boxes.conf.cpu().numpy()
                
                if len(boxes) > 0:
                    # 取置信度最高的框
                    best_idx = np.argmax(confidences)
                    x1, y1, x2, y2 = map(int, boxes[best_idx])
                    box_confidence = float(confidences[best_idx])
                    
                    # 2. 裁剪车牌 (加内边距提高识别率)
                    x1 = max(0, x1 - padding)
                    y1 = max(0, y1 - padding)
                    x2 = min(w, x2 + padding)
                    y2 = min(h, y2 + padding)
                    plate_img = img[y1:y2, x1:x2]
                    
                    # 如果裁剪图片太小，跳过OCR
                    if plate_img.size < 100:
                        confidence = box_confidence
                        plate_text = "车牌区域过小"
                        break
                    
                    # 3. OCR 识别前预处理：resize车牌图片到合适大小（加快OCR速度）
                    plate_h, plate_w = plate_img.shape[:2]
                    # OCR对宽度敏感，保持宽高比，宽度控制在200-400之间
                    if plate_w < 200:
                        scale = 200 / plate_w
                        new_w, new_h = int(plate_w * scale), int(plate_h * scale)
                        plate_img = cv2.resize(plate_img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
                    elif plate_w > 400:
                        scale = 400 / plate_w
                        new_w, new_h = int(plate_w * scale), int(plate_h * scale)
                        plate_img = cv2.resize(plate_img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
                    
                    # OCR 识别（优化：直接使用numpy数组，不保存临时文件）
                    if self.ocr_engine and plate_img is not None:
                        try:
                            # rapidocr 可以直接处理numpy数组，更快
                            result, elapse = self.ocr_engine(plate_img)
                            
                            if result and len(result) > 0:
                                # 合并所有识别结果，确保符号不被分离
                                # 按x坐标排序，从左到右拼接
                                try:
                                    sorted_results = sorted(result, key=lambda x: x[0][0][0] if x[0] and len(x[0]) > 0 else 0)
                                except:
                                    sorted_results = result
                                
                                # 拼接所有文本，保留符号（优化：使用列表推导式）
                                plate_text_parts = [item[1].strip() for item in sorted_results if len(item) > 1 and item[1].strip()]
                                confidences_list = [float(item[2]) for item in sorted_results if len(item) > 2]
                                
                                # 合并文本（不添加空格，直接拼接以保留符号）
                                plate_text = ''.join(plate_text_parts)
                                
                                # 计算平均置信度
                                if confidences_list:
                                    ocr_confidence = sum(confidences_list) / len(confidences_list)
                                else:
                                    ocr_confidence = float(result[0][2]) if len(result[0]) > 2 else 0.5
                                
                                # 综合置信度（检测置信度 * OCR置信度）
                                confidence = box_confidence * ocr_confidence
                                
                                # 清理车牌号（只移除干扰字符，保留所有有效字符包括符号）
                                plate_text = self._clean_plate_number(plate_text)
                                
                                if plate_text:
                                    print(f"🔍 识别结果: {plate_text} (置信度: {confidence:.2f})")
                                else:
                                    plate_text = "识别结果为空"
                            else:
                                plate_text = "模糊/无法识别"
                                confidence = box_confidence * 0.5  # 检测到但OCR失败
                        except Exception as e:
                            print(f"OCR 运行出错: {e}")
                            plate_text = "OCR Error"
                            confidence = box_confidence * 0.3
                    else:
                        # 没有OCR引擎，只返回检测置信度
                        confidence = box_confidence
                        plate_text = "检测到车牌但未识别"
                    
                    break  # 只处理第一个检测结果
        except Exception as e:
            print(f"识别过程出错: {e}")
            plate_text = f"识别错误: {str(e)}"
        
        return plate_text, confidence, plate_img
    
    def _clean_plate_number(self, plate_text: str) -> str:
        """
        清理车牌号文本 (增强版)
        """
        import re
        if not plate_text:
            return ""

        # 1. 基础清理：移除所有空白和常见干扰符
        # 移除 空格, 换行, 点, 横杠, 下划线
        cleaned = re.sub(r'[\s\n\r\t\.\-\_·]', '', plate_text)
        
        # 2. 移除除了 汉字、字母、数字 以外的所有字符
        cleaned = re.sub(r'[^\u4e00-\u9fa5A-Z0-9]', '', cleaned)

        # 3. ✨✨✨ 核心修复：处理长度异常 ✨✨✨
        length = len(cleaned)
        
        # 情况 A: 正常长度 (7位或8位) -> 直接返回
        if length in [7, 8]:
            return cleaned
            
        # 情况 B: 长度为 9位 (通常是中间多读了一位)
        # 例如: "湘APAE2517" (9位) -> 可能是 "湘A" + "P"(干扰) + "AE2517"
        # 逻辑：中国车牌第2位通常是字母，第3位通常是字母或数字
        # 如果第3位是多余的，我们可以尝试去掉第3个字符看看
        elif length == 9:
            # 这是一个启发式规则：通常干扰字符出现在 省份+城市代码 之后
            # 尝试去掉第3个字符 (索引2)
            # 比如 "湘APAE..." -> 去掉 'P' -> "湘AAE..."
            fixed = cleaned[:2] + cleaned[3:]
            print(f"⚠️ 自动修正车牌长度: {cleaned} -> {fixed}")
            return fixed
            
        # 情况 C: 其他长度 -> 可能是误识别，原样返回或者返回错误
        return cleaned
    
    def is_model_loaded(self) -> bool:
        """检查模型是否已加载"""
        return self.detect_model is not None

