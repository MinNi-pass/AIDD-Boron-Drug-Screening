# AIDD 硼药筛选项目

面向硼药候选分子的 AI 驱动筛选（AIDD）项目初始化脚手架，包含数据、建模、对接、硼分析、筛选流程、可视化、实验记录与文档报告全链路目录。

## 目录结构（00–08）

```text
AIDD-Boron-Drug-Screening/
├─ 00_Data/
│  ├─ raw/
│  ├─ interim/
│  ├─ processed/
│  └─ external/
├─ 01_AI_Models/
│  ├─ training/
│  ├─ inference/
│  ├─ checkpoints/
│  └─ experiments/
├─ 02_Integrations/
│  ├─ apis/
│  ├─ connectors/
│  ├─ workflows/
│  └─ schemas/
├─ 03_Boron_Analysis/
│  ├─ descriptors/
│  ├─ qsar/
│  ├─ docking/
│  └─ reports/
├─ 04_Screening_Pipeline/
│  ├─ preprocess/
│  ├─ feature_engineering/
│  ├─ ranking/
│  └─ postfilter/
├─ 05_Visualization/
│  ├─ dashboards/
│  ├─ figures/
│  ├─ notebooks/
│  └─ templates/
├─ 06_Experiment_Records/
│  ├─ protocols/
│  ├─ results/
│  ├─ logs/
│  └─ samples/
├─ 07_Docs/
│  ├─ specs/
│  ├─ references/
│  ├─ methods/
│  └─ meeting_notes/
└─ 08_Reports/
   ├─ weekly/
   ├─ milestones/
   ├─ final/
   └─ publications/
```

## 筛选与 BNCT 标准

- 靶点：`20S_Proteasome`
- AI 评分阈值：`AI > 0.7`
- 分子对接阈值：`Docking < -8.0`
- 硼含量阈值：`Boron > 5%`
- BNCT 标准说明：**肿瘤硼浓度 ≥ 30 μg/g**

## 安装

### pip

```bash
pip install -r requirements.txt
```

### conda-forge（推荐用于科研环境）

```bash
conda create -n aidd-boron python=3.10 -y
conda activate aidd-boron
conda install -c conda-forge rdkit openmm deepchem scikit-learn pandas matplotlib seaborn jupyter openpyxl pyyaml numpy -y
pip install torch
```

## 快速开始

1. 准备输入数据到 `00_Data/raw/`。
2. 按 `config.yaml` 调整阈值或路径。
3. 在 `04_Screening_Pipeline/` 落地筛选脚本并输出结果至 `08_Reports/`。
