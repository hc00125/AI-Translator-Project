import os
import shutil
import uuid
import zipfile
import threading
from typing import Optional, Dict
from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException, Form
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware


# 引入核心翻译逻辑
from main import process_pdf_to_markdown

app = FastAPI(title="AI Translator API")

# 允许跨域 (方便后续 Vue 前端调用)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ================= 目录配置 =================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")   # 存上传的 PDF
RESULTS_DIR = os.path.join(BASE_DIR, "results")  # 存翻译结果 (MD + 图片)

# 启动时确保目录存在
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

# 任务管理 - 存储任务状态和线程
task_registry: Dict[str, dict] = {}
task_registry_lock = threading.Lock()

# ================= 辅助函数 =================

def zip_results(task_id: str):
    """
    任务完成后，将 output_dir (包含 .md 和 images 文件夹) 打包成 zip
    """
    task_dir = os.path.join(RESULTS_DIR, task_id)
    zip_filename = f"{task_id}.zip"
    zip_path = os.path.join(RESULTS_DIR, zip_filename)
    
    # 如果 zip 已经存在，直接返回
    if os.path.exists(zip_path):
        return zip_path
        
    print(f"[{task_id}] 正在打包结果...")
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(task_dir):
            for file in files:
                # 获取文件在系统中的绝对路径
                abs_file_path = os.path.join(root, file)
                # 计算它在 zip 包里的相对路径 (去掉 task_dir 前缀)
                # 这样解压后直接就是 markdown 和 images 文件夹
                rel_path = os.path.relpath(abs_file_path, task_dir)
                zipf.write(abs_file_path, rel_path)
    
    print(f"[{task_id}] 打包完成: {zip_path}")
    return zip_path

def background_translation_task(task_id: str, pdf_path: str, api_key: str = None, api_base_url: str = None, model_provider: str = None, model_name: str = None):
    """
    后台执行的翻译任务逻辑
    """
    # 1. 为该任务创建一个独立的目录: results/{task_id}/
    task_output_dir = os.path.join(RESULTS_DIR, task_id)
    os.makedirs(task_output_dir, exist_ok=True)
    
    # 2. 定义输出 Markdown 的路径
    output_md_path = os.path.join(task_output_dir, "translated.md")
    
    # 定义取消检查回调（通过参数注入，避免循环导入）
    def cancel_checker():
        with task_registry_lock:
            return task_registry.get(task_id, {}).get("cancelled", False)
    
    # 定义进度报告回调
    def progress_callback(current_page, total_pages):
        with task_registry_lock:
            if task_id in task_registry:
                progress = int((current_page / total_pages) * 100) if total_pages > 0 else 0
                task_registry[task_id]["progress"] = progress
                task_registry[task_id]["current_page"] = current_page
                task_registry[task_id]["total_pages"] = total_pages
    
    try:
        print(f"[{task_id}] 后台任务启动: {pdf_path}")
        
        # 更新任务状态为处理中
        with task_registry_lock:
            if task_id in task_registry:
                task_registry[task_id]["status"] = "processing"
        
        # 调用核心翻译逻辑 (通过回调注入取消检查和进度报告)
        process_pdf_to_markdown(
            pdf_path, 
            output_md_path,
            api_key=api_key,
            api_base_url=api_base_url,
            model_provider=model_provider,
            model_name=model_name,
            task_id=task_id,
            cancel_checker=cancel_checker,
            progress_callback=progress_callback
        )
        
        # 检查是否被终止
        with task_registry_lock:
            if task_id in task_registry and task_registry[task_id].get("cancelled"):
                print(f"[{task_id}] 任务已被终止 ⛔")
                task_registry[task_id]["status"] = "cancelled"
                # 清理取消任务的文件
                _cleanup_task_files(task_id, pdf_path)
                return
        
        # 3. 翻译完成后，自动打包成 ZIP
        zip_results(task_id)
        
        # 更新任务状态为已完成（再次检查 cancelled 防止竞态覆写）
        with task_registry_lock:
            if task_id in task_registry and not task_registry[task_id].get("cancelled"):
                task_registry[task_id]["status"] = "completed"
                task_registry[task_id]["progress"] = 100
            elif task_id in task_registry:
                # 在打包期间被取消
                task_registry[task_id]["status"] = "cancelled"
                _cleanup_task_files(task_id, pdf_path)
                return
        
        print(f"[{task_id}] 任务全部完成 ✅")
        
    except Exception as e:
        print(f"[{task_id}] 任务失败 ❌: {e}")
        # 更新任务状态为失败
        with task_registry_lock:
            if task_id in task_registry:
                task_registry[task_id]["status"] = "error"
                task_registry[task_id]["error"] = str(e)


def _cleanup_task_files(task_id: str, pdf_path: str = None):
    """
    清理取消/失败任务的文件，释放磁盘空间
    """
    try:
        # 清理上传的 PDF
        if pdf_path and os.path.exists(pdf_path):
            os.remove(pdf_path)
            print(f"[{task_id}] 已清理上传文件: {pdf_path}")
        
        # 清理结果目录
        task_dir = os.path.join(RESULTS_DIR, task_id)
        if os.path.exists(task_dir):
            shutil.rmtree(task_dir)
            print(f"[{task_id}] 已清理结果目录: {task_dir}")
        
        # 清理 zip 文件
        zip_path = os.path.join(RESULTS_DIR, f"{task_id}.zip")
        if os.path.exists(zip_path):
            os.remove(zip_path)
            print(f"[{task_id}] 已清理ZIP文件: {zip_path}")
    except Exception as e:
        print(f"[{task_id}] 清理文件失败: {e}")

# ================= 接口定义 =================

@app.post("/upload")
async def upload_pdf(
    background_tasks: BackgroundTasks, 
    file: UploadFile = File(...),
    api_key: Optional[str] = Form(None),
    api_base_url: Optional[str] = Form(None),
    model_provider: Optional[str] = Form("ollama"),
    model_name: Optional[str] = Form(None)
):
    """
    上传 PDF 接口
    """
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="仅支持 PDF 文件")
    
    if model_provider == "openai" and not api_key:
        raise HTTPException(status_code=400, detail="使用 OpenAI 模型必须提供 API Key")

    # 1. 生成任务 ID
    task_id = str(uuid.uuid4())
    
    # 2. 保存文件
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}.pdf")
    with open(save_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    
    # 3. 注册任务
    with task_registry_lock:
        task_registry[task_id] = {
            "status": "pending",
            "filename": file.filename,
            "cancelled": False,
            "progress": 0,
            "current_page": 0,
            "total_pages": 0
        }
        
    # 4. 添加后台任务 (非阻塞)
    background_tasks.add_task(
        background_translation_task, 
        task_id, 
        save_path, 
        api_key=api_key, 
        api_base_url=api_base_url,
        model_provider=model_provider,
        model_name=model_name
    )
    
    return {
        "task_id": task_id,
        "filename": file.filename,
        "message": "上传成功，后台正在处理..."
    }

@app.get("/status/{task_id}")
async def get_task_status(task_id: str):
    """
    查询任务状态接口
    """
    with task_registry_lock:
        if task_id in task_registry:
            task_info = task_registry[task_id].copy()
            status = task_info["status"]
            
            # 如果任务状态是完成，再次确认zip文件是否存在
            if status == "completed":
                zip_path = os.path.join(RESULTS_DIR, f"{task_id}.zip")
                if os.path.exists(zip_path):
                    return {"status": "completed", "progress": 100}
            
            # 返回任务状态和真实进度
            if status == "processing":
                progress = task_info.get("progress", 0)
                current_page = task_info.get("current_page", 0)
                total_pages = task_info.get("total_pages", 0)
                return {
                    "status": status,
                    "progress": progress,
                    "current_page": current_page,
                    "total_pages": total_pages
                }
            
            progress_map = {
                "pending": 0,
                "completed": 100,
                "cancelled": 0,
                "error": 0
            }
            return {
                "status": status,
                "progress": progress_map.get(status, 0)
            }
    
    # 兼容性检查：如果任务不在注册表中，检查是否有完成的zip文件
    zip_path = os.path.join(RESULTS_DIR, f"{task_id}.zip")
    if os.path.exists(zip_path):
        return {"status": "completed", "progress": 100}
    
    return {"status": "not_found", "progress": 0}

@app.post("/cancel/{task_id}")
async def cancel_task(task_id: str):
    """
    终止任务接口
    """
    with task_registry_lock:
        if task_id not in task_registry:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        task_info = task_registry[task_id]
        
        # 只有处理中或待处理的任务可以被终止
        if task_info["status"] in ["pending", "processing"]:
            task_info["cancelled"] = True
            # 不立即设置 status = "cancelled"，而是让后台线程检测到 cancelled 标志后自行设置
            # 对于 pending 状态（尚未开始处理），直接设置为 cancelled
            if task_info["status"] == "pending":
                task_info["status"] = "cancelled"
            return {"message": "任务终止请求已发送", "task_id": task_id}
        else:
            raise HTTPException(
                status_code=400, 
                detail=f"任务状态为 {task_info['status']}，无法终止"
            )

@app.delete("/task/{task_id}")
async def delete_task(task_id: str):
    """
    删除任务接口 - 支持删除任何状态的任务（包括处理中的任务）
    """
    with task_registry_lock:
        if task_id in task_registry:
            task_info = task_registry[task_id]
            # 如果任务正在处理中，先标记为取消
            if task_info["status"] in ["processing", "pending"]:
                task_info["cancelled"] = True
                task_info["status"] = "cancelled"
            # 从注册表中移除
            del task_registry[task_id]
    
    # 清理磁盘文件
    pdf_path = os.path.join(UPLOAD_DIR, f"{task_id}.pdf")
    _cleanup_task_files(task_id, pdf_path)
    
    return {"message": "任务已删除", "task_id": task_id}

@app.get("/download/{task_id}")
async def download_task_result(task_id: str):
    """
    下载结果接口
    """
    zip_path = os.path.join(RESULTS_DIR, f"{task_id}.zip")
    
    if os.path.exists(zip_path):
        return FileResponse(
            zip_path,
            media_type='application/zip',
            filename=f"translation_{task_id}.zip"
        )
    else:
        raise HTTPException(status_code=404, detail="结果文件未找到或尚未生成")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)