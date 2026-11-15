# Hugging Face Spaces 部署指南

## 1. 创建 Space

1. 打开 Hugging Face 并登录。
2. 点击 **Create new Space**。
3. 名称填写你的项目名称。
4. SDK 选择 **Streamlit**。
5. 可见性选择 **Public**。
6. 创建 Space。

## 2. 上传文件

打开项目根目录里的 `hf_deploy` 文件夹，把里面的文件全部上传到 Space 根目录。目录结构需要保留：

```text
app.py
core/
config/
requirements.txt
README.md
```

上传完成后，Hugging Face 会根据 README 顶部的 YAML 元数据和 requirements.txt 自动构建应用。

## 3. 查看构建日志

如果构建失败，打开 Space 页面，进入 **Logs** 或 **水印菜单中的 Logs** 查看完整日志。通常先检查依赖安装错误、文件路径错误和 Streamlit 启动错误。

## 4. 使用

构建成功后，在 Space 页面点击 **App** 标签即可打开应用。上传的文件在当前运行会话中处理。
