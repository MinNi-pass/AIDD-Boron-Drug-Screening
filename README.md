# AIDD 硼药筛选项目

面向硼药候选分子的 AI 驱动筛选（AIDD）项目初始化脚手架，包含数据、建模、对接、硼分析、筛选流程、可视化、实验记录与文档报告全链路目录。

## 目录结构（00-08）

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
├─ 02_Docking/
│  ├─ input/
│  ├─ scripts/
│  ├─ results/
│  └─ validation/
├─ 03_Boron_Analysis/
│  ├─ descriptors/
│  ├─ qsar/
│  ├─ reports/
│  ├─ stability/
│  ├─ toxicity/
│  └─ pharmacokinetics/
├─ 04_Screening_Pipeline/
│  ├─ stages/
│  ├─ configs/
│  └─ run_pipeline.py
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
├─ 08_Reports/
│  ├─ weekly/
│  ├─ milestones/
│  ├─ final/
│  └─ publications/
└─ src/
   ├─ data_prep.py
   ├─ molecular_filter.py
   ├─ gn_model.py
   ├─ docking_batch.py
   └─ boron_analyzer.py
```

## 筛选与 BNCT 标准

- 靶点：`20S_Proteasome`
- AI 评分阈值：`AI > 0.7`
- 分子对接阈值：`Docking < -8.0`
- 硼含量阈值：`Boron > 5%`
- BNCT 标准说明：**肿瘤硼浓度 >= 30 ug/g**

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
pip install torch torch-geometric
```

## How to Run

### 1. 运行完整流水线

```bash
python 04_Screening_Pipeline/run_pipeline.py \
  --input 00_Data/raw/library.sdf \
  --output 08_Reports/pipeline_runs/run_001 \
  --config config.yaml \
  --step all
```

该命令按顺序执行：`preprocess -> filter -> train -> dock -> analyze`。

### 2. 单步执行

```bash
python 04_Screening_Pipeline/run_pipeline.py --input 00_Data/raw/library.sdf --output 08_Reports/pipeline_runs/run_001 --step preprocess --config config.yaml
python 04_Screening_Pipeline/run_pipeline.py --output 08_Reports/pipeline_runs/run_001 --step filter --config config.yaml
python 04_Screening_Pipeline/run_pipeline.py --output 08_Reports/pipeline_runs/run_001 --step train --config config.yaml
python 04_Screening_Pipeline/run_pipeline.py --output 08_Reports/pipeline_runs/run_001 --step dock --config config.yaml
python 04_Screening_Pipeline/run_pipeline.py --output 08_Reports/pipeline_runs/run_001 --step analyze --config config.yaml
```

说明：
- `preprocess` 读取 `--input` 中的 `SDF/CSV` 并生成 `preprocessed_dataset.csv`
- `filter` 基于 `preprocessed_dataset.csv` 生成 `cleaned_dataset.csv`
- `train` 使用 `cleaned_dataset.csv` 和 `config.yaml` 中的 `training.target_column`
- `dock` 需要 `config.yaml` 中的 `docking.receptor` 与 `docking.ligand_dir`，默认指向 `02_Docking/input/`
- `analyze` 基于 `cleaned_dataset.csv` 生成 `boron_safety_report.json`

### 3. 断点续跑

```bash
python 04_Screening_Pipeline/run_pipeline.py \
  --input 00_Data/raw/library.sdf \
  --output 08_Reports/pipeline_runs/run_001 \
  --config config.yaml \
  --step all \
  --resume
```

运行状态保存在 `logs/pipeline_state.json`，日志文件保存在 `logs/pipeline_YYYYMMDD.log`。

### 4. 依赖检测

- `train` 步骤会检查 `torch-geometric` 是否可用
- `dock` 步骤会优先检查 `gnina`，若未安装且检测到 `vina`，会自动回退到 `vina`
- 若二者都不存在，流水线会直接失败并给出安装提示

## 快速开始

1. 准备输入数据到 `00_Data/raw/`。
2. 按 `config.yaml` 调整阈值、训练参数和对接参数。
3. 用 `04_Screening_Pipeline/run_pipeline.py` 串联执行筛选流程并将结果输出到 `08_Reports/`。
