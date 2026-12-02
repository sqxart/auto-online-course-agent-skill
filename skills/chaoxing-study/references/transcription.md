# 无字幕课程的本地转写

先核对课程、章节和附件。有平台字幕或已确认属于该节的 SRT、VTT、TXT 时，直接交给
`scripts/subtitle_evidence.py` 检索，也可以作为复习卡的来源。已有转写注明“自动转写”或“人工校订”。
SRT 可定位播放时间，普通文本只保留行号。更换视频后重新核对附件与来源。

## 从本地音视频生成字幕

输入使用用户提供的音视频文件，或通过当前宿主授权途径取得的本地文件。把材料放在本次任务目录。
脚本使用当前 Python 的 `faster-whisper`、PATH 里的 `ffmpeg` 和本机已有的 CTranslate2 Whisper 模型。
需要 Python 3.11 及以上。默认用 CPU，指定 `--device cuda` 可使用兼容的 NVIDIA 环境。

在本次私有任务目录下运行。将 `$skillRoot` 设为实际加载的 `mooc-study` 或 `chaoxing-study` 目录，示例音视频文件名为 `lecture.mp4`。

```powershell
python -X utf8 "$skillRoot/scripts/transcribe_media.py" --source lecture.mp4 --out asr/lesson.srt --model large-v3 --language zh
python -X utf8 "$skillRoot/scripts/subtitle_evidence.py" find --corpus asr/lesson.srt --query 光合作用 --brief
```

`--model` 接受已缓存的模型名或本地完整模型目录。模型和音频解码均在本地运行。缺少模型时脚本报告缺口，
不会自动下载。默认语言是中文，其他语言可传 `en` 等语言代码，混合语种可尝试 `auto`。
对于多音轨文件，脚本处理第一条音轨。若讲解在其他音轨，先选取对应的音轨并另存本地文件。

遇到同音专名，可以传入课程标题或课件中已经出现的术语，例如
`--hotwords "生命宜居带、行星"`。关键词给模型提供识别线索，字幕中的数字、单位和否定词仍需对照音频或课件复核。

字幕时间从播放器的零点起算。音轨晚于画面开始，或中间缺少一段带时间戳的音频时，解码会在对应位置补静音。
每条字幕按识别到的语音定位。遇到破损录音，缺失时段只能保留为空白。

优先生成 SRT，用时间戳回听术语、数字和否定词。复习卡材料中的 `source` 填写生成的 SRT 路径，
引用对应字幕序号；将 `--out` 后缀改成 `.txt` 可生成逐段文本。
同名的 `.srt.asr.json` 或 `.txt.asr.json` 记录媒体指纹、模型、语言、分段和时间戳，和字幕一起留在本次任务目录。
用同样的媒体内容、模型、语言、术语和输出路径再运行，结果为 `reused`，字幕丢失时也能从记录恢复。
遇到旧版未记录时间轴的同源 SRT 缓存，脚本自动在旁边生成 `lesson.media-pts-v1.srt`，并在结果的 `out` 中返回实际路径。原字幕保留供对照。
既有 TXT 只含文字，可以直接复用。源文件、模型、语言或术语变更时使用新的输出路径。校订过的字幕可直接作为新的复习材料使用。

## 外部转写和费用

此流程在本机推理，无第三方音频上传或 API 计费。独立 DSH 技能还提供向小米 MiMo 上传音频的路线。
若选择外部服务，先核实已有授权涵盖该供应商、这份音频和可能产生的费用，再走对应服务的流程。
可将已授权生成的转写作为本地材料复用。外部服务额度和价格以供应商当期说明为准。[小米 MiMo 开放平台](https://platform.xiaomimimo.com/)
