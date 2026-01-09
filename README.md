# Digital Presence / 个人数字化状态主页 🖥️

一个极简主义的个人实时状态监控与展示系统。通过本地 Python 脚本监控电脑活动，并通过 Cloudflare Tunnel 安全地将状态映射到部署在 GitHub Pages 的前端页面。

[English](./README_EN.md) | [中文](./README.md)

## ✨ 核心功能

*   **🕵️ 实时状态监控**: 自动识别并展示你当前是在写代码、做科研、打游戏还是在发呆。
*   **⏱️ 智能去抖动**: 采用 90秒 稳定期算法，过滤短暂的窗口切换，精准记录核心活动。
*   **📊 时间热力图**: 类似 GitHub Contribution 的热力图，可视化你过去 30/90/180 天的投入度。
*   **📅 时光机 (Timeline)**: 详细记录每天的时间轴（例如 `10:00-11:30 Coding`），支持手动复盘。
*   **📝 每日日志**: 内置轻量级日记功能，支持增删改查，记录每天的思考。
*   **📱 响应式设计**: 完美适配桌面和移动端，Glassmorphism (通过毛玻璃) 现代 UI 风格。

## 🛠️ 技术栈

*   **后端**: Python 3 (Flask, psutil, win32gui)
*   **前端**: Vue 3 (CDN), Tailwind CSS (CDN), FontAwesome
*   **部署**: Cloudflare Tunnel (内网穿透), GitHub Pages (静态托管)

## 🚀 快速开始

### 1. 环境准备

确保你的电脑上安装了 Python 3.x。

```bash
git clone https://github.com/your-username/your-repo-name.git
cd your-repo-name
pip install flask flask-cors psutil pywin32
```

### 2. 运行后端

在本地电脑上启动监控脚本：

```bash
python app.py
```

脚本启动后，会自动开始记录你的活动，并在 `localhost:5000` 开启 API 服务。

### 3. 配置外网访问 (Cloudflare Tunnel)

为了让 GitHub Pages 能访问你本地的数据，我们需要使用 Cloudflare Tunnel。

1.  下载 `cloudflared` 并运行：
    ```bash
    .\cloudflared.exe tunnel --url http://localhost:5000（使用你的对应的端口）
    ```
2.  复制终端输出的临时 URL (例如 `https://funny-name.trycloudflare.com`)。

### 4. 前端部署

1.  将本项目 push 到 GitHub。
2.  在 GitHub 仓库设置中开启 **GitHub Pages** (Source: main branch)。
3.  打开部署好的网页。
4.  点击网页右上角的 **设置 (⚙️)** 图标，填入第3步获得的 Cloudflare URL。
5.  保存即可连接！

## 📂 项目结构

```
├── app.py              # 核心后端逻辑 (监控 + API)
├── index.html          # 单页应用入口
├── data/               # (自动生成) 存放历史数据 json
├── monitor.py          # (Legacy) 旧版监控脚本
└── README.md           # 说明文档
```

## ⚙️ 自定义配置

你可以在 `app.py` 顶部的 `CONFIG` 字典中修改：

*   **APPS**: 定义哪些软件属于 Research, Coding 或 Gaming。
*   **KEYWORDS**: 定义浏览器标题中哪些关键词触发特定状态。
*   **IDLE_THRESHOLD**: 判定离开键盘的时间阈值。

## 📄 License

MIT License
