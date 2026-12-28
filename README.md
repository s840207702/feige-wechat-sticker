<div align="center">

<img src="./assets/icon.png" width="96" alt="微信表情包制作">

# 微信表情包制作 Skill

**给 AI 助手一张形象图，它帮你做出一整套能投稿的微信动态表情。**

卡通 IP、宠物、孩子、你自己，都可以。还能顺手配一张微信红包封面。

<sub>WeChat Sticker Maker　·　Agent Skill　·　MIT 开源</sub>

[![测试](https://github.com/s840207702/wechat-sticker-maker/actions/workflows/test.yml/badge.svg)](https://github.com/s840207702/wechat-sticker-maker/actions/workflows/test.yml)
[![许可证：MIT](https://img.shields.io/badge/license-MIT-E8590C.svg)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg)](./requirements.txt)

[怎么做出来的](#怎么做出来的) · [安装](#安装) · [开始做](#开始做) · [会得到什么](#会得到什么) · [常见问题](#常见问题)

<br>

<img src="./examples/gif/01.gif" width="22%" alt="收到"> <img src="./examples/gif/02.gif" width="22%" alt="辛苦了"> <img src="./examples/gif/03.gif" width="22%" alt="哈哈哈哈"> <img src="./examples/gif/04.gif" width="22%" alt="在吗">

<img src="./examples/gif/05.gif" width="22%" alt="晚安"> <img src="./examples/gif/06.gif" width="22%" alt="新年好"> <img src="./examples/gif/07.gif" width="22%" alt="发红包"> <img src="./examples/gif/08.gif" width="22%" alt="恭喜发财">

<sub>上面这一套，是 WorkBuddy 用这个 Skill 做的：人给了底图，提醒修了几处小毛病，动作和配字都是它想的。</sub>

</div>

## 怎么做出来的

![从一张形象图，到九格动作图，再到动图](./examples/images/flow.png)

直接让 AI 做表情包，常见的毛病是每张长得不像同一个人、动起来乱跳、字写错、边上一圈绿。这个 Skill 把活分成两半：

- **AI 只负责画**：每次都拿同一张标准图作参考，一次画出连续的九格动作，画面里不写字。
- **脚本负责其余的**：抠图、按脚底对齐、加字、描边、转动图、压到规定大小，都在你自己电脑上完成，不耗积分，可以反复改。

做完还会自动检查，提示哪一格接不上、哪一格少了配饰、人有没有上下飘。

## 安装

需要一个**能生成图片、能运行 Python** 的 AI 助手，并安装 Python 3.10 或更新版本。

**1. 下载到助手的技能目录**

WorkBuddy：

```bash
git clone https://github.com/s840207702/wechat-sticker-maker.git ~/.workbuddy/skills/wechat-sticker-maker
```

其他支持 Agent Skill 的助手，把整个文件夹放进它的技能目录即可。

**2. 装两个 Python 库**

```bash
python3 -m pip install -r ~/.workbuddy/skills/wechat-sticker-maker/requirements.txt
```

不会装也没关系，助手开工前会自己检查，缺什么会告诉你。

<details>
<summary><b>哪些环境试过</b></summary>
<br>

| 环境 | 情况 |
| :--- | :--- |
| Mac 版 WorkBuddy | 从一张底图到整套投稿文件，完整跑通 |
| Windows、Linux | 本地脚本有自动测试；整套流程还没在这些系统的助手里跑过 |
| 其他 AI 助手 | 还没试过，能生图、能跑 Python 的理论上可用 |

</details>

## 开始做

新建一个文件夹，放进你的形象图，在助手里打开它，然后说：

> 用文件夹里的图做一套微信表情包，一共做 8 个，动作和配字你来想，先把方案列给我看。

接下来是这样：

| 步骤 | 助手做什么 | 你做什么 |
| :--- | :--- | :--- |
| **1　定形象** | 把你的图改成适合做表情的标准图 | 看像不像，点头 |
| **2　定方案** | 列出每个表情的配字和动作 | 改掉不喜欢的 |
| **3　做样张** | 先做 1 个给你看 | 满意再继续 |
| **4　做整套** | 连续做完其余的，坏的自己重做 | 等 |
| **5　备齐资料** | 封面、聊天图标、横幅、投稿文字 | 逐个看一遍 |
| **6　投稿** | 告诉你文件在哪、去哪提交 | 注册、实名、点提交 |

想要红包封面，再补一句：“再配一张微信红包封面。”

## 会得到什么

| 文件 | 规格 |
| :--- | :--- |
| 动态表情 | 240×240 GIF，透明底，每个不超过 500KB |
| 封面 | 240×240 PNG，透明底 |
| 聊天图标 | 50×50 PNG，透明底 |
| 横幅 | 750×400 JPG |
| 投稿资料 | 名称、介绍、版权信息、每个表情的含义词 |
| 预览网页 | 浅色、深色聊天背景和实际大小，一页看完 |
| 红包封面（可选） | 957×1278 JPG，不超过 500KB |

<table>
<tr>
<td width="50%" align="center" valign="top"><img src="./examples/images/redpacket.jpg" width="70%" alt="红包封面成品"><br><sub>红包封面成品</sub></td>
<td width="50%" align="center" valign="top"><img src="./examples/images/redpacket-preview.jpg" width="70%" alt="加上昵称和按钮的示意图"><br><sub>自动出的示意图：看脸有没有被字和按钮挡住</sub></td>
</tr>
</table>

规格按微信官方说明整理，2026-12-28 核对，见[规格表](./references/wechat-spec.md)。平台规则会变，提交前以页面上的要求为准。

## 先试一下，不用生图

仓库里带了一张画好的九格图，可以先看看本地这一段的效果：

```bash
cd ~/.workbuddy/skills/wechat-sticker-maker
```

```bash
python3 scripts/sticker.py build examples/demo
```

做完打开 `examples/demo/out/preview.html`。最后提示“还差封面、图标、横幅”是正常的，示例只有一个动图。

## 常见问题

<details>
<summary><b>要花多少积分？</b></summary>
<br>

看你用的助手和生图模型。作为参考，上面展示的 8 个表情加红包封面，在 WorkBuddy 里生成了约 13 张图，共 28.34 积分，包括重画的几张。

</details>

<details>
<summary><b>有一格画坏了，要整个重来吗？</b></summary>
<br>

多数不用。直接告诉助手哪个表情、哪里不对，它会先跳过坏的那格，用好的格子重新排，这一步不耗积分。

</details>

<details>
<summary><b>做完还要自己检查吗？</b></summary>
<br>

要。脚本能查出跳动和上下飘，但查不出“突然多了一个杯子”这类问题。投稿前把每个动图放大看一遍。

</details>

<details>
<summary><b>一定能过审吗？红包封面谁都能做吗？</b></summary>
<br>

不保证过审，脚本只检查尺寸、大小和文字长度。红包封面需要先满足平台的开通条件，而且按个收费，具体见[规格表](./references/wechat-spec.md)。

</details>

<details>
<summary><b>能用明星或者动漫角色吗？</b></summary>
<br>

不能。只用你自己的形象，或者已经得到同意的形象。用真人照片投稿，平台可能要求肖像授权。

</details>

## 仓库里有什么

```text
wechat-sticker-maker/
├── SKILL.md        给 AI 助手看的完整流程
├── scripts/        本地处理脚本
├── references/     提示词模板、微信规格表
├── assets/         内置中文字体和图标
├── examples/       成品展示和可试跑的示例
└── tests/          自动测试
```

改了什么见[更新记录](./CHANGELOG.md)。发现问题或想加功能，欢迎[提 Issue](https://github.com/s840207702/wechat-sticker-maker/issues)，附上出问题的九格图和脚本的提示会更好查。

## 许可证

代码、提示词和文档：[MIT](./LICENSE) © 2026 非哥

两样东西例外：内置的思源黑体子集用 [SIL Open Font License](./assets/OFL.txt)，可以免费商用；`examples/` 里的图片和仓库图标是作者的个人形象，只供展示和试跑，见[示例图片授权](./examples/LICENSE.md)。

本项目与腾讯、微信没有关联。
