# VAULT 收纳工作台

把箱子选型、收纳柜堆叠、抽屉分区和打印文件整理，放在同一个浏览器工作台里。

网站制作：**@液体香胶** · 原模型与装配说明：**VAULT / USSA DESIGN**

<!-- release-status:start -->
**当前版本：V1.4** · **更新时间：2026-12-17 20:57:39（北京时间）**
<!-- release-status:end -->

[下载项目](https://github.com/jingv006/VAULT_na/archive/refs/heads/main.zip) · [完整更新记录](CHANGELOG.md) · [使用说明](docs/USAGE.md)

## 核心功能

| 功能 | 可以做什么 |
| --- | --- |
| 尺寸总览 | 筛选 160 种模块配方，查看零件、数量、配色、外尺寸与内腔参考。 |
| 自由堆叠 | 拖动插层、强吸附、底座规则检查，支持随机搭配、撤销与方案保存。 |
| 三维预览 | 查看真实模型装配、爆炸与开合；组合外观预览和自定义配色同步。 |
| 抽屉隔板排布 | 按抽屉规格摆放官方隔板，生成隔板、连接件与插销清单。 |
| 打印规划 | 汇总 H2D 耗材与时间预估，检查常见机型或自定义打印机的逐件尺寸适配。 |
| 文件打包 | 合并同名 STL，或按模块输出预分色整合 3MF；`print-N` 标注打印份数或套数。 |

**733 个 STL 文件索引 · 160 种模块配方 · 本地读取模型，无需上传**

## 功能展示

<table>
<tr>
<td width="50%"><strong>二维堆叠与组合尺寸</strong><br><img src="stack-physical-dimensions-preview.png" alt="二维堆叠、组合外尺寸和用量预估" width="500"></td>
<td width="50%"><strong>三维组合与自由配色</strong><br><img src="stack-exterior-preview.png" alt="按堆叠顺序显示真实外观模型并同步配色" width="500"></td>
</tr>
<tr>
<td width="50%"><strong>官方抽屉隔板排布</strong><br><img src="divider-layout-preview.png" alt="选择抽屉规格并拖动摆放官方隔板" width="500"></td>
<td width="50%"><strong>按模块整理 3MF</strong><br><img src="module-3mf-export-preview.png" alt="整合 3MF 打包选项和打印套数说明" width="500"></td>
</tr>
</table>

## 开始使用

1. 下载并解压项目；**仓库不包含原始 STL 模型**，请准备自己的模型库。
2. 本机服务直接读取与项目文件夹同级的 `0974-VAULT模块化收纳系统` 压缩包（`.rar` / `.zip` / `.7z`，内部保留 `261020_VAULT_USSA` 或 `261021_VAULT_USSA_S` 目录结构），不再依赖解压好的模型文件夹；只把当前需要的模型文件按需解压到 `tmp/library` 缓存。读取压缩包需要本机安装 Bandizip、7-Zip 或 WinRAR 之一，也可用环境变量 `VAULT_ARCHIVE` 指定压缩包、`VAULT_EXTRACTOR` 指定解压程序。
3. Windows 双击 `启动工作台.bat`，Mac 双击 `启动工作台.command`；也可在项目目录运行：

```sh
python3 server.py --port 8766 --open
```

基础功能需要 Python 3.9+；三维与 3MF 转换需要 NumPy。其他平台的依赖、浏览器目录模式和详细操作见[使用说明](docs/USAGE.md)。

方案保存在当前浏览器，可另存 JSON。耗材/时间采用 H2D 切片基准；装配外尺寸为闭合预览估算，最终打印以切片器核对为准。

## 版本迭代

<!-- release-history:start -->
| 版本 | 发布时间（北京时间） | 更新内容 |
| --- | --- | --- |
| V1.4 | 2026-12-17 20:57:39 | 模型库改为直接读取 0974-VAULT模块化收纳系统 压缩包并按需解压，完善压缩包缺失、损坏与缺件提示 |
| V1.3 | 2026-11-06 06:53:59 | 隔板支持箱内连线自动匹配官方模型，右侧实时汇总用件，并按实际数量导出整合分色 3MF |
| V1.2 | 2026-10-31 21:32:48 | 精简 GitHub 项目首页，补充核心功能展示与带时间戳的自动版本记录 |

[查看全部版本记录 →](CHANGELOG.md)
<!-- release-history:end -->

时间统一使用 **北京时间（UTC+08:00）**。后续上传会自动递增版本号，并同步首页、网页版本标记、更新内容和时间戳。
