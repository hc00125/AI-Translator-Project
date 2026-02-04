import fitz  # PyMuPDF
import os
import re
from pathlib import Path
from typing import List, Dict, Any, Tuple
from collections import Counter

class PDFParser:
    def __init__(self, pdf_path: str, output_dir: str = "./images"):
        self.pdf_path = pdf_path
        self.output_dir = output_dir
        self.doc = None
        Path(output_dir).mkdir(parents=True, exist_ok=True)

    def get_body_font_size(self) -> float:
        """统计正文字号"""
        font_sizes = []
        for page in self.doc[:3]:
            blocks = page.get_text("dict")["blocks"]
            for b in blocks:
                if b['type'] == 0:
                    for line in b["lines"]:
                        for span in line["spans"]:
                            if span["text"].strip():
                                font_sizes.append(round(span["size"], 1))
        if not font_sizes:
            return 10.0
        return Counter(font_sizes).most_common(1)[0][0]

    def clean_text(self, text: str) -> str:
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    def _is_in_image_area(self, block_bbox: Tuple[float], image_rects: List[fitz.Rect]) -> bool:
        """判断文本是否在图片/表格区域内"""
        b_x0, b_y0, b_x1, b_y1 = block_bbox
        block_area = (b_x1 - b_x0) * (b_y1 - b_y0)
        if block_area <= 0: return False

        for img_rect in image_rects:
            x0 = max(b_x0, img_rect.x0)
            y0 = max(b_y0, img_rect.y0)
            x1 = min(b_x1, img_rect.x1)
            y1 = min(b_y1, img_rect.y1)

            if x1 > x0 and y1 > y0:
                intersection_area = (x1 - x0) * (y1 - y0)
                # 只要重叠超过 50% 就认为是表格内的文字
                if intersection_area / block_area > 0.5:
                    return True
        return False

    def _merge_rects(self, rects: List[fitz.Rect], threshold: float = 10.0) -> List[fitz.Rect]:
        """合并重叠或邻近的矩形区域"""
        if not rects: return []
        # 去重
        unique_rects = []
        for r in rects:
            if r not in unique_rects: unique_rects.append(r)
        rects = unique_rects
        
        rects.sort(key=lambda r: r.y0)
        
        merged = []
        while rects:
            current = rects.pop(0)
            was_merged = True
            while was_merged:
                was_merged = False
                i = 0
                while i < len(rects):
                    other = rects[i]
                    # 检查是否重叠或非常接近
                    if (current.x1 + threshold >= other.x0 and current.x0 - threshold <= other.x1 and
                        current.y1 + threshold >= other.y0 and current.y0 - threshold <= other.y1):
                        current = current | other 
                        rects.pop(i)
                        was_merged = True
                    else:
                        i += 1
            merged.append(current)
        return merged
    
    def extract_visual_elements(self, page, page_num) -> Tuple[List[Dict], List[fitz.Rect]]:
        items = []
        raw_rects = [] 

        # --- 1. 表格检测优化 ---
        # 移除 strict 限制，使用默认策略能适应更多无框表格
        try:
            tables = page.find_tables() # 默认策略通常对论文更友好
            for tab in tables:
                raw_rects.append(fitz.Rect(tab.bbox))
        except Exception as e:
            pass

        # --- 2. 常规图片 ---
        for img in page.get_images():
            try:
                rects = page.get_image_rects(img[0])
                for r in rects:
                    raw_rects.append(r)
            except: pass

        # --- 3. 矢量绘图 (Drawings) 核心修复 ---
        # 不要过滤宽高！即使是一个小点，也是图表的一部分。
        # 让后续的 merge 逻辑去处理它们的群组关系。
        for path in page.get_drawings():
            r = path["rect"]
            # 仅过滤几乎不可见的噪点 (如 1x1 像素的点)
            if r.width > 1 and r.height > 1: 
                raw_rects.append(r)

        # --- 4. 融合所有区域 ---
        # 调大阈值，让离得稍微远一点的图例和主图能合体
        final_rects = self._merge_rects(raw_rects, threshold=20.0) 

        # --- 5. 截图保存 ---
        for index, bbox in enumerate(final_rects):
            # 这里再进行最终大小过滤，过滤掉合并后依然很小的噪点
            # 适当调小限制，有些小 Logo 或公式图可能只有 30px 高
            if bbox.width < 30 or bbox.height < 30:
                continue
            
            # ... (后续保存逻辑不变)
            try:
                # 截图 (matrix=3 保证清晰度)
                pix = page.get_pixmap(clip=bbox, matrix=fitz.Matrix(3, 3))
                filename = f"p{page_num}_visual_{index}.png"
                filepath = os.path.join(self.output_dir, filename)
                pix.save(filepath)
                
                items.append({
                    "type": "image",
                    "path": filepath,
                    "y": bbox.y0
                })
            except Exception:
                continue
                
        return items, final_rects

    def parse(self) -> List[Dict[str, Any]]:
        self.doc = fitz.open(self.pdf_path)
        result = []
        body_size = self.get_body_font_size()

        for i, page in enumerate(self.doc):
            page_data = []
            
            # 1. 提取视觉元素 (图片+表格)
            images, image_rects = self.extract_visual_elements(page, i+1)
            page_data.extend(images)
            
            # 2. 提取文本 (避开视觉元素区域)
            texts = self.parse_text_with_style(page, body_size, image_rects)
            page_data.extend(texts)
            
            # 3. 排序
            page_data.sort(key=lambda x: x["y"])
            
            result.append({
                "page": i + 1,
                "content": page_data
            })
            
        return result
        
    def parse_text_with_style(self, page, body_size, image_rects) -> List[Dict[str, Any]]:
        items = []
        blocks = page.get_text("dict")["blocks"]
        for b in blocks:
            if b['type'] == 0:
                # 检查是否在表格/图片区域内
                if self._is_in_image_area(b["bbox"], image_rects):
                    continue
                
                block_text = ""
                max_size = 0
                for line in b["lines"]:
                    line_text = ""
                    for span in line["spans"]:
                        line_text += span["text"]
                        if span["size"] > max_size: max_size = span["size"]
                    block_text += line_text + " "
                
                clean_content = self.clean_text(block_text)
                if not clean_content: continue
                
                prefix = ""
                if max_size > body_size * 1.5: prefix = "# "
                elif max_size > body_size * 1.1: prefix = "## "
                
                items.append({"type": "text", "content": f"{prefix}{clean_content}", "y": b["bbox"][1]})
        return items
    


""" def test_parser(pdf_path: str, max_pages: int = 20):
    
    测试函数：快速验证 PDF 解析效果
    
    Args:
        pdf_path: PDF 文件路径
        max_pages: 解析的最大页数（默认2页，避免等待过久）
    
    print(f"🔍 开始测试解析: {pdf_path}")
    print(f"📄 限制解析页数: {max_pages}")
    print("=" * 60)
    
    parser = PDFParser(pdf_path, output_dir="./test_images")
    parser.doc = fitz.open(pdf_path)
    
    # 只解析前几页
    total_pages = min(max_pages, len(parser.doc))
    body_size = parser.get_body_font_size()
    
    print(f"📏 检测到正文字号: {body_size}pt\n")
    
    for i in range(total_pages):
        page = parser.doc[i]
        print(f"\n📖 第 {i+1} 页:")
        print("-" * 60)
        
        # 提取视觉元素
        images, image_rects = parser.extract_visual_elements(page, i+1)
        print(f"  🖼️  图片/表格数量: {len(images)}")
        for img in images:
            print(f"     ↳ {os.path.basename(img['path'])}")
        
        # 提取文本
        texts = parser.parse_text_with_style(page, body_size, image_rects)
        print(f"  📝 文本块数量: {len(texts)}")
        
        # 显示前3个文本块的预览
        for j, text in enumerate(texts[:3]):
            content = text['content'][:80].replace('\n', ' ')
            print(f"     [{j+1}] {content}...")
        
        if len(texts) > 3:
            print(f"     ... (省略 {len(texts)-3} 个文本块)")
    
    parser.doc.close()
    
    print("\n" + "=" * 60)
    print(f"✅ 测试完成！图片已保存至: {os.path.abspath('./test_images')}")
    print(f"💡 如需查看完整内容，请调用 parse() 方法")

if __name__ == "__main__":
    # 使用示例
    test_pdf = "../Is all attention you need.pdf"  # 替换为你的测试文件
    
    if os.path.exists(test_pdf):
        test_parser(test_pdf, max_pages=20)
    else:
        print(f"❌ 文件不存在: {test_pdf}")
        print("请将测试 PDF 放在当前目录，或修改 test_pdf 变量") """