# Hi, I'm Kinako

写点自己用得上的小工具：自托管面板、群聊机器人、ComfyUI 节点，还有一堆 Minecraft 服务端插件。

偏好「一个二进制 + 一个 SQLite 文件」的部署方式——能不依赖 Docker 和数据库服务，就不依赖。

![Go](https://img.shields.io/badge/Go-00ADD8?style=flat-square&logo=go&logoColor=white)
![Java](https://img.shields.io/badge/Java-ED8B00?style=flat-square&logo=openjdk&logoColor=white)
![Kotlin](https://img.shields.io/badge/Kotlin-7F52FF?style=flat-square&logo=kotlin&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=flat-square&logo=javascript&logoColor=black)
![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![Shell](https://img.shields.io/badge/Shell-4EAA25?style=flat-square&logo=gnubash&logoColor=white)

---

## 自托管工具

| 项目 | 简介 |
| --- | --- |
| [**vastmon**](https://github.com/kinako404/vastmon) | 自托管的 vast.ai GPU 选机与开机面板。把**流量费**算进估算日费排序；网页里开机、查假卡、开终端、下模型、收通知。Go + SQLite，无需 Node / Docker |
| [**ConLoom 织语**](https://github.com/kinako404/conloom) | 让对话沉淀为记忆，让记忆塑造人格。像群友一样「有分寸」的群聊智能体框架，接 QQ（NapCat）和 Telegram，任意 OpenAI 兼容模型，自带 Web 管理面板 |
| [**filebot**](https://github.com/kinako404/filebot) | 监控 Linux 目录，把新图片 / 视频转发到 Telegram：原文件 + 可直接播放的版本。静态 Go 二进制，一条命令装 systemd 服务 |
| [**lanzou-go**](https://github.com/kinako404/lanzou-go) | 蓝奏云直链解析服务，纯 Go 标准库实现，Linux / Windows 开箱即用 |
| [**hapanel-deploy**](https://github.com/kinako404/hapanel-deploy) | HAPanel 控制面板一键部署脚本，支持带备份和自动回滚的更新 |

## ComfyUI 节点

| 项目 | 简介 |
| --- | --- |
| [**comfyui_prompt_builder**](https://github.com/kinako404/comfyui_prompt_builder) | 仿 A1111 prompt-all-in-one 的标签式提示词节点：中文翻译、权重调整、拖拽排序、中英联想，内置约 4000 个分类标签浏览器 |
| [**comfyui_kinako_nodes**](https://github.com/kinako404/comfyui_kinako_nodes) | 自用节点包：LoRA 训练集批量打标（WD14 + LLM 看图复核 + 打包下载）、图像批次与尺寸工具、视频取帧、OpenAI 兼容接口调用 |

## Minecraft

| 项目 | 简介 |
| --- | --- |
| [**LumaMenu**](https://github.com/kinako404/LumaMenu) | Paper / Leaf 26.3 菜单引擎：用只发给本人的展示实体绘制画面，原版 Dialog 处理点击，玩家无需安装模组 |
| [**Jade_CEHud**](https://github.com/kinako404/Jade_CEHud) | Jade 分支，准星提示显示 CraftEngine 自定义方块的真实名称、图标和挖掘信息 |
| [**TamableFoxes-Revived_Folia**](https://github.com/kinako404/TamableFoxes-Revived_Folia) | 可驯服狐狸插件的 Folia 移植，改进跟随与驯服行为 |
| [**AdvancedAchievements_Folia**](https://github.com/kinako404/AdvancedAchievements_Folia) | 自定义成就插件的 Folia 移植，按区域线程调度 |

---

<p align="center">有问题或建议，欢迎到对应仓库提 Issue</p>
