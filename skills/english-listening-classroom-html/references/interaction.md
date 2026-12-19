# 交互与数据约定

## 布局

顶部材料组导航（每个材料组一个按钮，短对话按题号标注，长材料标注题号区间）；其下为组标题栏。主体左右两栏：左侧整组题目列表，每组内全部题目一次列出；右侧学习面板，含「关键句 / 全文」两个 tab，全文视图内另有「中文」开关。底部固定播放条（transport）：播放/暂停合一按钮、从头重听、seek 进度条、时间显示、倍速组、关键句循环。另有使用说明 `<dialog>`、字号缩放、全屏与重置课堂按钮。窄屏改为上下排列，投屏字号可调。

初始隐藏英文原文、中文、题干与答案；选项始终可见但不标对错。「看问题」单独展开题干（stems 状态）；「揭示本题」单向揭示答案并显示右侧关键句与讲解（revealed 状态）；「中文」开关只在全文视图出现，不改变答案显示。播放音频不要求先揭示任何文字。

## 播放

单播放器，维护当前 source、范围队列 queue、队列索引、速率与循环状态。切组先停止旧播放并清空队列（stop()），同组内切题不出声。异步 play 返回后须检查本次播放令牌 token，防止旧请求复活；旧 ended 事件不得触发额外循环。

提供：播放本篇（整组正文）、听问题、重听关键句（一题多处依据按顺序连播）、暂停/继续、从头重听、seek 拖动（0—1000 映射当前区间）、0.8/1.0/1.2/1.5 倍速、关键句循环（仅关键句播放时可用，多处依据循环回到第一段）。无 A—B 区间、无逐句播放、无选项作答交互、无键盘快捷键。原生 audio 控件隐藏，全部走底部播放条。

播放失败时显示可读提示，不悄悄无响应。

## 数据

lesson-data 顶层为 `title`、`groups[]`、`questions[]`。groups 每项含 id、qids、paragraphs、chinese、audio：paragraphs 与 chinese 为等长平行数组（英文段落与教学意译），无逐句时间；audio 含 file、duration、sourceStart/sourceEnd，生成 HTML 时再加入 src(data URL)。questions 每项含 id、groupId、stem、options（纯字符串数组，letter 由 'ABCD'[i] 推得）、answer、explanation、evidence、questionAudio；可选 facts（[[术语, 释义]]）。evidence 每项含 text（关键句原文）、mark（text 内高亮片段）、range[2]（片段内相对秒）、sourceLines（原始逐句行号，仅维护元数据，不作段落索引）。

短对话的 questionAudio 可以使用同组的 range；长材料使用独立 file/duration/sourceStart/sourceEnd，生成时加入 src。维护资料保留 file 与时间，不保留巨大的 base64。

示例源码按本卷写死了组导航边界（id≤10 为短对话）与长材料名称；用于另一试卷必须由数据生成组导航、标题与题号区间，不能继续用 1—20、1—13 或固定分界推算。

序列化数据时转义 `<` 为 `\u003c` 防止 `</script>` 提前结束脚本。外来文本写 textContent 或可靠 HTML 转义。最终文件不引用外部音频、字体、CDN 或脚本。
