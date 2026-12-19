# 本地 Agent 安装说明

仅在用户要求安装时操作。优先使用当前客户端的技能导入入口。读取本仓库 README、manifest.json 和各目录的 SKILL.md，确认每项随附脚本、参考和模板齐全。不要将整个仓库当成一个技能。无需执行示例或生成脚本来安装。

## 可运行 Git 和 Python 的本地助手

```sh
git clone --depth 1 https://github.com/darcy-1028/Shanghai-English-Teacher-Skills.git
cd Shanghai-English-Teacher-Skills
python3 install.py --list
```

检查安装目标和脚本后，选择下面一条。首次安装默认保留同名文件夹。Windows 可将 python3 换成 py -3。

- 支持 ~/.agents/skills 的客户端（含 [Kimi Code CLI](https://www.kimi.com/code/docs/kimi-code-cli/customization/skills.html)）可运行 `python3 install.py --target agents`。
- 只安装解析可运行 `python3 install.py --target agents --skill shanghai-english-exam-analysis`。
- Codex 可运行 `python3 install.py --target codex`，或用仓库里的两个系统启动脚本。它们仅用于 Codex。若解压后 Mac 脚本不能双击，可在仓库根目录运行 bash Install-Mac.command。

复制后需在相应客户端重新加载并核对技能列表。退出码 2 表示存在不同版本，保留原文件。更新前请把旧目录移到技能目录外备份。卸载只移走本次新增目录。无法持久写入时，使用 PROMPTS.md，说明没有安装。

## 执行能力

建议 Python 3.10+。部分 Word 脚本需要 requirements.txt 中的 python-docx 和 lxml。OfficeCLI 用于文档检查，LibreOffice 可用于分页预览，扫描件需要识图或 OCR，音频裁切可使用 FFmpeg。安装器不会联网或安装依赖。没有某项能力时请标明限制。不要向仓库上传原卷或个人信息。
