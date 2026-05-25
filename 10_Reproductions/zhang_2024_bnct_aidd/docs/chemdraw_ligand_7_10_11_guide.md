# ChemDraw 绘制 ligand 7/10/11 操作指南

本指南用于手工重建 Zhang 2024 Fig. 1 中缺失的 ligand 7、10、11。所有文件必须保存在本复现目录中，不要写入主项目 `02_Docking`。

## 参考文件

- 论文 PDF：`10_Reproductions/zhang_2024_bnct_aidd/data/raw/papers/zhang_2024_bnct_aidd.pdf`
- Fig. 1 参考图：`10_Reproductions/zhang_2024_bnct_aidd/docs/figures/zhang_2024_fig1_reference_page.png`

## 保存位置与文件名

ChemDraw 原始文件保存到：

```text
10_Reproductions/zhang_2024_bnct_aidd/data/raw/ligands/chemdraw/
```

导出的 MOL 文件保存到：

```text
10_Reproductions/zhang_2024_bnct_aidd/data/interim/ligands_mol/
```

固定文件名：

| ligand | ChemDraw 原文件 | MOL 导出文件 |
| --- | --- | --- |
| 7 CbTA | `ligand_7_CbTA.cdx` | `ligand_7_CbTA.mol` |
| 10 CTABC | `ligand_10_CTABC.cdx` | `ligand_10_CTABC.mol` |
| 11 FBY | `ligand_11_FBY.cdx` | `ligand_11_FBY.mol` |

## 打开 ChemDraw

1. 双击桌面快捷方式：

```text
C:\Users\SYM\Desktop\分子对接+MD\ChemDraw 23.1.1 64-bit.lnk
```

2. 如果快捷方式打不开，在 Windows 搜索框输入 `ChemDraw 23.1.1 64-bit` 并打开。

## 通用绘制顺序

1. 新建空白 ChemDraw 页面。
2. 打开 Fig. 1 参考图，对照 ligand 编号绘制。
3. 先画主骨架，再补硼笼或硼中心。
4. 补齐杂原子、形式电荷、盐形式和标签。
5. 保存 `.cdx`。
6. 使用 `File -> Save As` 或 `File -> Export` 导出 `.mol`。
7. 每个 ligand 单独保存，不要把 7/10/11 放在同一个 ChemDraw 文件中。

## Ligand 7 CbTA 绘制要点

Fig. 1 中 ligand 7 是 `CbTA`：

- 左侧为碳硼烷笼，顶部标 H。
- 硼笼通过亚甲基连接到三唑环。
- 三唑环连接到取代苯环。
- 苯环上有 `CO2Me` 和 `OH` 取代基。
- 如果 ChemDraw 有 carborane/borane 模板，优先使用模板；没有模板时按 Fig. 1 做 2D schematic，并在 ChemDraw 文档注释中写：`2D schematic from Zhang 2024 Fig. 1`。

## Ligand 10 CTABC 绘制要点

Fig. 1 中 ligand 10 是 `CTABC`：

- 中心结构包含 B、F、N、O 和含氮硼氢片段。
- 需要特别检查 B-F、B-N、B-O 连接关系。
- 保留图中显示的 `H2B`、`BF2`、`NH2` 相关标注或等价原子连接。
- 完成后重点检查形式电荷和硼价态，ChemDraw 自动价态警告需要记录。

## Ligand 11 FBY 绘制要点

Fig. 1 中 ligand 11 是 `FBY`：

- 左侧为对羟基苯乙胺骨架。
- 胺基显示为 `H3N+`。
- 右端为 `BF3-`。
- 必须保留两性离子形式：`H3N+` 与 `BF3-`。

## 画完后的检查命令

在 PowerShell 中进入项目根目录后运行：

```powershell
python 10_Reproductions\zhang_2024_bnct_aidd\scripts\check_chemdraw_ligands.py
```

如果检查成功，会生成：

```text
10_Reproductions/zhang_2024_bnct_aidd/data/interim/ligands_sdf/ligand_7_CbTA.sdf
10_Reproductions/zhang_2024_bnct_aidd/data/interim/ligands_sdf/ligand_10_CTABC.sdf
10_Reproductions/zhang_2024_bnct_aidd/data/interim/ligands_sdf/ligand_11_FBY.sdf
10_Reproductions/zhang_2024_bnct_aidd/audit/chemdraw_ligand_check_report.csv
```

## 重要限制

- ChemDraw 绘制文件是人工重建结构源，不等同于论文中的 Gaussian 优化 3D 构象。
- 导出的 `.mol` 只是后续 3D 构象生成和能量优化的起点。
- 硼笼、硼价态、形式电荷必须在审计报告中保留检查记录。
