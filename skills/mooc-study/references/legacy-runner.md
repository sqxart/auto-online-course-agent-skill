# 从原 MOOC / SPOC Runner 接续

选用户指定的原运行根，保留 courses、runs、platforms/icourse163 的相对结构。运行根可以是已有工作区或其完整档案。先从任务记录辨认属于哪个根，避免同名副本串用。历史安装中只有示例配置时，寻找实际工作区。旧技能入口文件与本工具的运行无关。

从当前私有任务目录执行以下命令，$skillRoot 为本次加载的 mooc-study 根，$runtime 为选定原运行根，$course 为 courses 下配置文件名去掉后缀，$profile 为该课程历史日志所绑定的专用浏览器目录。参数路径有空格时使用引号。

~~~powershell
python -X utf8 "$skillRoot/scripts/resume_icourse163.py" roots
python -X utf8 "$skillRoot/scripts/resume_icourse163.py" list "$runtime"
python -X utf8 "$skillRoot/scripts/resume_icourse163.py" inspect "$runtime" "$course"
~~~

inspect 只读原 state.json、同学期课程目录与测验回执，列出原文件位置。要比对早期单文件断点，在 inspect 后追加 --checkpoint 和该文件路径。历史快照缺少课程标识时只报告课件交集；明确原账号和班期后再执行。遇到同学期更新的正式目录，核对原范围内的课件标记，保留各轮独立的测验记录和原断点。

## 现场核验与接续

检查原专用浏览器及 Runner 已空闲，同一账号保留一个执行器。只读目录入口按原 URL 类型选择普通 Runner 或 SPOC Runner，只展开课件目录，在新目录写本次回执。

~~~powershell
python -X utf8 "$skillRoot/scripts/resume_icourse163.py" scan "$runtime" "$course" --profile "$profile" --out "catalogue-now"
~~~

核对本轮目录与旧课件交集、完成数、新增待办。支持数字账号标记的旧 Runner 还会核对新旧账号标记。其余情况下以原浏览器绑定和课程课件交集核对，账号身份仍以当前官方页面为准。需扫码、验证码、课程不匹配或进程占用时保留原状态；通过该宿主正式页面处理登录，再用新目录复核。

通常用 resume 恢复断点。用户暂停或冻结的断点保留原状，有进行中测验则返回原尝试的记录，其余情况回读目录并列出完成情况。发现新增课件时，核对当前授权是否覆盖它们。

~~~powershell
python -X utf8 "$skillRoot/scripts/resume_icourse163.py" resume "$runtime" "$course" --profile "$profile" --out "continued-run"
~~~

只有本次授权覆盖原配置的全部课件时，才在 resume 命令追加 --execute-configured-coursework。空的 videos/docs 会让原 Runner 扫描全部当前已发布的待办，包含后来发布的章节。只做某节、某一种课件或要求完整观看时，在当前宿主页面按对应范围操作。原生执行沿用该课程配置的播放策略，结束后另存一份刷新过的平台目录。

历史和本轮都有同一账号标记的 SPOC 可使用原 Runner。完整执行会话在打开课件前再次核对账号。旧普通 MOOC Runner 仅有 profile 和目录记录时，借它恢复到当前目录，在显示原账号与学期的宿主页面继续。若课件已移除，先在原生页面核对本次范围。

恢复测验先读 inspect 列出的回执。存在已提交结果时核验原次成绩页；存在已开始的有效尝试时在原账号、班期和同一次答题页核对剩余时间、题面与已存草稿，再按本次授权继续。课程 Runner 的 scan 和 resume 都只负责课件。
