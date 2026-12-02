# 豆包工作桌面端
用内置浏览器 `computer_use_tool(plane="bu")` 中的 `aha_browser_use`。交互快照取 `bu.snapshot(view="interactive", within="viewport", max_chars=2400)`，列表可用 `bu.read_all` 批读；跨帧操作用快照返回的 ref。导航或刷新后重新定位。遇到登录接管用 `interaction.request_action(type="browserControl")`，交回后重新核对课程。
同一单元格可组合定位、动作和回读，确认操作结果后再推进。长视频分段观察 `currentTime`、暂停及弹题；标签隐藏曾继续播放，也曾自动暂停。已授权的章节测验回看实分，完成数另回课程目录刷新。
学习通混淆字体按当前题页生成字形图，图选项用 `glyph_map.py`、`decode_batch.py`、`build_merge_manifest.py` 和 `merge_images.py` 在本机分题拼合。恢复旧豆包任务时配对 `state.json`、`run-context.md` 和最终节点回执；更新这两个文件使用 `sync_context.py`。
