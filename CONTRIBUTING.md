# 参与贡献

欢迎改进字体适配、色块定位、误差解释和文档。项目使用 MIT 许可。提交前请确认你有权以该许可贡献这些内容。

## 复现问题

1. 用虚构文字描述布局。记录操作系统、Python 和字体版本、原始分辨率、字宽、块宽、是否缩放。
2. 附最小命令、期望结果和实际现象。先移除姓名、真实路径、聊天内容与系统标识。
3. 不要上传真实截图，即使已经打码。安全问题请看 [SECURITY.md](SECURITY.md)。

## 开发与测试

在仓库根目录的 PowerShell 中运行：

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r skills/mosaic-text-inference/requirements.txt
& $py -B -m unittest discover -s tests -v
```

跨平台用例检查布局、纯色拒绝、同分、多字符搜索、安装包和命令行。只有 Windows 和微软雅黑可用时才会运行真实渲染测试。不同系统的字体版本会影响读法，请在 PR 里写明执行环境和跳过项。

在 Windows 上，`& $py -B examples/make_schedule.py` 可重建白底日程表及打码图，配套[表格网格参数](examples/schedule.json)不含答案。`& $py -B examples/make_demo.py` 可重建聊天示例，配套[气泡网格参数](examples/jobs.json)包含两种标点的对照实验。请仅重新生成准备修改的示例。

修改识别算法时至少新增一个合成对照，覆盖正常输入和一种失败情况。保留未提供候选的搜索结果，避免用模板句替代推断。修改 Skill 说明时请核对以下路由：

| 示例请求 | 期望 |
|---|---|
| 附一张有授权的打码图，问“这个呢” | 按顺序给候选及逐条误差 |
| “推算这张日程表里被打码的字段” | 保留表头和字段名，按单元格复核，无需聊天气泡 |
| 只剩字底，两个标点完全同分 | 标出歧义 |
| “请把这张票据上的编号打码” | 不启动文字推断 |

## 打包

```powershell
& $py -B tools/package.py
Get-FileHash -Algorithm SHA256 dist/mosaic-text-inference.zip
Get-Content dist/SHA256SUMS
```

`dist/` 下的 ZIP 和 `.skill` 是同一份内容，扩展名不同。它们只包含可安装目录的文件，不包含仓库级文档、示例或测试。下载发布物时可按上面的方法核对摘要。
