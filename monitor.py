import win32gui
import win32process
import psutil
import time

def get_active_window_info():
    try:
        # 1. 获取当前活动窗口的句柄
        hwnd = win32gui.GetForegroundWindow()
        
        # 如果此时没有活动窗口（比如锁屏时），返回空
        if hwnd == 0:
            return None

        # 2. 获取窗口标题 (例如: "Bilibili - 哔哩哔哩_bilibili - Google Chrome")
        window_title = win32gui.GetWindowText(hwnd)

        # 3. 获取进程 ID (PID)
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        
        # 4. 根据 PID 获取进程名 (例如: "chrome.exe", "Code.exe")
        process = psutil.Process(pid)
        process_name = process.name()

        return {
            "title": window_title,
            "process": process_name
        }
    except Exception as e:
        # 容错处理，防止某个瞬间获取失败导致脚本崩溃
        return {"title": "Error", "process": str(e)}

def main():
    print("👀 监控已启动... (按 Ctrl+C 停止)")
    print("-" * 30)
    
    last_status = ""  # 用于记录上一次的状态，实现去重

    try:
        while True:
            current_info = get_active_window_info()
            
            if current_info:
                # 组合一个用于比较的字符串
                # 格式示例: [chrome.exe] GitHub - Google Chrome
                current_status_str = f"[{current_info['process']}] {current_info['title']}"

                # 🌟 核心逻辑：只有状态变了才打印
                if current_status_str != last_status:
                    print(f"🔄 切换到: {current_status_str}")
                    last_status = current_status_str
            
            # 每隔 1 秒检查一次，既实时又不占 CPU
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\n🛑 监控已停止")

if __name__ == "__main__":
    main()