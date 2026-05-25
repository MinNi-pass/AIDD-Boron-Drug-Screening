# Zhang 2024 BNCT/AIDD 复现交接摘要

用于新开 Codex 对话时快速接续当前工作。新对话可先读取本文件，再读取 `README.md`、`AGENTS.md` 和 `07_Docs/methods/WSL_Ubuntu_Linux_入门操作指南.md`。

## 当前机器与目录

- 项目仓库：`F:\Codex\02-projects\AIDD-Boron-Drug-Screening`
- WSL Ubuntu 共享目录：Windows `G:\WSL\shared\BNCT_AIDD`，WSL `/mnt/g/WSL/shared/BNCT_AIDD`
- Linux 安装包目录：`G:\WSL\installers`
- WSL Ubuntu 发行版磁盘：`G:\WSL\Ubuntu\ext4.vhdx`
- 默认 WSL 发行版已改为 `Ubuntu`
- WSL 配置：`C:\Users\SYM\.wslconfig`，24GB memory，14 processors，8GB swap，mirrored networking

## 已配置工具

- WSL Ubuntu：
  - `gmx` -> `/usr/local/gromacs-cuda/bin/gmx`
  - GROMACS 2024.4，GPU support CUDA，WSL 内可见 RTX 5060 Laptop GPU
  - PatchDock 已装到 `/home/sym/tools/PatchDock`
  - 可直接调用：`patch_dock.Linux`、`buildParams.pl`、`buildParamsFine.pl`、`transOutput.pl`
- Windows：
  - AutoDock 4.2.6：`E:\Software\AIDD\AutoDock 4.2.6\4.2.6\autodock4.exe`
  - AutoGrid 4：同目录 `autogrid4.exe`
  - Vina 1.2.7：`E:\Software\AIDD\AutoDock_vina\vina_1.2.7_win.exe`
  - MGLTools：`E:\Software\AIDD\Mgltools`，含 `prepare_ligand4.py`、`prepare_receptor4.py`
  - OpenBabel 2.3.2：`E:\Software\AIDD\Mgltools\OpenBabel-2.3.2\obabel.exe`
  - Gaussian/GaussView：`E:\Software\AIDD\Gaussian&GaussView`
  - PyMOL：`E:\Software\AIDD\pymol`
- Conda 环境：
  - 首选 `E:\conda_envs\aidd-boron`，含 RDKit、pandas、sklearn、torch、torch-geometric、OpenMM、DeepChem
  - 备用 `E:\conda_envs\pytorch`
  - 轻量化学 `E:\conda_envs\rdkit-env`

## 文献复现对象

文献：Zhang et al. 2024, "In silico assessments of the small molecular boron agents to pave the way for artificial intelligence-based boron neutron capture therapy"

PDF 路径：
`E:\Zotero-新\zotero 缓冲\storage\6BV4TVPD\Zhang 等 - 2024 - In silico assessments of the small molecular boron agents to pave the way for artificial intelligenc.pdf`

论文靶点：
- `6JMQ`：SLC7A5/LAT1
- `3W32`：EGFR
- `6G6K`：CMYC

论文工具：
- Bioinformatics：TCGA/TIMER 2.0、UCSC Xena、UALCAN/CPTAC、Kaplan-Meier plotter
- Docking：AutoDock 4 + PatchDock
- Ligand optimization：Gaussian 16，`B3LYP-D3(BJ)/6-311G(d,p)`
- MD：Gromacs 2020，AMBER99SB-ILDN，GAFF，RESP，TIP3P，200 ns，g_mmpbsa

论文 PatchDock 条件：
- input：PDB
- type：`drug`
- clustering RMSD：`1.5`
- output score：GSCS

论文 AutoDock 4 条件：
- 50 independent runs
- Lamarckian genetic algorithm
- population 150
- max energy evaluations `2.5e7`
- mutation rate `0.02`
- crossover rate `0.80`
- elitism `1`
- Solis and Wets local search max 300 iterations

## 当前已完成验证

- PatchDock 测试目录：`/mnt/g/WSL/shared/BNCT_AIDD/projects/patchdock_test`
- 已验证：
  - `buildParams.pl receptor.pdb ligand.pdb 1.5 drug`
  - `patch_dock.Linux params.txt output.txt`
  - `transOutput.pl output.txt 1 1`
- 输出正常生成：`params.txt`、`output.txt`、`patch_dock.log`、`output.txt.1.pdb`

## 当前缺口

- ligand 1-11 的结构对照表还未整理
- `6JMQ.pdb`、`6G6K.pdb` 还需补齐；仓库目前已有 `02_Docking/input/receptor/3W32.pdb`
- 本地未发现 PatchDock 以外的 `sobtop`、`acpype`、`g_mmpbsa/gmx_MMPBSA`
- MD 严格复现需要补齐小分子参数化和 MMPBSA 工具链

## 推荐下一步

1. 创建 `G:\WSL\shared\BNCT_AIDD\projects\zhang_2024_reproduction`
2. 整理 ligand 1-11 结构表
3. 下载/准备 `6JMQ.pdb`、`3W32.pdb`、`6G6K.pdb`
4. 先用 PatchDock 对一个真实 protein-ligand 跑通
5. 再配置 AutoDock 4 参数复现 Table 1 BE
6. 最后进入 GROMACS CUDA MD 阶段

