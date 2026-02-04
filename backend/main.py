import os
import re  # 【新增】正则模块
import sys
import httpx
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from pdf_processor import PDFParser

# ================= 配置区域 =================
TARGET_LANGUAGE = "中文"
# 默认配置
DEFAULT_MODEL_PROVIDER = "ollama" 
DEFAULT_OLLAMA_MODEL_NAME = "qwen2.5:14b"
DEFAULT_API_MODEL_NAME = "gpt-3.5-turbo"
DEFAULT_API_BASE_URL = "https://api.openai.com/v1"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
# 超时配置 (秒)
OLLAMA_TIMEOUT = 120
OPENAI_TIMEOUT = 60
# ===========================================

def init_model(provider=None, api_key=None, base_url=None, model_name=None):
    """
    初始化翻译模型
    """
    provider = provider or DEFAULT_MODEL_PROVIDER
    
    print(f"正在初始化模型 (Provider: {provider})...", flush=True)
    
    if provider == "ollama":
        name = model_name or DEFAULT_OLLAMA_MODEL_NAME
        ollama_url = base_url or DEFAULT_OLLAMA_BASE_URL
        
        # 预检查 Ollama 是否可用
        try:
            resp = httpx.get(f"{ollama_url}/api/tags", timeout=10)
            resp.raise_for_status()
            available_models = [m["name"] for m in resp.json().get("models", [])]
            print(f"Ollama 连接成功，可用模型: {available_models}", flush=True)
            if name not in available_models and f"{name}:latest" not in available_models:
                # 模型名可能不带 :latest 后缀，做模糊匹配
                matched = [m for m in available_models if m.startswith(name.split(":")[0])]
                if not matched:
                    raise ValueError(f"Ollama 中未找到模型 '{name}'，可用模型: {available_models}。请先运行: ollama pull {name}")
        except httpx.ConnectError:
            raise ConnectionError(f"无法连接到 Ollama ({ollama_url})，请确认 Ollama 已启动。启动命令: ollama serve")
        except httpx.TimeoutException:
            raise ConnectionError(f"连接 Ollama ({ollama_url}) 超时，请确认 Ollama 已启动")
        
        return ChatOllama(
            model=name,
            temperature=0.1,
            num_ctx=8192,
            base_url=ollama_url,
            timeout=OLLAMA_TIMEOUT,
        )
    elif provider == "openai":
        if not api_key:
            raise ValueError("使用 OpenAI 模型必须提供 API Key")
            
        name = model_name or DEFAULT_API_MODEL_NAME
        url = base_url or DEFAULT_API_BASE_URL
        
        return ChatOpenAI(
            model=name,
            temperature=0.1,
            api_key=api_key,
            base_url=url,
            timeout=OPENAI_TIMEOUT,
        )
    else:
        raise ValueError(f"不支持的模型提供商: {provider}")

def create_translation_chain(model):
    """创建翻译链"""
    translate_prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个专业的学术翻译引擎。你的唯一任务是将输入的英文文本准确翻译成{target_lang}。\n"
                "### 严格约束：\n"
                "1. **禁止创作**：不要编造原文中不存在的内容。\n"
                "2. **处理乱码**：如果输入文本是无意义字符，直接原样返回。\n"
                "3. **保留格式**：保留 Markdown 格式（如 ## 标题）。\n"
                "4. **公式修复**：尝试修复上标/下标丢失的问题。"),
        ("user", "{text}")
    ])
    return translate_prompt | model | StrOutputParser()

def is_valid_text(text):
    """
    【新增】文本质量检测函数
    """
    text = text.strip()
    
    # 1. 过滤过短文本
    if len(text) < 5: 
        return False
        
    # 2. 过滤特殊标记
    if "<pad>" in text or "<EOS>" in text:
        return False
        
    # 3. 过滤纯数字 (如 "2009")
    if re.match(r'^[\d,.]+$', text):
        return False
        
    # 4. 过滤碎片单词 (没有标点且单词很少)
    words = text.split()
    if len(words) < 3 and not re.search(r'[.,;?!]', text):
        return False
        
    return True

def translate_text(text, chain):
    """翻译函数 (带过滤)"""
    if not text or not text.strip():
        return ""
    
    # --- 调用过滤器 ---
    if not is_valid_text(text):
        return text
    
    try:
        result = chain.invoke({
            "target_lang": TARGET_LANGUAGE,
            "text": text
        })
        return result
    except httpx.TimeoutException:
        print(f"  [Timeout] 翻译超时，跳过此段: {text[:30]}...", flush=True)
        return text
    except Exception as e:
        print(f"  [Error] 翻译出错: {e}", flush=True)
        return text

def process_pdf_to_markdown(pdf_path, output_md_path, api_key=None, api_base_url=None, model_provider=None, model_name=None, task_id=None, cancel_checker=None, progress_callback=None):
    """
    核心流程：支持接收完整输出路径和模型配置
    task_id: 可选的任务ID，用于日志标识
    cancel_checker: 可选的回调函数，返回 True 表示任务应被终止
    progress_callback: 可选的回调函数，接收 (current_page, total_pages) 参数
    """
    def is_cancelled():
        """检查任务是否被终止"""
        if cancel_checker:
            return cancel_checker()
        return False
    
    # 0. 初始化模型
    try:
        model = init_model(
            provider=model_provider, 
            api_key=api_key, 
            base_url=api_base_url,
            model_name=model_name
        )
        chain = create_translation_chain(model)
    except Exception as e:
        print(f"模型初始化失败: {e}")
        # 这里可以选择抛出异常或者终止
        # 为了简单起见，写入错误信息到文件
        with open(output_md_path, "w", encoding="utf-8") as f:
            f.write(f"# 翻译失败\n\n模型初始化错误: {e}")
        return

    # 1. 动态计算图片目录
    task_dir = os.path.dirname(output_md_path)
    images_dir = os.path.join(task_dir, "images")
    os.makedirs(images_dir, exist_ok=True)
    
    print(f"正在解析 PDF: {pdf_path}", flush=True)
    
    # 2. 调用解析器
    parser = PDFParser(pdf_path, output_dir=images_dir) 
    pages_data = parser.parse()
    
    print(f"PDF 解析完成，共 {len(pages_data)} 页", flush=True)
    
    # 检查是否被终止
    if is_cancelled():
        print(f"任务 {task_id} 已被终止，停止处理")
        return
    
    full_markdown = f"# {os.path.basename(pdf_path)} 翻译文档\n\n"

    def save_partial_result(markdown, cancelled=False):
        """保存已处理的部分结果"""
        with open(output_md_path, "w", encoding="utf-8") as f:
            f.write(markdown)
            if cancelled:
                f.write(f"\n\n---\n**任务已终止**\n")

    # 3. 遍历与组装
    total_pages = len(pages_data)
    for i, page in enumerate(pages_data):
        # 每页开始前检查是否被终止
        if is_cancelled():
            print(f"任务 {task_id} 已被终止，停止在第 {page['page']} 页")
            save_partial_result(full_markdown, cancelled=True)
            return
        
        page_num = page['page']
        print(f"正在处理第 {page_num}/{total_pages} 页...", flush=True)
        
        # 报告真实进度
        if progress_callback:
            progress_callback(i, total_pages)
        
        full_markdown += f"\n\n## 第 {page_num} 页\n\n---\n\n"
        
        for item in page['content']:
            # 每个内容块处理前检查是否被终止
            if is_cancelled():
                print(f"任务 {task_id} 已被终止，停止在第 {page_num} 页的内容块")
                save_partial_result(full_markdown, cancelled=True)
                return
            
            if item['type'] == 'text':
                original_text = item['content']
                # 传递 chain 对象
                translated = translate_text(original_text, chain)
                full_markdown += f"{translated}\n\n"
                
            elif item['type'] == 'image':
                # 写入相对路径
                image_abs_path = item['path']
                image_filename = os.path.basename(image_abs_path)
                rel_path = f"images/{image_filename}"
                full_markdown += f"![插图]({rel_path})\n\n"
        
        # 每页完成后报告进度
        if progress_callback:
            progress_callback(i + 1, total_pages)


    # 4. 保存
    with open(output_md_path, "w", encoding="utf-8") as f:
        f.write(full_markdown)
    
    print(f"Markdown 生成完毕: {output_md_path}", flush=True)

if __name__ == "__main__":
    # 测试代码
    TEST_PDF = "test.pdf" 
    if os.path.exists(TEST_PDF):
        process_pdf_to_markdown(TEST_PDF, "output_test.md")