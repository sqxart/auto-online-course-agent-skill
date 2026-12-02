# 题面与列表采集
在当前课程页或已获准读取的题目帧内，通过宿主允许的只读 evaluate 调用纯函数。先在私有任务目录保存脚本输出。
```text
python <技能目录>/scripts/browser_payload.py tasks --scope page --out tasks-payload.js
python <技能目录>/scripts/browser_payload.py questions --scope element --out questions-payload.js
```
`page` 版本接收 options；`element` 版本接收唯一目标元素与 options。以函数对象调用，通过显式参数传入 platform、course_key、account_alias、view 和批次。学习通和 MOOC 的列表布局各异，按当前页面补充选择器。`inspect_tasks.py summary --input <快照>` 读列表，`diff --before <旧> --after <新> --out <文件>` 只比较同一范围。
学习通题面载荷保留对应的显示标签、选项正文、图及字体。批次目录里的相对路径以采集 JSON 为基准；可用学习通包内的 `question_reader.py render/ocr` 和拼图工具处理，缺图与字体映射不全时用原页核对。
